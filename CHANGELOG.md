# Changelog

Notable changes are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[SemVer](https://semver.org/).

## [Unreleased]

Nothing yet.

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

[Unreleased]: https://github.com/P-r-e-m-i-u-m/contrib/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/P-r-e-m-i-u-m/contrib/releases/tag/v0.1.0
