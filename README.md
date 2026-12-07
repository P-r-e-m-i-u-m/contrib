# contrib

**Your next PR should be one that merges.**

Picking an issue is mostly luck: you find something that looks fun, spend an
evening on it, and only then notice the maintainer has not merged anything
since 2024, or that three people called dibs in the comments.

contrib does the boring filtering. It talks to GitHub through the `gh` CLI you
are already logged into - no tokens to paste, no OAuth app to register.

![contrib landing page](docs/preview.jpeg)

The landing page lives in `docs/` - open `docs/index.html` directly, or run
`python -m http.server` and visit `/docs/`.

## Commands

| Command | What it does |
| --- | --- |
| `contrib scan` | Open, unassigned issues ranked by how likely they are to merge |
| `contrib claim <url>` | Checks assignees, linked PRs and claim comments before you start |
| `contrib track` | Your open PRs with CI and review state, one list |
| `contrib portfolio` | Markdown or HTML page built from your merged PRs |
| `contrib watch` | The issues you follow, stored locally in SQLite |

## Install

Needs Python 3.10+ and a logged-in `gh`.

```
pip install git+https://github.com/P-r-e-m-i-u-m/contrib
```

From a clone:

```
pip install -e .
python -m contrib --help
```

## A normal evening with it

```bash
# find something worth doing
contrib scan --language rust --min-stars 100

# make sure nobody is on it yet
contrib claim https://github.com/owner/repo/issues/123

# ... you write the patch and open the PR ...

# see what is waiting on you
contrib track

# when the list gets long, show it off
contrib portfolio --html --out portfolio.html
```

`scan` output looks like this:

```
label:"good first issue" | open, unassigned

 1. score  83  permitzip/mutinybim #548
    A simple outline is reported as crossing itself when two nearly
    collinear edges end a hair apart
    pushed this week · no comments yet · active right now
    https://github.com/permitzip/mutinybim/issues/548
```

## The score

Six signals, weighted, and every result prints its top three. No embeddings,
no LLM, no "AI score" - arithmetic you can argue with.

| Signal | Weight | Reads |
| --- | --- | --- |
| `maintainer_activity` | 30% | last push to the repo |
| `competition` | 25% | comment count, assignees |
| `repo_traction` | 15% | stars, log scale |
| `issue_freshness` | 10% | last update on the issue |
| `bounty` | 10% | labels like `bounty`, `reward`, `$` |
| `unassigned` | 10% | nobody claimed it yet |

## claim

Four verdicts: `safe`, `risky`, `taken`, `closed`. Comments older than 45 days
are ignored, because people abandon claims all the time. Exit code is 0 when
safe and 2 when not, so it works in scripts too.

## Notes on the internals

- Zero Python dependencies. GitHub access is `gh api` under the hood.
- Repo metadata is cached for 24h in `~/.contrib/contrib.db` (override with
  `CONTRIB_HOME`).
- Search goes through the REST API rather than `gh search issues`, which
  mangles some queries (a plain `label:"good first issue" no:assignee` came
  back with one result while the API counted 365k).

## Develop

```
python -m pytest
```

CI runs the suite on Windows and Linux, Python 3.10 and 3.13.

## Roadmap

- [ ] watch-list diffs: tell me when someone claims an issue after I saved it
- [ ] web dashboard over your PR history
- [ ] portfolio themes
- [ ] team tier: post issues where contributors already look

## License

MIT
