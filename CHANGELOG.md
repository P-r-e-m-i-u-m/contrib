# Changelog

Notable changes are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/).

## [Unreleased]

Nothing yet.

## [0.1.7] - 2026-12-21

### Fixed

- `current_user` falls back to `GITHUB_ACTOR` when the token cannot call
  `/user` (GitHub Actions installation tokens).
- Repo metadata falls back to REST when the token may not use GraphQL, and
  the PR/CI part of the query degrades when scopes are missing.
- `autofix` skips with a clear message when no model key is configured
  instead of failing the workflow. Model HTTP errors now show status + body.

### Changed

- Autofix takes any OpenAI-compatible endpoint through `CONTRIB_MODEL_TOKEN`
  (GitHub Models was retired on 2026-07-30).

## [0.1.6] - 2026-12-20

### Added

- `contrib autofix` - a bounded coding agent that attempts one issue, runs the
  tests and opens a draft PR (`agent.py`, `autofix.py`).
- `.github/workflows/autofix.yml` - daily attempt on today's top pick, using
  GitHub Models inside Actions.

## [0.1.5] - 2026-12-20

### Added

- `contrib daily` - picks today's two issues (claim-checked), lists the PRs
  that are ready to merge, and keeps one rolling GitHub issue updated.
- `.github/workflows/daily.yml` - runs it every morning at 05:00 UTC.

## [0.1.4] - 2026-12-09

### Added

- `contrib nudge <pr>` drafts a polite follow-up for a PR that has gone
  quiet - it never posts it.
- `contrib track` shows PR age and flags PRs older than 30 days.

## [0.1.3] - 2026-12-09

### Fixed

- Demo image uses an absolute URL - PyPI drops relative image paths, so it
  never showed up there.

## [0.1.2] - 2026-12-09

Docs-only release so the PyPI page matches reality.

### Changed

- Install is `pip install contrib-cli`, at the top of the README.
- "Six signals" became eight everywhere - the table already had eight.
- FAQ version updated.

### Added

- Terminal demo image (PNG, since PyPI does not render SVG).

## [0.1.1] - 2026-12-09

Community feedback on the scoring signals (thanks to the Reddit thread).

### Changed

- Scoring now includes `pr_merge_rate` (merged vs closed PRs on the repo) and
  `ci_health` (default branch check status); weights rebalanced.
- `claim` now prints repo rules it finds in `CONTRIBUTING.md` or the PR
  template: issue-first policy, CLA, DCO/sign-off, tests required.

### Added

- Batched GraphQL metadata now also carries default-branch CI state and the
  recent PR merge ratio (same single call).
- `repo_meta` schema migrates itself for older databases.

## [0.1.0] - 2026-12-08

First public release.

### Added

- `contrib scan` - open, unassigned issues ranked by merge likelihood with
  six explainable signals
- `contrib claim <url>` - checks assignees, linked pull requests and claim
  comments before you start
- `contrib track` - open PRs across repos with CI and review state
- `contrib portfolio` - markdown or HTML page from your merged PRs
- `contrib watch [list|check|remove]` - saved issues, re-checkable for new claims
- Batched GraphQL repo metadata (one call per 20 repos, cached 24h)
- SQLite state in `~/.contrib/contrib.db`

[Unreleased]: https://github.com/P-r-e-m-i-u-m/contrib/compare/v0.1.7...HEAD
[0.1.7]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.7
[0.1.6]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.6
[0.1.5]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.5
[0.1.4]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.4
[0.1.3]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.3
[0.1.2]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.2
[0.1.1]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.1
[0.1.0]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.0
