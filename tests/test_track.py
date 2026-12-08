from contrib.track import ci_state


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


def test_failure_beats_pending():
    rollup = [
        {"status": "IN_PROGRESS", "conclusion": ""},
        {"status": "COMPLETED", "conclusion": "TIMED_OUT"},
    ]
    assert ci_state(rollup) == "fail"
