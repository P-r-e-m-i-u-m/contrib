# contrib

**Your next PR should be one that merges.**

![contrib scan and claim in the terminal](https://raw.githubusercontent.com/P-r-e-m-i-u-m/contrib/main/docs/demo.png)

contrib finds open-source issues worth your evening, checks that nobody
claimed them first, keeps your PR queue on one screen, and turns what you
merged into a portfolio page.

```bash
pip install contrib-cli
```

It talks to GitHub through the `gh` CLI you are already logged into. No
tokens, no config, no telemetry.

[![CI](https://github.com/P-r-e-m-i-u-m/contrib/actions/workflows/ci.yml/badge.svg)](https://github.com/P-r-e-m-i-u-m/contrib/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/P-r-e-m-i-u-m/contrib)](https://github.com/P-r-e-m-i-u-m/contrib/releases)
[![License: MIT](https://img.shields.io/github/license/P-r-e-m-i-u-m/contrib)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org)

[Website](https://p-r-e-m-i-u-m.github.io/contrib/) · [Install](#install) · [Commands](#commands) · [MIT](LICENSE)

---

## Why this exists

Picking an issue is mostly luck. You find one that looks fun, spend an evening
on a patch, and only then notice the maintainer has not merged anything since
2024, or that three people called dibs in the comments.

contrib does the boring filtering:

- **scan** ranks open, unassigned issues by how likely they are to merge
- **claim** checks an issue for assignees, linked PRs and claim comments before you start
- **track** lists your open PRs with CI and review state
- **portfolio** builds a page from your merged PRs
- **watch** keeps the issues you care about in a local list

No model picks your issue. Eight boring signals and a weighted sum do, and
every result prints its reasons.

## Install

Python 3.10+ and a logged-in `gh`:

```bash
pip install contrib-cli
```

Or straight from the repo:

```bash
pip install git+https://github.com/P-r-e-m-i-u-m/contrib
```

From a clone:

```bash
pip install -e .
python -m contrib --help
```

## Commands

| Command | What it does |
| --- | --- |
| `contrib scan` | Open, unassigned issues ranked by merge likelihood |
| `contrib claim <url>` | Is it already taken? |
| `contrib track` | Your open PRs, CI and review state |
| `contrib nudge <pr>` | Drafts a follow-up comment for a PR that went quiet |
| `contrib daily` | Picks today's two issues and posts them as one rolling issue |
| `contrib autofix` | An agent attempts a fix and opens a draft PR |
| `contrib portfolio` | Markdown or HTML from your merged PRs |
| `contrib watch` | The issues you follow, in local SQLite |
| `contrib watch check` | Re-check saved issues and update their status |

## A normal evening

```console
$ contrib scan --language rust --min-stars 100
label:"good first issue" | open, unassigned

 1. score  83  permitzip/mutinybim #548
    A simple outline is reported as crossing itself when two nearly
    collinear edges end a hair apart
    pushed this week · no comments yet · active right now
    https://github.com/permitzip/mutinybim/issues/548

$ contrib claim https://github.com/permitzip/mutinybim/issues/548
permitzip/mutinybim#548 - A simple outline is reported as crossing itself...
RISKY: Someone may already be on it. Read the comments before you invest.
  - linked PR #522 (closed)

$ contrib track
#24090 paperclipai/paperclip  ci:fail  review:pending
#58592 stablyai/orca          ci:pass  review:pending

$ contrib portfolio --html --out portfolio.html
wrote portfolio.html
```

## The score

Eight signals, weighted, and every result prints its top three:

| Signal | Weight | Reads |
| --- | --- | --- |
| `maintainer_activity` | 25% | last push to the repo |
| `pr_merge_rate` | 15% | merged vs closed PRs, last 30 |
| `ci_health` | 10% | default branch check status |
| `competition` | 20% | comment count, assignees |
| `repo_traction` | 10% | stars, log scale |
| `issue_freshness` | 5% | last update on the issue |
| `bounty` | 10% | labels like `bounty`, `reward`, `$` |
| `unassigned` | 5% | nobody claimed it yet |

## claim

Four verdicts: `safe`, `risky`, `taken`, `closed`. Comments older than 45
days are ignored - people abandon claims all the time. The exit code is `0`
when safe and `2` when not, so it works in scripts too.

## autofix - the agent, and its leash

`contrib autofix --pick` hands one issue to a small coding agent. It can only:

- read and write files **inside** the cloned repo
- run allowlisted test commands (`pytest`, `npm test`, `cargo test`, `go test`, ...)
- stop

It opens a **draft PR** and never merges. Tests run as a gate: no green tests,
no PR. It needs one model key - any OpenAI-compatible endpoint works: set
`CONTRIB_MODEL_TOKEN`, plus `CONTRIB_MODEL_URL` / `CONTRIB_MODEL` if you are not
using the default. In Actions, add it as the `MODELS_TOKEN` secret. Pushing to
other people's repos needs `CONTRIB_TOKEN` (a PAT), because the default Actions
token can't fork. Without either secret the workflow skips instead of failing.

## How it talks to GitHub

- Zero Python dependencies. Everything goes through `gh api`.
- Repo metadata is cached for 24h in `~/.contrib/contrib.db` (`CONTRIB_HOME` overrides it).
- Issue search uses the REST API directly. `gh search issues` mangles some
  queries - a plain `label:"good first issue" no:assignee` came back with one
  result while the API counted 365k.

## Develop

```bash
python -m pytest
```

CI runs on Windows and Linux, Python 3.10 and 3.13.

## FAQ

**Is this an AI tool?**
No. There is no model in the loop. Arithmetic, the GitHub API, and your `gh` login.

**Why not just use GitHub search?**
You can - then you get to check every issue for assignees, linked PRs and stale claims yourself. That is the part contrib does.

**Does it work with GitLab?**
No. It talks to GitHub through `gh`. A GitLab port needs its own auth story.

**Is it stable?**
v0.1.7, early. The commands work, the interfaces will move.

## Roadmap

- [x] `watch check`: re-check saved issues and update their status
- [x] repo rules check in `claim` (issue-first, CLA, DCO, tests required)
- [ ] median time-to-first-maintainer-comment as a signal
- [ ] watch-list notifications: ping me when someone claims an issue after I saved it
- [ ] web dashboard over your PR history
- [ ] portfolio themes
- [ ] team tier: post issues where contributors already look

## License

MIT
