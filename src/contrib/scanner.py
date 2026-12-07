"""Issue discovery: query GitHub, enrich repos, score everything."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlencode

from .gh import api
from .models import ScoredIssue
from .scoring import score_issue
from .state import Store


def build_query(
    label: str | None = "good first issue",
    bounty: bool = False,
    text: str | None = None,
) -> str:
    parts = []
    if bounty:
        parts.append("bounty")
    if label:
        parts.append(f'label:"{label}"')
    if text:
        parts.append(text)
    return " ".join(parts)


def normalize_item(item: dict) -> dict:
    """Map a REST search item onto the shape the scorer expects."""
    repo_url = item.get("repository_url") or ""
    repo = repo_url.split("/repos/")[-1] if "/repos/" in repo_url else "unknown/repo"
    return {
        "number": item.get("number", 0),
        "title": item.get("title", ""),
        "url": item.get("html_url", ""),
        "repository": {"nameWithOwner": repo},
        "updatedAt": item.get("updated_at"),
        "commentsCount": item.get("comments", 0),
        "labels": item.get("labels") or [],
        "assignees": item.get("assignees") or [],
        "author": item.get("user"),
    }


def search_issues(query: str, limit: int = 30) -> list[dict]:
    """Search open, unassigned issues through the REST API.

    We call `gh api` directly instead of `gh search issues`, because the
    latter mangles some queries (a plain `label:"good first issue" no:assignee`
    came back with a single result while the API counted 365k).
    """
    q = " ".join(part for part in (query, "is:issue is:open no:assignee") if part)
    params = urlencode(
        {"q": q, "per_page": min(limit, 100), "sort": "updated", "order": "desc"}
    )
    data = api(f"search/issues?{params}") or {}
    return [normalize_item(item) for item in data.get("items", [])]


def repo_meta(store: Store, repo: str) -> dict:
    cached = store.get_repo_meta(repo)
    if cached:
        return cached
    data = api(f"repos/{repo}") or {}
    meta = {
        "repo": repo,
        "stars": int(data.get("stargazers_count") or 0),
        "language": data.get("language"),
        "pushed_at": data.get("pushed_at"),
    }
    store.put_repo_meta(repo, meta["stars"], meta["language"], meta["pushed_at"])
    return meta


def scan(
    store: Store,
    label: str | None = "good first issue",
    bounty: bool = False,
    text: str | None = None,
    language: str | None = None,
    min_stars: int = 0,
    limit: int = 30,
    now: datetime | None = None,
) -> list[ScoredIssue]:
    now = now or datetime.now(timezone.utc)
    issues = search_issues(build_query(label=label, bounty=bounty, text=text), limit=limit)

    metas: dict[str, dict] = {}
    scored: list[ScoredIssue] = []
    for issue in issues:
        repo = (issue.get("repository") or {}).get("nameWithOwner") or ""
        if not repo:
            continue
        if repo not in metas:
            metas[repo] = repo_meta(store, repo)
        meta = metas[repo]
        if language and (meta.get("language") or "").lower() != language.lower():
            continue
        if meta["stars"] < min_stars:
            continue
        score_meta = {"stargazers_count": meta["stars"], "pushed_at": meta["pushed_at"]}
        scored.append(score_issue(issue, score_meta, now=now))

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored
