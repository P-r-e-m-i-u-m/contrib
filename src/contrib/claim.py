"""Is this issue already claimed?

Three cheap checks decide it: assignees, linked pull requests, and comments
that sound like someone claimed the work. Anything older than a few weeks is
ignored, because people abandon claims all the time.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .gh import GhError, api

CLAIM_PATTERNS = (
    re.compile(r"\bi'?ll (take|do|work|handle|fix|grab)"),
    re.compile(r"\bi (can|want to|would like to) (take|work|do|fix|handle)"),
    re.compile(r"\bworking on (this|it)"),
    re.compile(r"\bcan i (take|work|claim)"),
    re.compile(r"\bassign (this to )?me\b"),
    re.compile(r"\bclaimed?\b"),
)

STALE_AFTER_DAYS = 45

GUIDELINE_FILES = (
    "CONTRIBUTING.md",
    ".github/CONTRIBUTING.md",
    ".github/pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
)

GUIDELINE_PATTERNS = {
    "issue-first policy": (r"open an issue", r"create an issue", r"file an issue", r"issue before"),
    "CLA required": (r"\bCLA\b", r"contributor license agreement"),
    "DCO / sign-off": (r"\bDCO\b", r"signed-off-by", r"sign-off"),
    "tests required": (r"tests? (are |is )?required", r"add tests", r"include tests"),
}

ISSUE_URL = re.compile(r"github\.com/([^/\s]+/[^/\s]+)/issues/(\d+)")
SHORT_REF = re.compile(r"([^/\s]+/[^/\s]+)[#\s](\d+)$")


@dataclass
class ClaimVerdict:
    status: str
    reasons: list[str] = field(default_factory=list)

    @property
    def safe(self) -> bool:
        return self.status == "safe"

    def headline(self) -> str:
        return {
            "safe": "Clear. Start working.",
            "risky": "Someone may already be on it. Read the comments before you invest.",
            "taken": "Taken. Pick another issue.",
            "closed": "This issue is closed.",
        }.get(self.status, self.status)


def parse_issue_ref(ref: str) -> tuple[str, int]:
    """Accept a GitHub issue URL or owner/repo#123."""
    match = ISSUE_URL.search(ref)
    if match:
        return match.group(1), int(match.group(2))
    match = SHORT_REF.search(ref.strip())
    if match:
        return match.group(1), int(match.group(2))
    raise ValueError(f"can't read an issue reference out of: {ref!r}")


def _parse(timestamp: str | None) -> datetime | None:
    if not timestamp:
        return None
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None


def assess_claim(
    issue: dict,
    comments: list[dict],
    timeline: list[dict],
    me: str = "",
    now: datetime | None = None,
) -> ClaimVerdict:
    now = now or datetime.now(timezone.utc)
    state = issue.get("state", "open")
    if state != "open":
        return ClaimVerdict("closed", [f"issue state is {state}"])

    mine = {me.lower()} if me else set()
    assignees = [(assignee or {}).get("login", "") for assignee in issue.get("assignees") or []]
    other_assignees = [login for login in assignees if login.lower() not in mine]
    if other_assignees:
        return ClaimVerdict("taken", [f"assigned to {', '.join(other_assignees)}"])

    reasons: list[str] = []

    for event in timeline:
        if event.get("event") != "cross-referenced":
            continue
        source = (event.get("source") or {}).get("issue") or {}
        if source.get("pull_request"):
            reasons.append(f"linked PR #{source.get('number')} ({source.get('state', 'unknown')})")

    cutoff = now - timedelta(days=STALE_AFTER_DAYS)
    for comment in comments:
        login = ((comment.get("user") or {}).get("login") or "")
        if login.lower() in mine or login.endswith("[bot]"):
            continue
        created = _parse(comment.get("created_at"))
        if created and created < cutoff:
            continue
        body = (comment.get("body") or "").lower()
        if any(pattern.search(body) for pattern in CLAIM_PATTERNS):
            day = (comment.get("created_at") or "")[:10]
            reasons.append(f"{login or 'someone'} said they were taking it ({day})")

    if reasons:
        return ClaimVerdict("risky", reasons)
    return ClaimVerdict("safe", ["no assignee, no linked PR, no claim comments"])


def fetch_claim_data(repo: str, number: int) -> tuple[dict, list[dict], list[dict]]:
    issue = api(f"repos/{repo}/issues/{number}") or {}
    comments = api(f"repos/{repo}/issues/{number}/comments?per_page=100") or []
    timeline = api(f"repos/{repo}/issues/{number}/timeline?per_page=100") or []
    return issue, comments, timeline


def detect_requirements(texts: dict[str, str]) -> list[str]:
    """Grep contribution guidelines for rules that bounce good PRs."""
    found: dict[str, str] = {}
    for source, text in texts.items():
        for kind, patterns in GUIDELINE_PATTERNS.items():
            if kind in found:
                continue
            if any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns):
                found[kind] = source
    return [f"{kind} ({source})" for kind, source in found.items()]


def _file_text(path: str) -> str:
    try:
        data = api(path)
    except GhError:
        return ""
    if not isinstance(data, dict):
        return ""
    content = data.get("content") or ""
    if not content:
        return ""
    try:
        return base64.b64decode(content).decode("utf-8", "replace")
    except ValueError:
        return ""


def repo_guidelines(repo: str) -> list[str]:
    """What this repo's own docs demand before a PR is even read."""
    texts = {}
    for name in GUIDELINE_FILES:
        text = _file_text(f"repos/{repo}/contents/{name}")
        if text:
            texts[name] = text
    return detect_requirements(texts)
