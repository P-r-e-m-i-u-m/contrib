"""Turn raw GitHub data into a "will this merge?" score.

Every signal is normalized to 0..1 and carries a weight. The weights are
deliberately boring: maintainer activity and competition decide most of the
outcome, everything else is a tie-breaker. The point is not to be clever,
the point is to be explainable.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

from .models import ScoredIssue, Signal

WEIGHTS = {
    "maintainer_activity": 0.25,
    "pr_merge_rate": 0.15,
    "ci_health": 0.10,
    "competition": 0.20,
    "repo_traction": 0.10,
    "issue_freshness": 0.05,
    "bounty": 0.10,
    "unassigned": 0.05,
}

BOUNTY_HINTS = ("bounty", "reward", "cash", "paid", "sponsor", "💎")


def _parse(timestamp: str | None) -> datetime | None:
    if not timestamp:
        return None
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None


def _days_since(timestamp: str | None, now: datetime) -> float | None:
    moment = _parse(timestamp)
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max((now - moment).total_seconds() / 86400.0, 0.0)


def activity_value(pushed_at: str | None, now: datetime) -> tuple[float, str]:
    days = _days_since(pushed_at, now)
    if days is None:
        return 0.2, "no push date"
    for limit, value, label in (
        (7, 1.0, "pushed this week"),
        (30, 0.85, "pushed this month"),
        (90, 0.6, "pushed this quarter"),
        (180, 0.35, "pushed in the last 6 months"),
        (365, 0.15, "pushed in the last year"),
    ):
        if days <= limit:
            return value, label
    return 0.05, "stale for over a year"


def competition_value(comments: int) -> tuple[float, str]:
    if comments <= 0:
        return 1.0, "no comments yet"
    if comments <= 2:
        return 0.8, f"{comments} comments"
    if comments <= 5:
        return 0.55, f"{comments} comments"
    if comments <= 10:
        return 0.3, f"{comments} comments, getting busy"
    return 0.1, f"{comments} comments, crowded"


def traction_value(stars: int) -> tuple[float, str]:
    return min(math.log10(max(stars, 0) + 1) / 4.0, 1.0), f"{stars} stars"


def freshness_value(updated_at: str | None, now: datetime) -> tuple[float, str]:
    days = _days_since(updated_at, now)
    if days is None:
        return 0.3, "unknown last update"
    if days <= 2:
        return 1.0, "active right now"
    if days <= 7:
        return 0.85, "active this week"
    if days <= 30:
        return 0.6, "active this month"
    if days <= 90:
        return 0.35, "last touched this quarter"
    return 0.1, "quiet for months"


def bounty_value(labels: list[str]) -> tuple[float, str]:
    hits = [label for label in labels if any(hint in label.lower() for hint in BOUNTY_HINTS)]
    if hits:
        return 1.0, f"bounty label: {', '.join(hits[:2])}"
    return 0.0, "no bounty"


def merge_rate_value(ratio: float | None) -> tuple[float, str]:
    """How many recent PRs got merged vs closed without merging."""
    if ratio is None:
        return 0.5, "not enough recent PRs"
    return ratio, f"{ratio:.0%} of recent PRs merged"


def ci_health_value(state: str | None) -> tuple[float, str]:
    if not state:
        return 0.3, "no CI on main"
    table = {
        "SUCCESS": (1.0, "main is green"),
        "EXPECTED": (0.5, "checks expected"),
        "PENDING": (0.5, "checks running"),
        "FAILURE": (0.1, "main is red"),
        "ERROR": (0.1, "main check errored"),
    }
    return table.get(state.upper(), (0.3, f"CI state {state.lower()}"))


def label_names(issue: dict) -> list[str]:
    labels = issue.get("labels") or []
    return [label.get("name", "") if isinstance(label, dict) else str(label) for label in labels]


def score_issue(
    issue: dict, repo_meta: dict | None = None, now: datetime | None = None
) -> ScoredIssue:
    """Score one issue. `issue` is gh search JSON, `repo_meta` is REST repo JSON."""
    now = now or datetime.now(timezone.utc)
    meta = repo_meta or {}
    repo = (issue.get("repository") or {}).get("nameWithOwner", "unknown/repo")
    comments = int(issue.get("commentsCount") or 0)
    assignees = issue.get("assignees") or []
    updated = issue.get("updatedAt") or issue.get("updated_at")
    stars = int(meta.get("stargazers_count") or meta.get("stars") or 0)

    signals: list[Signal] = []

    value, detail = activity_value(meta.get("pushed_at"), now)
    signals.append(Signal("maintainer_activity", WEIGHTS["maintainer_activity"], value, detail))

    value, detail = merge_rate_value(meta.get("merge_ratio"))
    signals.append(Signal("pr_merge_rate", WEIGHTS["pr_merge_rate"], value, detail))

    value, detail = ci_health_value(meta.get("ci_state"))
    signals.append(Signal("ci_health", WEIGHTS["ci_health"], value, detail))

    value, detail = competition_value(comments)
    signals.append(Signal("competition", WEIGHTS["competition"], value, detail))

    value, detail = traction_value(stars)
    signals.append(Signal("repo_traction", WEIGHTS["repo_traction"], value, detail))

    value, detail = freshness_value(updated, now)
    signals.append(Signal("issue_freshness", WEIGHTS["issue_freshness"], value, detail))

    value, detail = bounty_value(label_names(issue))
    signals.append(Signal("bounty", WEIGHTS["bounty"], value, detail))

    signals.append(
        Signal(
            "unassigned",
            WEIGHTS["unassigned"],
            0.1 if assignees else 1.0,
            "assigned already" if assignees else "nobody assigned",
        )
    )

    return ScoredIssue(
        repo=repo,
        number=int(issue.get("number", 0)),
        title=issue.get("title", ""),
        url=issue.get("url", ""),
        signals=signals,
    )
