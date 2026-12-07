"""Is this issue already claimed?

Three cheap checks decide it: assignees, linked pull requests, and comments
that sound like someone claimed the work. Anything older than a few weeks is
ignored, because people abandon claims all the time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .gh import api

CLAIM_PATTERNS = (
    re.compile(r"\bi'?ll (take|do|work|handle|fix|grab)"),
    re.compile(r"\bi (can|want to|would like to) (take|work|do|fix|handle)"),
    re.compile(r"\bworking on (this|it)"),
    re.compile(r"\bcan i (take|work|claim)"),
    re.compile(r"\bassign (this to )?me\b"),
    re.compile(r"\bclaimed?\b"),
)

STALE_AFTER_DAYS = 45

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
