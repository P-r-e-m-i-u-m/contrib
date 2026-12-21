"""Issue discovery: query GitHub, enrich repos, score everything."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import urlencode

from .gh import GhError, api, run_gh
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
        "ci_state": None,
        "merge_ratio": None,
    }
    store.put_repo_meta(
        repo, meta["stars"], meta["language"], meta["pushed_at"],
        meta["ci_state"], meta["merge_ratio"],
    )
    return meta


def repo_aliases(repos: list[str], full: bool = True) -> tuple[str, dict[str, str]]:
    """Build one GraphQL query fetching several repos at once.

    `full` adds PR and CI fields; restricted tokens (like the default GitHub
    Actions token) may not be allowed to read those.
    """
    aliases: dict[str, str] = {}
    parts = []
    for index, repo in enumerate(repos):
        owner, _, name = repo.partition("/")
        alias = f"r{index}"
        aliases[alias] = repo
        fields = "stargazers { totalCount } primaryLanguage { name } pushedAt"
        if full:
            fields += (
                " defaultBranchRef { target { ... on Commit { statusCheckRollup { state } } } }"
                " pullRequests(last: 30, states: [MERGED, CLOSED]) { nodes { merged } }"
            )
        parts.append(f'{alias}: repository(owner: "{owner}", name: "{name}") {{ {fields} }}')
    return "query { " + " ".join(parts) + " }", aliases


def _graphql(repos: list[str], full: bool) -> tuple[dict, dict[str, str]]:
    query, aliases = repo_aliases(repos, full=full)
    out = run_gh("api", "graphql", "-f", f"query={query}")
    data = (json.loads(out) or {}).get("data") or {}
    return data, aliases


def fetch_repo_meta_batch(repos: list[str]) -> dict[str, dict]:
    data: dict = {}
    aliases: dict[str, str] = {}
    for full in (True, False):
        try:
            data, aliases = _graphql(repos, full=full)
            break
        except GhError:
            continue
    else:
        # The token cannot use GraphQL on these repos at all. The caller
        # falls back to one REST call per repo, which works for public repos.
        return {}
    metas: dict[str, dict] = {}
    for alias, repo in aliases.items():
        node = data.get(alias)
        if not node:
            continue
        rollup = (
            ((node.get("defaultBranchRef") or {}).get("target") or {}).get("statusCheckRollup")
            or {}
        ).get("state")
        prs = (node.get("pullRequests") or {}).get("nodes") or []
        merged = sum(1 for pr in prs if pr.get("merged"))
        metas[repo] = {
            "repo": repo,
            "stars": int((node.get("stargazers") or {}).get("totalCount") or 0),
            "language": (node.get("primaryLanguage") or {}).get("name"),
            "pushed_at": node.get("pushedAt"),
            "ci_state": rollup,
            "merge_ratio": (merged / len(prs)) if len(prs) >= 5 else None,
        }
    return metas


def repo_meta_many(store: Store, repos: list[str], batch: int = 20) -> dict[str, dict]:
    """Cached metadata for many repos, missing ones fetched in GraphQL batches."""
    metas: dict[str, dict] = {}
    missing: list[str] = []
    for repo in repos:
        cached = store.get_repo_meta(repo)
        if cached:
            metas[repo] = cached
        else:
            missing.append(repo)

    for start in range(0, len(missing), batch):
        chunk = missing[start : start + batch]
        fetched = fetch_repo_meta_batch(chunk)
        for repo in chunk:
            meta = fetched.get(repo)
            if meta is None:
                meta = repo_meta(store, repo)  # GraphQL missed it - fall back to REST
                metas[repo] = meta
                continue
            store.put_repo_meta(
                repo,
                meta["stars"],
                meta["language"],
                meta["pushed_at"],
                meta.get("ci_state"),
                meta.get("merge_ratio"),
            )
            metas[repo] = meta
    return metas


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

    repos = []
    for issue in issues:
        repo = (issue.get("repository") or {}).get("nameWithOwner") or ""
        if repo and repo not in repos:
            repos.append(repo)
    metas = repo_meta_many(store, repos)

    scored: list[ScoredIssue] = []
    for issue in issues:
        repo = (issue.get("repository") or {}).get("nameWithOwner") or ""
        if not repo:
            continue
        meta = metas.get(repo) or repo_meta(store, repo)
        if language and (meta.get("language") or "").lower() != language.lower():
            continue
        if meta["stars"] < min_stars:
            continue
        score_meta = {
            "stargazers_count": meta["stars"],
            "pushed_at": meta["pushed_at"],
            "ci_state": meta.get("ci_state"),
            "merge_ratio": meta.get("merge_ratio"),
        }
        scored.append(score_issue(issue, score_meta, now=now))

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored
