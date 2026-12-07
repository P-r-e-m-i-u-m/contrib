from contrib.scanner import build_query, normalize_item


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
