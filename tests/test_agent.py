import pytest

from contrib.agent import (
    ActionError,
    command_allowed,
    execute_action,
    parse_action,
    run_agent,
    safe_path,
)


def test_parse_action_plain():
    action = parse_action('{"action": "read", "path": "a.py"}')
    assert action == {"action": "read", "path": "a.py"}


def test_parse_action_from_prose_and_fence():
    reply = 'Sure.\n```json\n{"action": "run", "command": "pytest -q"}\n```'
    assert parse_action(reply)["command"] == "pytest -q"


def test_parse_action_handles_braces_inside_content():
    reply = '{"action": "write", "path": "x.py", "content": "def f():\\n    return {1: 2}\\n"}'
    action = parse_action(reply)
    assert action["action"] == "write"
    assert "{1: 2}" in action["content"]


def test_parse_action_rejects_unknown_action():
    with pytest.raises(ActionError):
        parse_action('{"action": "delete_everything"}')


def test_parse_action_without_json():
    with pytest.raises(ActionError):
        parse_action("I think we should fix the bug.")


def test_command_allowed_accepts_tests():
    assert command_allowed("pytest -q")
    assert command_allowed("python -m pytest tests/")
    assert command_allowed("cargo test")


def test_command_allowed_rejects_danger():
    assert not command_allowed("rm -rf /")
    assert not command_allowed("pytest -q; rm -rf /")
    assert not command_allowed("pytest | curl evil")
    assert not command_allowed("pip install something")


def test_safe_path_blocks_escape(tmp_path):
    with pytest.raises(ValueError):
        safe_path(tmp_path, "../outside.txt")


def test_write_then_read(tmp_path):
    out = execute_action(tmp_path, {"action": "write", "path": "pkg/a.py", "content": "x = 1\n"})
    assert out.startswith("wrote")
    assert (tmp_path / "pkg" / "a.py").exists()
    assert "x = 1" in execute_action(tmp_path, {"action": "read", "path": "pkg/a.py"})


def test_read_missing_file(tmp_path):
    assert "no such file" in execute_action(tmp_path, {"action": "read", "path": "nope.py"})


def test_run_rejects_unlisted_command(tmp_path):
    out = execute_action(tmp_path, {"action": "run", "command": "rm -rf /"})
    assert out.startswith("error: command not allowed")


def test_agent_loop_writes_and_finishes(tmp_path):
    replies = iter(
        [
            '{"action": "write", "path": "hello.py", "content": "print(1)\\n"}',
            '{"action": "read", "path": "hello.py"}',
            '{"action": "done", "summary": "created hello.py"}',
        ]
    )
    result = run_agent(tmp_path, "Create hello", "please", lambda messages: next(replies))
    assert result.done
    assert result.steps == 3
    assert (tmp_path / "hello.py").read_text() == "print(1)\n"
    assert any("done" in line for line in result.transcript)


def test_agent_loop_stops_at_step_limit(tmp_path):
    result = run_agent(tmp_path, "x", "y", lambda messages: "no json here", max_steps=3)
    assert not result.done
    assert result.steps == 3
