"""The daily two: pick issues worth merging today, keep one rolling issue updated."""

from __future__ import annotations

import json
from contextlib import suppress
from datetime import datetime, timezone

from .claim import assess_claim, fetch_claim_data
from .gh import GhError, current_user, run_gh
from .models import ScoredIssue
from .scanner import scan
from .state import Store
from .track import ci_state, open_prs

ISSUE_TITLE = "Today's 2"
LABEL = "daily"
CHECK_TOP = 8


def pick(
    issues: list[ScoredIssue],
    verdicts: dict[str, str],
    count: int = 2,
) -> list[tuple[ScoredIssue, str]]:
    """Prefer claim-safe issues, fall back to the best of the rest."""
    safe: list[tuple[ScoredIssue, str]] = []
    rest: list[tuple[ScoredIssue, str]] = []
    for issue in issues:
        verdict = verdicts.get(issue.url, "unknown")
        (safe if verdict == "safe" else rest).append((issue, verdict))
    return (safe + rest)[:count]


def merge_ready(prs: list[dict]) -> list[dict]:
    """Green CI and nothing requested against it."""
    ready = []
    for pr in prs:
        review = (pr.get("reviewDecision") or "").upper()
        if ci_state(pr.get("statusCheckRollup")) == "pass" and review in {"", "APPROVED"}:
            ready.append(pr)
    return ready


def render_digest(
    picked: list[tuple[ScoredIssue, str]],
    prs: list[dict],
    day: str,
) -> str:
    lines = [f"## {day}", "", "### Today's 2", ""]
    if not picked:
        lines.append("Nothing worth it today. Loosen the filters or review something instead.")
    for index, (issue, verdict) in enumerate(picked, 1):
        why = " · ".join(signal.detail for signal in issue.top_signals(3))
        warn = "" if verdict == "safe" else f"  [{verdict}]"
        lines.append(
            f"{index}. [{issue.repo}#{issue.number}]({issue.url})  score {issue.score}{warn}"
        )
        lines.append(f"   {issue.title}")
        lines.append(f"   {why}")
    lines += ["", "### Ready to merge", ""]
    if prs:
        for pr in prs:
            repo = (pr.get("repository") or {}).get("nameWithOwner", "?")
            lines.append(f"- [{repo}#{pr['number']}]({pr['url']}) - {pr['title']}")
    else:
        lines.append("None right now. Green CI + no requested changes = ready.")
    lines += ["", "_Updated by `contrib daily`._"]
    return "\n".join(lines)


def publish_digest(body: str) -> str:
    """Create or update the single rolling issue. Returns what happened."""
    with suppress(GhError):
        run_gh("label", "create", LABEL, "--description", "Daily contributor digest")
    listing = run_gh(
        "issue", "list", "--state", "open", "--label", LABEL, "--limit", "1", "--json", "number"
    )
    rows = json.loads(listing)
    if rows:
        number = str(rows[0]["number"])
        run_gh("issue", "edit", number, "--body", body)
        return f"updated issue #{number}"
    created = run_gh(
        "issue", "create", "--title", ISSUE_TITLE, "--body", body, "--label", LABEL
    )
    return created.strip()


def daily_picks(
    store: Store, count: int = 2, limit: int = 20, label: str = "good first issue"
) -> tuple[list[tuple[ScoredIssue, str]], list[dict]]:
    issues = scan(store, label=label, limit=limit)
    me = current_user()
    verdicts: dict[str, str] = {}
    for issue in issues[:CHECK_TOP]:
        try:
            data, comments, timeline = fetch_claim_data(issue.repo, issue.number)
            verdicts[issue.url] = assess_claim(data, comments, timeline, me=me).status
        except GhError:
            verdicts[issue.url] = "unknown"
    picked = pick(issues[:CHECK_TOP], verdicts, count)
    prs = merge_ready(open_prs(20))
    return picked, prs


def build_daily(
    store: Store, count: int = 2, limit: int = 20, label: str = "good first issue"
) -> str:
    picked, prs = daily_picks(store, count=count, limit=limit, label=label)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return render_digest(picked, prs, day)
