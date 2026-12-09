from datetime import datetime, timezone

from contrib.track import age_days, ci_state, draft_nudge, parse_pr_ref


def test_no_checks_means_none():
    assert ci_state(None) == "none"
    assert ci_state([]) == "none"


def test_all_success():
    rollup = [
        {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SUCCESS"},
        {"__typename": "StatusContext", "state": "SUCCESS"},
    ]
    assert ci_state(rollup) == "pass"


def test_any_failure_wins():
    rollup = [
        {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SUCCESS"},
        {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "FAILURE"},
    ]
    assert ci_state(rollup) == "fail"


def test_cancelled_counts_as_failure():
    assert ci_state([{"status": "COMPLETED", "conclusion": "CANCELLED"}]) == "fail"


def test_running_check_is_pending():
    rollup = [{"__typename": "CheckRun", "status": "IN_PROGRESS", "conclusion": ""}]
    assert ci_state(rollup) == "pending"


def test_age_days():
    now = datetime(2026, 12, 9, tzinfo=timezone.utc)
    assert age_days("2026-12-01T00:00:00Z", now) == 8
    assert age_days(None, now) is None
    assert age_days("not a date", now) is None


def test_draft_nudge_mentions_age():
    assert "45 days" in draft_nudge(45)


def test_draft_nudge_reacts_to_red_ci():
    assert "CI is failing" in draft_nudge(10, ci="fail")


def test_draft_nudge_reacts_to_requested_changes():
    assert "changes were requested" in draft_nudge(10, review="CHANGES_REQUESTED")


def test_parse_pr_ref():
    assert parse_pr_ref("https://github.com/a/b/pull/7") == ("a/b", 7)
    assert parse_pr_ref("a/b#7") == ("a/b", 7)


def test_failure_beats_pending():
    rollup = [
        {"status": "IN_PROGRESS", "conclusion": ""},
        {"status": "COMPLETED", "conclusion": "TIMED_OUT"},
    ]
    assert ci_state(rollup) == "fail"
