"""Your open PRs and their state, flattened into one list."""

from __future__ import annotations

import json

from .gh import run_gh

PR_FIELDS = "number,title,url,reviewDecision,statusCheckRollup,isDraft,updatedAt"

FAILING = {"FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE", "ERROR"}
PENDING = {"PENDING", "IN_PROGRESS", "QUEUED", "EXPECTED", "WAITING", ""}


def ci_state(rollup: list[dict] | None) -> str:
    if not rollup:
        return "none"
    states = []
    for check in rollup:
        conclusion = (check.get("conclusion") or "").upper()
        status = (check.get("status") or check.get("state") or "").upper()
        if conclusion in FAILING or status in {"ERROR", "FAILURE"}:
            states.append("fail")
        elif status in PENDING or (not conclusion and check.get("__typename") == "CheckRun"):
            states.append("pending")
        else:
            states.append("pass")
    if "fail" in states:
        return "fail"
    if "pending" in states:
        return "pending"
    return "pass"


def open_prs(limit: int = 30) -> list[dict]:
    """All my open PRs across GitHub, with CI and review state.

    `gh pr list` only works inside one repo, so we first search globally for
    the list, then enrich each repo with a single call (not one per PR).
    """
    found = json.loads(
        run_gh(
            "search",
            "prs",
            "--author",
            "@me",
            "--state",
            "open",
            "--limit",
            str(limit),
            "--json",
            "number,title,url,repository,isDraft,updatedAt",
        )
    )

    repos: dict[str, set[int]] = {}
    for pr in found:
        repo = (pr.get("repository") or {}).get("nameWithOwner")
        if repo:
            repos.setdefault(repo, set()).add(pr["number"])

    enriched: dict[tuple[str, int], dict] = {}
    for repo, numbers in repos.items():
        out = run_gh(
            "pr",
            "list",
            "-R",
            repo,
            "--author",
            "@me",
            "--state",
            "open",
            "--limit",
            "50",
            "--json",
            PR_FIELDS,
        )
        for pr in json.loads(out):
            if pr["number"] in numbers:
                pr["repository"] = {"nameWithOwner": repo}
                enriched[(repo, pr["number"])] = pr

    # Preserve the global search order, fall back to the search payload when
    # enrichment missed a PR (e.g. it was closed between the two calls).
    result = []
    for pr in found:
        repo = (pr.get("repository") or {}).get("nameWithOwner", "")
        result.append(enriched.get((repo, pr["number"]), pr))
    return result


def merged_prs(limit: int = 200) -> list[dict]:
    out = run_gh(
        "search",
        "prs",
        "--author",
        "@me",
        "--merged",
        "--limit",
        str(limit),
        "--json",
        "number,title,url,repository,closedAt",
    )
    return json.loads(out)
