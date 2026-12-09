from datetime import datetime, timezone

from contrib.scoring import score_issue

NOW = datetime(2026, 12, 7, tzinfo=timezone.utc)


def issue(**overrides):
    base = {
        "number": 1,
        "title": "Fix crash",
        "url": "https://github.com/a/b/issues/1",
        "repository": {"nameWithOwner": "a/b"},
        "updatedAt": "2026-12-06T00:00:00Z",
        "commentsCount": 0,
        "labels": [],
        "assignees": [],
    }
    base.update(overrides)
    return base


def meta(**overrides):
    base = {"stargazers_count": 500, "pushed_at": "2026-12-06T00:00:00Z"}
    base.update(overrides)
    return base


def test_active_repo_beats_stale_repo():
    fresh = score_issue(issue(), meta(), now=NOW)
    stale = score_issue(issue(), meta(pushed_at="2024-01-01T00:00:00Z"), now=NOW)
    assert fresh.score > stale.score


def test_crowded_issue_scores_lower():
    quiet = score_issue(issue(commentsCount=0), meta(), now=NOW)
    busy = score_issue(issue(commentsCount=12), meta(), now=NOW)
    assert quiet.score > busy.score


def test_assigned_issue_scores_lower():
    free = score_issue(issue(), meta(), now=NOW)
    taken = score_issue(issue(assignees=[{"login": "someone"}]), meta(), now=NOW)
    assert free.score > taken.score


def test_bounty_raises_score():
    plain = score_issue(issue(), meta(), now=NOW)
    paid = score_issue(issue(labels=[{"name": "bounty"}]), meta(), now=NOW)
    assert paid.score > plain.score


def test_score_is_bounded():
    top = score_issue(issue(), meta(stargazers_count=100000), now=NOW)
    bottom = score_issue(
        issue(commentsCount=50, assignees=[{"login": "x"}], updatedAt="2020-01-01T00:00:00Z"),
        meta(pushed_at="2020-01-01T00:00:00Z", stargazers_count=0),
        now=NOW,
    )
    assert 0 <= bottom.score <= top.score <= 100


def test_signals_are_returned_for_every_weight():
    scored = score_issue(issue(), meta(), now=NOW)
    assert {signal.name for signal in scored.signals} == {
        "maintainer_activity",
        "pr_merge_rate",
        "ci_health",
        "competition",
        "repo_traction",
        "issue_freshness",
        "bounty",
        "unassigned",
    }


def test_green_main_beats_red_main():
    green = score_issue(issue(), meta(ci_state="SUCCESS"), now=NOW)
    red = score_issue(issue(), meta(ci_state="FAILURE"), now=NOW)
    assert green.score > red.score


def test_merge_rate_changes_score():
    good = score_issue(issue(), meta(merge_ratio=0.9), now=NOW)
    bad = score_issue(issue(), meta(merge_ratio=0.1), now=NOW)
    assert good.score > bad.score
