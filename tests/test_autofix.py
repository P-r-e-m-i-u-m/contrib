from pathlib import Path

from contrib.autofix import detect_test_command


def test_detects_python(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text("")
    assert detect_test_command(tmp_path) == "python -m pytest -q"


def test_detects_cargo_first(tmp_path: Path):
    (tmp_path / "Cargo.toml").write_text("")
    (tmp_path / "pyproject.toml").write_text("")
    assert detect_test_command(tmp_path) == "cargo test --quiet"


def test_detects_node(tmp_path: Path):
    (tmp_path / "package.json").write_text("{}")
    assert detect_test_command(tmp_path) == "npm test --silent"


def test_nothing_detected(tmp_path: Path):
    assert detect_test_command(tmp_path) is None


def test_autofix_runs_agent_locally(tmp_path, monkeypatch):
    import subprocess

    from contrib.autofix import autofix

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "seed.txt").write_text("seed\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "seed"],
        cwd=tmp_path,
        check=True,
    )
    (tmp_path / "pyproject.toml").write_text("")
    monkeypatch.setattr(
        "contrib.autofix.api", lambda path: {"title": "Add a file", "body": "make check.py"}
    )
    replies = iter(
        [
            '{"action": "write", "path": "check.py", "content": "x = 1\\n"}',
            '{"action": "done", "summary": "added check.py"}',
        ]
    )
    result = autofix(
        "a/b#1", push=False, workspace=tmp_path, respond=lambda messages: next(replies)
    )
    assert result.agent.done
    assert "check.py" in result.changed
    assert result.pr_url is None
