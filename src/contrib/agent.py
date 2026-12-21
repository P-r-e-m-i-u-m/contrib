"""A small, bounded coding agent. It edits files and runs tests, nothing else.

Every action the model can take is in ACTIONS. Commands are allowlisted and
shell metacharacters are rejected, because "run pytest" should never become
"run pytest; delete everything".
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ENDPOINT = "https://models.github.ai/inference/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"
MAX_OBSERVATION = 8000
MAX_FILE_CHARS = 20000

ALLOWED_COMMAND_PREFIXES = (
    "pytest",
    "python -m pytest",
    "python3 -m pytest",
    "npm test",
    "npm run test",
    "pnpm test",
    "yarn test",
    "cargo test",
    "go test",
    "make test",
    "dotnet test",
    "mvn test",
    "gradle test",
    "git status",
    "git diff",
)

FORBIDDEN_SHELL = (";", "&", "|", ">", "<", "`", "$(", "\n")

SKIP_DIRS = {".git", "node_modules", "target", "dist", "build", ".venv", "venv", "__pycache__"}


class AgentError(RuntimeError):
    """Raised when the agent cannot run at all (no model, no token...)."""


class ActionError(ValueError):
    """The model replied with something that is not a valid action."""


@dataclass
class AgentResult:
    done: bool
    summary: str
    transcript: list[str] = field(default_factory=list)
    steps: int = 0


def command_allowed(command: str) -> bool:
    cmd = command.strip()
    if not cmd or any(token in cmd for token in FORBIDDEN_SHELL):
        return False
    low = cmd.lower()
    return any(low == prefix or low.startswith(prefix + " ") for prefix in ALLOWED_COMMAND_PREFIXES)


def parse_action(text: str) -> dict:
    """Pull the first complete JSON object with an 'action' key out of a reply."""
    start = text.find("{")
    while start != -1:
        candidate = _balanced_object(text, start)
        if candidate is not None:
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, dict) and "action" in parsed:
                if parsed["action"] not in {"read", "write", "run", "done"}:
                    raise ActionError(f"unknown action: {parsed['action']}")
                return parsed
        start = text.find("{", start + 1)
    raise ActionError("no JSON action found in the reply")


def _balanced_object(text: str, start: int) -> str | None:
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def safe_path(workspace: Path, relative: str) -> Path:
    root = workspace.resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"path escapes the workspace: {relative}")
    return target


def execute_action(workspace: Path, action: dict) -> str:
    name = action["action"]
    if name == "read":
        return _read(workspace, str(action.get("path", "")))
    if name == "write":
        return _write(workspace, str(action.get("path", "")), str(action.get("content", "")))
    if name == "run":
        return _run(workspace, str(action.get("command", "")))
    return f"error: {name} is not a tool"


def _read(workspace: Path, relative: str) -> str:
    try:
        path = safe_path(workspace, relative)
    except ValueError as exc:
        return f"error: {exc}"
    if not path.is_file():
        return f"error: no such file: {relative}"
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > MAX_FILE_CHARS:
        return text[:MAX_FILE_CHARS] + f"\n... truncated ({len(text)} chars total)"
    return text


def _write(workspace: Path, relative: str, content: str) -> str:
    try:
        path = safe_path(workspace, relative)
    except ValueError as exc:
        return f"error: {exc}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"wrote {len(content)} chars to {relative}"


def _run(workspace: Path, command: str) -> str:
    if not command_allowed(command):
        return f"error: command not allowed: {command}"
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=180,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return "error: command timed out after 180s"
    output = (proc.stdout or "") + (proc.stderr or "")
    if len(output) > MAX_OBSERVATION:
        output = output[:MAX_OBSERVATION] + "\n... truncated"
    return f"exit {proc.returncode}\n{output}".strip()


SYSTEM_PROMPT = """You are contrib-autofix, a bounded coding agent.
You are working in a checked-out repository.

Your job: fix ONE GitHub issue with the smallest honest change, then run the tests.

Issue: {title}

Reply with exactly one JSON object per turn, nothing else:
  {{"action": "read", "path": "src/file.py"}}
  {{"action": "write", "path": "src/file.py", "content": "full new file content"}}
  {{"action": "run", "command": "python -m pytest -q"}}
  {{"action": "done", "summary": "one line about what changed"}}

Rules:
- read a file before you rewrite it
- keep the diff small; no drive-by refactors
- run the tests before saying done
- if the issue is unclear, make the smallest defensible change and say so
- never touch files outside the repository
"""


def run_agent(
    workspace: Path,
    issue_title: str,
    issue_body: str,
    respond,
    max_steps: int = 12,
) -> AgentResult:
    """`respond` takes the message list and returns the model's reply text."""
    system = SYSTEM_PROMPT.format(title=issue_title)
    messages = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": f"Issue body:\n{issue_body[:6000]}\n\nStep 1: reply with one JSON action.",
        },
    ]
    transcript: list[str] = []
    for step in range(1, max_steps + 1):
        reply = respond(messages)
        try:
            action = parse_action(reply)
        except ActionError as exc:
            observation = f"error: {exc}. Reply with one JSON action."
            messages += [
                {"role": "assistant", "content": reply},
                {"role": "user", "content": observation},
            ]
            transcript.append(f"step {step}: {observation}")
            continue
        if action["action"] == "done":
            summary = str(action.get("summary", "")).strip()
            transcript.append(f"step {step}: done - {summary}")
            return AgentResult(True, summary, transcript, step)
        observation = execute_action(workspace, action)
        first = observation.splitlines()[0] if observation else "ok"
        transcript.append(f"step {step}: {action['action']} -> {first[:120]}")
        messages += [
            {"role": "assistant", "content": reply},
            {
                "role": "user",
                "content": (
                    f"Result:\n{observation[:MAX_OBSERVATION]}\n\n"
                    "Next step: one JSON action."
                ),
            },
        ]
    return AgentResult(False, "step limit reached", transcript, max_steps)


def model_config() -> dict:
    return {
        "endpoint": os.environ.get("CONTRIB_MODEL_URL") or DEFAULT_ENDPOINT,
        "model": os.environ.get("CONTRIB_MODEL") or DEFAULT_MODEL,
        "token": os.environ.get("CONTRIB_MODEL_TOKEN") or "",
    }


def make_responder() -> callable:
    config = model_config()
    if not config["token"]:
        raise AgentError(
            "no model key. Set CONTRIB_MODEL_TOKEN to a key for any "
            "OpenAI-compatible endpoint (CONTRIB_MODEL_URL / CONTRIB_MODEL override the default)."
        )

    def respond(messages: list[dict]) -> str:
        return chat(messages, **config)

    return respond


def chat(messages: list[dict], endpoint: str, model: str, token: str, timeout: int = 180) -> str:
    import urllib.error
    import urllib.request

    payload = json.dumps({"model": model, "messages": messages, "temperature": 0}).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise AgentError(f"model call failed: HTTP {exc.code} - {detail}") from exc
    except Exception as exc:  # noqa: BLE001 - network errors of every shape
        raise AgentError(f"model call failed: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AgentError(f"model returned non-JSON ({len(raw)} bytes): {raw[:200]!r}") from exc
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise AgentError(f"unexpected model response: {str(data)[:300]}") from exc
