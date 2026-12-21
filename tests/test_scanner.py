import json

from contrib import scanner
from contrib.gh import GhError
from contrib.scanner import build_query, normalize_item, repo_aliases
from contrib.state import Store


def test_normalize_item_maps_rest_fields():
    item = {
        "number": 7,
        "title": "Fix it",
        "html_url": "https://github.com/a/b/issues/7",
        "repository_url": "https://api.github.com/repos/a/b",
        "updated_at": "2026-12-06T00:00:00Z",
        "comments": 3,
        "labels": [{"name": "bug"}],
        "assignees": [],
        "user": {"login": "someone"},
    }
    out = normalize_item(item)
    assert out["repository"] == {"nameWithOwner": "a/b"}
    assert out["url"] == "https://github.com/a/b/issues/7"
    assert out["commentsCount"] == 3
    assert out["updatedAt"] == "2026-12-06T00:00:00Z"


def test_build_query_with_label_and_bounty():
    query = build_query(label="good first issue", bounty=True)
    assert 'label:"good first issue"' in query
    assert "bounty" in query


def test_build_query_can_be_empty():
    assert build_query(label=None) == ""


def test_repo_aliases_builds_one_query():
    query, aliases = repo_aliases(["a/b", "c/d"])
    assert aliases == {"r0": "a/b", "r1": "c/d"}
    assert 'r0: repository(owner: "a", name: "b")' in query
    assert "stargazers { totalCount }" in query
    assert "defaultBranchRef" in query
    assert "pullRequests" in query


def test_fetch_repo_meta_batch_parses_graphql(monkeypatch):
    payload = {
        "data": {
            "r0": {
                "stargazers": {"totalCount": 12},
                "primaryLanguage": {"name": "Rust"},
                "pushedAt": "2026-01-01T00:00:00Z",
                "defaultBranchRef": {"target": {"statusCheckRollup": {"state": "SUCCESS"}}},
                "pullRequests": {
                    "nodes": [
                        {"merged": True},
                        {"merged": True},
                        {"merged": True},
                        {"merged": True},
                        {"merged": False},
                    ]
                },
            }
        }
    }
    monkeypatch.setattr(scanner, "run_gh", lambda *args: json.dumps(payload))
    metas = scanner.fetch_repo_meta_batch(["a/b"])
    assert metas["a/b"]["stars"] == 12
    assert metas["a/b"]["language"] == "Rust"
    assert metas["a/b"]["ci_state"] == "SUCCESS"
    assert metas["a/b"]["merge_ratio"] == 0.8


def test_repo_aliases_slim_query_has_no_pr_fields():
    query, _ = repo_aliases(["a/b"], full=False)
    assert "pullRequests" not in query
    assert "defaultBranchRef" not in query
    assert "stargazers { totalCount }" in query


def test_fetch_repo_meta_batch_falls_back_when_token_is_limited(monkeypatch):
    calls = []

    def fake_run(*args):
        calls.append(args)
        if len(calls) == 1:
            raise GhError("gh: Resource not accessible by integration")
        return json.dumps(
            {"data": {"r0": {"stargazers": {"totalCount": 5}, "pushedAt": None}}}
        )

    monkeypatch.setattr(scanner, "run_gh", fake_run)
    metas = scanner.fetch_repo_meta_batch(["a/b"])
    assert len(calls) == 2
    assert metas["a/b"]["stars"] == 5
    assert metas["a/b"]["merge_ratio"] is None


def test_fetch_repo_meta_batch_gives_up_when_graphql_is_forbidden(monkeypatch):
    def deny(*args):
        raise GhError("gh: Resource not accessible by integration")

    monkeypatch.setattr(scanner, "run_gh", deny)
    assert scanner.fetch_repo_meta_batch(["a/b"]) == {}


def test_repo_meta_many_reads_cache_without_calling_github(tmp_path, monkeypatch):
    store = Store(tmp_path / "db.sqlite")
    store.put_repo_meta("a/b", 5, "Go", "2026-01-01T00:00:00Z")
    calls = []
    monkeypatch.setattr(scanner, "fetch_repo_meta_batch", lambda repos: calls.append(repos) or {})
    metas = scanner.repo_meta_many(store, ["a/b"])
    assert metas["a/b"]["stars"] == 5
    assert calls == []
    store.close()
