from contrib.state import Store


def test_watch_roundtrip(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.watch("https://github.com/a/b/issues/1", "a/b", 1, "Fix it", 55)
    rows = store.watched()
    assert len(rows) == 1
    assert rows[0]["score"] == 55
    assert store.unwatch("https://github.com/a/b/issues/1")
    assert store.watched() == []
    store.close()


def test_watch_is_idempotent(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.watch("u", "a/b", 1, "one")
    store.watch("u", "a/b", 1, "two")
    assert len(store.watched()) == 1
    assert store.watched()[0]["title"] == "two"
    store.close()


def test_repo_meta_cache(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    assert store.get_repo_meta("a/b") is None
    store.put_repo_meta("a/b", 42, "Rust", "2026-01-01T00:00:00Z")
    meta = store.get_repo_meta("a/b")
    assert meta["stars"] == 42
    assert meta["language"] == "Rust"
    store.close()


def test_set_status(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.watch("u", "a/b", 1, "one")
    assert store.watched()[0]["status"] == "watching"
    store.set_status("u", "risky")
    assert store.watched()[0]["status"] == "risky"
    store.close()


def test_migrates_old_repo_meta_schema(tmp_path):
    import sqlite3
    from datetime import datetime, timezone

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE repo_meta (repo TEXT PRIMARY KEY, stars INTEGER NOT NULL DEFAULT 0,"
        " language TEXT, pushed_at TEXT, fetched_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO repo_meta VALUES (?, ?, ?, ?, ?)",
        ("a/b", 3, "Go", None, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()

    store = Store(path)
    meta = store.get_repo_meta("a/b")
    assert meta["stars"] == 3
    assert meta["ci_state"] is None
    store.close()
