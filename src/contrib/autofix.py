"""Run the agent on one issue end to end: clone, branch, edit, test, open a draft PR."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .agent import AgentResult, make_responder, run_agent
from .claim import parse_issue_ref
from .gh import api, current_user, run_gh

GIT_ID = ("-c", "user.name=contrib-autofix", "-c", "user.email=contrib@users.noreply.github.com")


@dataclass
class AutofixResult:
    repo: str
    number: int
    title: str
    agent: AgentResult
    changed: list[str]
    test_command: str | None
    test_ok: bool
    pr_url: str | None
    branch: str
    workspace: Path


def clone(repo: str, destination: Path) -> None:
    subprocess.run(
        ["git", "clone", "--depth", "1", f"https://github.com/{repo}.git", str(destination)],
        check=True,
        capture_output=True,
        text=True,
    )


def detect_test_command(workspace: Path) -> str | None:
    if (workspace / "Cargo.toml").exists():
        return "cargo test --quiet"
    if (workspace / "go.mod").exists():
        return "go test ./..."
    if (workspace / "package.json").exists():
        return "npm test --silent"
    if (
        (workspace / "pyproject.toml").exists()
        or (workspace / "pytest.ini").exists()
        or (workspace / "tests").is_dir()
    ):
        return "python -m pytest -q"
    return None


def changed_files(workspace: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(workspace), "status", "--porcelain"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return [line[3:].strip() for line in out.stdout.splitlines() if line.strip()]


def run_tests(workspace: Path, command: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=600,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return False, "tests timed out after 600s"
    output = ((proc.stdout or "") + (proc.stderr or ""))[-4000:]
    return proc.returncode == 0, output


def commit(workspace: Path, message: str) -> None:
    subprocess.run(["git", "-C", str(workspace), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(workspace), *GIT_ID, "commit", "-m", message],
        check=True,
        capture_output=True,
        text=True,
    )


def push_and_open_pr(workspace: Path, repo: str, branch: str, title: str, body: str) -> str:
    me = current_user()
    owner, name = repo.split("/", 1)
    if owner.lower() == me.lower():
        remote, head = "origin", branch
    else:
        run_gh("repo", "fork", repo, "--clone=false")
        remote, head = f"https://github.com/{me}/{name}.git", f"{me}:{branch}"
    proc = subprocess.run(
        ["git", "-C", str(workspace), "push", remote, f"HEAD:{branch}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"push failed: {(proc.stderr or proc.stdout).strip()}")
    return run_gh(
        "pr", "create", "--repo", repo, "--head", head, "--draft",
        "--title", title, "--body", body,
    ).strip()


def autofix(
    issue_ref: str,
    max_steps: int = 12,
    push: bool = True,
    keep: bool = False,
    respond=None,
    workspace: Path | None = None,
) -> AutofixResult:
    repo, number = parse_issue_ref(issue_ref)
    issue = api(f"repos/{repo}/issues/{number}") or {}
    title = issue.get("title") or f"issue {number}"
    body = issue.get("body") or ""

    workspace = workspace or Path(tempfile.mkdtemp(prefix="contrib-fix-"))
    if not (workspace / ".git").exists():
        clone(repo, workspace)
    branch = f"contrib/fix-{number}"
    subprocess.run(
        ["git", "-C", str(workspace), "checkout", "-B", branch],
        check=True,
        capture_output=True,
    )

    respond = respond or make_responder()
    agent_result = run_agent(workspace, title, body, respond, max_steps=max_steps)

    changed = changed_files(workspace)
    test_command = detect_test_command(workspace)
    test_ok, _ = (True, "no tests detected")
    if test_command:
        test_ok, _ = run_tests(workspace, test_command)

    pr_url = None
    if push and changed and (test_ok or not test_command):
        commit(workspace, f"fix: {title[:60]} (#{number})")
        pr_body = (
            f"Closes #{number}\n\n"
            "Opened by contrib-autofix, a bounded agent. It can only read and write "
            "files in the repo and run allowlisted test commands. Review the diff "
            "before merging.\n\n"
            f"Agent summary: {agent_result.summary or '(none)'}\n\n"
            f"Tests: `{test_command or 'none detected'}` -> "
            f"{'pass' if test_ok else 'fail'}"
        )
        pr_url = push_and_open_pr(workspace, repo, branch, f"fix: {title}", pr_body)

    if not (keep or (changed and not pr_url)):
        shutil.rmtree(workspace, ignore_errors=True)

    return AutofixResult(
        repo=repo,
        number=number,
        title=title,
        agent=agent_result,
        changed=changed,
        test_command=test_command,
        test_ok=test_ok,
        pr_url=pr_url,
        branch=branch,
        workspace=workspace,
    )
