"""Thin wrapper around the GitHub CLI.

We shell out to `gh` instead of speaking HTTP ourselves: the user is already
logged in, tokens never enter this process, and enterprise hosts and scopes
keep working for free.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time

RETRIES = 2
RETRY_HINTS = ("rate limit", "403", "502", "503", "timeout")


class GhError(RuntimeError):
    """Raised when gh is missing or returns an error."""


def ensure_gh() -> None:
    if shutil.which("gh") is None:
        raise GhError(
            "GitHub CLI (gh) not found. Install it from https://cli.github.com, "
            "then run `gh auth login`."
        )


def run_gh(*args: str) -> str:
    ensure_gh()
    message = ""
    for attempt in range(RETRIES + 1):
        proc = subprocess.run(
            ["gh", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0:
            return proc.stdout
        message = (proc.stderr or proc.stdout or "").strip() or (
            f"`gh {' '.join(args)}` failed with exit code {proc.returncode}"
        )
        throttled = any(hint in message.lower() for hint in RETRY_HINTS)
        if attempt < RETRIES and throttled:
            time.sleep(2 * (attempt + 1))
            continue
        raise GhError(message)
    raise GhError(message)


def api(path: str) -> object:
    """GET an API path and decode its JSON payload."""
    out = run_gh("api", path)
    return json.loads(out) if out.strip() else None


def current_user() -> str:
    """Who am I? Installation tokens (GitHub Actions) cannot call /user, so fall back."""
    try:
        data = api("user") or {}
        if isinstance(data, dict) and data.get("login"):
            return data["login"]
    except GhError:
        pass
    return os.environ.get("GITHUB_ACTOR", "")
