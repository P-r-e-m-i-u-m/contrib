from contrib.daily import merge_ready, pick, render_digest
from contrib.models import ScoredIssue


def issue(number, score=50):
    return ScoredIssue(
        repo="a/b",
        number=number,
        title=f"issue {number}",
        url=f"https://github.com/a/b/issues/{number}",
        signals=[],
    )


def test_pick_prefers_safe_issues():
    issues = [issue(1), issue(2), issue(3)]
    verdicts = {
        issues[0].url: "risky",
        issues[1].url: "safe",
        issues[2].url: "safe",
    }
    picked = pick(issues, verdicts, count=2)
    assert [item.number for item, _ in picked] == [2, 3]


def test_pick_falls_back_when_nothing_is_safe():
    issues = [issue(1), issue(2)]
    picked = pick(issues, {issues[0].url: "risky"}, count=2)
    assert [item.number for item, _ in picked] == [1, 2]


def test_merge_ready_needs_green_ci_and_no_unresolved_review():
    prs = [
        {"number": 1, "repository": {"nameWithOwner": "a/b"}, "reviewDecision": "",
         "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}]},
        {"number": 2, "repository": {"nameWithOwner": "a/b"}, "reviewDecision": "CHANGES_REQUESTED",
         "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}]},
        {"number": 3, "repository": {"nameWithOwner": "a/b"}, "reviewDecision": "",
         "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "FAILURE"}]},
    ]
    assert [pr["number"] for pr in merge_ready(prs)] == [1]


def test_render_digest_has_both_sections():
    body = render_digest([(issue(1), "safe")], [], "2026-12-20")
    assert "Today's 2" in body
    assert "Ready to merge" in body
    assert "a/b#1" in body
    assert "None right now" in body


def test_render_digest_marks_risky():
    body = render_digest([(issue(1), "risky")], [], "2026-12-20")
    assert "[risky]" in body
