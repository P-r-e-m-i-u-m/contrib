from datetime import datetime, timedelta, timezone

from contrib.claim import assess_claim, detect_requirements, parse_issue_ref

NOW = datetime(2026, 12, 7, tzinfo=timezone.utc)


def comment(login, body, days_ago=1):
    stamp = (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")
    return {"user": {"login": login}, "body": body, "created_at": stamp}


def test_unclaimed_issue_is_safe():
    verdict = assess_claim({"state": "open", "assignees": []}, [], [], me="me", now=NOW)
    assert verdict.status == "safe"
    assert verdict.safe


def test_assignee_means_taken():
    verdict = assess_claim(
        {"state": "open", "assignees": [{"login": "other"}]}, [], [], me="me", now=NOW
    )
    assert verdict.status == "taken"


def test_my_own_assignee_does_not_count():
    verdict = assess_claim(
        {"state": "open", "assignees": [{"login": "me"}]}, [], [], me="me", now=NOW
    )
    assert verdict.status == "safe"


def test_claim_comment_marks_risky():
    verdict = assess_claim(
        {"state": "open", "assignees": []},
        [comment("dev", "I'll take this one")],
        [],
        me="me",
        now=NOW,
    )
    assert verdict.status == "risky"
    assert any("dev" in reason for reason in verdict.reasons)


def test_old_claim_comment_is_ignored():
    verdict = assess_claim(
        {"state": "open", "assignees": []},
        [comment("dev", "I'll take this", days_ago=90)],
        [],
        me="me",
        now=NOW,
    )
    assert verdict.status == "safe"


def test_my_own_comment_is_ignored():
    verdict = assess_claim(
        {"state": "open", "assignees": []},
        [comment("me", "working on it")],
        [],
        me="me",
        now=NOW,
    )
    assert verdict.status == "safe"


def test_bot_comment_is_ignored():
    verdict = assess_claim(
        {"state": "open", "assignees": []},
        [comment("stale[bot]", "can i take this")],
        [],
        me="me",
        now=NOW,
    )
    assert verdict.status == "safe"


def test_linked_pr_marks_risky():
    timeline = [
        {
            "event": "cross-referenced",
            "source": {"issue": {"pull_request": {"url": "x"}, "number": 7, "state": "open"}},
        }
    ]
    verdict = assess_claim(
        {"state": "open", "assignees": []}, [], timeline, me="me", now=NOW
    )
    assert verdict.status == "risky"
    assert any("#7" in reason for reason in verdict.reasons)


def test_closed_issue():
    verdict = assess_claim({"state": "closed", "assignees": []}, [], [], me="me", now=NOW)
    assert verdict.status == "closed"


def test_parse_issue_ref():
    assert parse_issue_ref("https://github.com/rust-lang/rust/issues/123") == (
        "rust-lang/rust",
        123,
    )
    assert parse_issue_ref("rust-lang/rust#123") == ("rust-lang/rust", 123)
    assert parse_issue_ref("rust-lang/rust 123") == ("rust-lang/rust", 123)


def test_detect_requirements_reads_contributing_and_pr_template():
    rules = detect_requirements(
        {
            "CONTRIBUTING.md": "Please open an issue before sending a PR.",
            ".github/pull_request_template.md": "By submitting you sign the CLA.",
        }
    )
    assert any(rule.startswith("issue-first") for rule in rules)
    assert any(rule.startswith("CLA") for rule in rules)


def test_detect_requirements_empty():
    assert detect_requirements({}) == []
