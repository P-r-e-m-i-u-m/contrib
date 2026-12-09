"""Small SQLite store: cached repo metadata and the issues you watch."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def default_home() -> Path:
    override = os.environ.get("CONTRIB_HOME")
    if override:
        return Path(override)
    return Path.home() / ".contrib"


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or default_home() / "contrib.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self._migrate()

    def _migrate(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS repo_meta (
                repo TEXT PRIMARY KEY,
                stars INTEGER NOT NULL DEFAULT 0,
                language TEXT,
                pushed_at TEXT,
                fetched_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS watched (
                url TEXT PRIMARY KEY,
                repo TEXT NOT NULL,
                number INTEGER NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'watching',
                score INTEGER,
                added_at TEXT NOT NULL
            );
            """
        )
        columns = {row["name"] for row in self.conn.execute("PRAGMA table_info(repo_meta)")}
        for name, kind in (("ci_state", "TEXT"), ("merge_ratio", "REAL")):
            if name not in columns:
                self.conn.execute(f"ALTER TABLE repo_meta ADD COLUMN {name} {kind}")
        self.conn.commit()

    # -- repo metadata cache ---------------------------------------

    def get_repo_meta(self, repo: str, max_age_hours: int = 24) -> dict | None:
        row = self.conn.execute("SELECT * FROM repo_meta WHERE repo = ?", (repo,)).fetchone()
        if row is None:
            return None
        fetched = datetime.fromisoformat(row["fetched_at"])
        age = datetime.now(timezone.utc) - fetched
        if age.total_seconds() > max_age_hours * 3600:
            return None
        return dict(row)

    def put_repo_meta(
        self,
        repo: str,
        stars: int,
        language: str | None,
        pushed_at: str | None,
        ci_state: str | None = None,
        merge_ratio: float | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO repo_meta"
            " (repo, stars, language, pushed_at, ci_state, merge_ratio, fetched_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                repo,
                stars,
                language,
                pushed_at,
                ci_state,
                merge_ratio,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()

    # -- watched issues ---------------------------------------------

    def watch(self, url: str, repo: str, number: int, title: str, score: int | None = None) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO watched (url, repo, number, title, score, added_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (url, repo, number, title, score, datetime.now(timezone.utc).isoformat()),
        )
        self.conn.commit()

    def unwatch(self, url: str) -> bool:
        cursor = self.conn.execute("DELETE FROM watched WHERE url = ?", (url,))
        self.conn.commit()
        return cursor.rowcount > 0

    def set_status(self, url: str, status: str) -> None:
        self.conn.execute("UPDATE watched SET status = ? WHERE url = ?", (status, url))
        self.conn.commit()

    def watched(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM watched ORDER BY added_at DESC").fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        self.conn.close()
