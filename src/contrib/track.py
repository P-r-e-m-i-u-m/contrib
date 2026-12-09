"""Your open PRs and their state, flattened into one list."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from .gh import run_gh

PR_FIELDS = "number,title,url,reviewDecision,statusCheckRollup,isDraft,updatedAt,createdAt"

PR_URL = re.compile(r"github\.com/([^/\s]+/[^/\s]+)/pull/(\d+)")
PR_SHORT = re.compile(r"([^/\s]+/[^/\s]+)#(\d+)$")

STALE_AFTER_DAYS = 30

FAILING = {"FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE", "ERROR"}
PENDING = {"PENDING", "IN_PROGRESS", "QUEUED", "EXPECTED", "WAITING", ""}


def ci_state(rollup: list[dict] | None) -> str:
    if not rollup:
        return "none"
    states = []
    for check in rollup:
        conclusion = (check.get("conclusion") or "").upper()
        status = (check.get("status") or check.get("state") or "").upper()
        if conclusion in FAILING or status in {"ERROR", "FAILURE"}:
            states.append("fail")
        elif status in PENDING or (not conclusion and check.get("__typename") == "CheckRun"):
            states.append("pending")
        else:
            states.append("pass")
    if "fail" in states:
        return "fail"
    if "pending" in states:
        return "pending"
    return "pass"


def open_prs(limit: int = 30) -> list[dict]:
    """All my open PRs across GitHub, with CI and review state.

    `gh pr list` only works inside one repo, so we first search globally for
    the list, then enrich each repo with a single call (not one per PR).
    """
    found = json.loads(
        run_gh(
            "search",
            "prs",
            "--author",
            "@me",
            "--state",
            "open",
            "--limit",
            str(limit),
            "--json",
            "number,title,url,repository,isDraft,updatedAt",
        )
    )

    repos: dict[str, set[int]] = {}
    for pr in found:
        repo = (pr.get("repository") or {}).get("nameWithOwner")
        if repo:
            repos.setdefault(repo, set()).add(pr["number"])

    enriched: dict[tuple[str, int], dict] = {}
    for repo, numbers in repos.items():
        out = run_gh(
            "pr",
            "list",
            "-R",
            repo,
            "--author",
            "@me",
            "--state",
            "open",
            "--limit",
            "50",
            "--json",
            PR_FIELDS,
        )
        for pr in json.loads(out):
            if pr["number"] in numbers:
                pr["repository"] = {"nameWithOwner": repo}
                enriched[(repo, pr["number"])] = pr

    # Preserve the global search order, fall back to the search payload when
    # enrichment missed a PR (e.g. it was closed between the two calls).
    result = []
    for pr in found:
        repo = (pr.get("repository") or {}).get("nameWithOwner", "")
        result.append(enriched.get((repo, pr["number"]), pr))
    return result


def merged_prs(limit: int = 200) -> list[dict]:
    out = run_gh(
        "search",
        "prs",
        "--author",
        "@me",
        "--merged",
        "--limit",
        str(limit),
        "--json",
        "number,title,url,repository,closedAt",
    )
    return json.loads(out)


def parse_pr_ref(ref: str) -> tuple[str, int]:
    """Accept a PR URL or owner/repo#123."""
    match = PR_URL.search(ref)
    if match:
        return match.group(1), int(match.group(2))
    match = PR_SHORT.search(ref.strip())
    if match:
        return match.group(1), int(match.group(2))
    raise ValueError(f"can't read a PR reference out of: {ref!r}")


def age_days(created_at: str | None, now: datetime | None = None) -> int | None:
    if not created_at:
        return None
    now = now or datetime.now(timezone.utc)
    try:
        then = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max((now - then).days, 0)


def pr_detail(repo: str, number: int) -> dict:
    out = run_gh(
        "pr",
        "view",
        str(number),
        "-R",
        repo,
        "--json",
        "number,title,url,createdAt,reviewDecision,statusCheckRollup,isDraft,author",
    )
    return json.loads(out)


def draft_nudge(days_open: int, ci: str = "none", review: str = "pending") -> str:
    """A follow-up comment a human would actually send. It is never posted for you."""
    lines = [
        f"Hi! Just checking in on this PR ({days_open} days old). "
        "Is there anything you would like changed before it can be reviewed?"
    ]
    if ci == "fail":
        lines.append(
            "CI is failing right now - happy to fix it if you can point me "
            "at the check that matters."
        )
    if (review or "").upper() == "CHANGES_REQUESTED":
        lines.append("I see changes were requested - I am on them.")
    lines.append("Happy to split it up or drop it if it is not a fit. Thanks!")
    return " ".join(lines)
