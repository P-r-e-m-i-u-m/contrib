# contrib

Open-source work finder and tracker for people who contribute to get somewhere:
a job, an internship, a bounty, or just a GitHub profile that proves something.

## Why

Choosing an issue is mostly luck. You find one that looks interesting, spend an
evening on a patch, then learn the maintainer has been absent for a year or that
three people already said "I'll take this" in the comments.

`contrib` makes the boring part cheap:

- **scan** ranks issues by how likely they are to actually land, using signals
  you can read: maintainer activity, competition, repo traction, bounty labels
- **claim** checks an issue for assignees, linked pull requests and claim
  comments before you invest time
- **track** puts your open PRs, CI results and review state in one list
- **portfolio** renders your merged PRs as a markdown or HTML page you can send
  with a job or grant application

It goes through the GitHub CLI you already have. No tokens pasted into config
files, no OAuth dance, works with your existing `gh` login.

## Install

Python 3.10+ and `gh` (logged in) are required.

```
pip install -e .
```

Or run it from the repo without installing:

```
python -m contrib --help
```

## Use it

```bash
# what should I work on tonight?
contrib scan --language rust --min-stars 100

# paid ones
contrib scan --bounty --limit 50

# before you start
contrib claim https://github.com/owner/repo/issues/123

# what's waiting on me
contrib track

# build the portfolio page
contrib portfolio --html --out portfolio.html
```

### Example output

```
$ contrib scan --language python --min-stars 500
label:"good first issue" | open, unassigned

 1. score  87  pydantic/pydantic #4812
    Drop Python 3.9 from CI
    pushed this week · no comments yet · 21000 stars
    https://github.com/pydantic/pydantic/issues/4812
 2. score  81  click/click #910
    Add --json flag to export
    pushed this month · 2 comments · 15000 stars
    https://github.com/click/click/issues/910
```

## How the score works

| Signal | Weight | Reads |
|---|---|---|
| maintainer activity | 30% | last push to the repo |
| competition | 25% | comment count, assignees |
| repo traction | 15% | stars, log scale |
| issue freshness | 10% | last update on the issue |
| bounty | 10% | labels like `bounty`, `reward`, `$` |
| unassigned | 10% | nobody claimed it yet |

Weighted sum, 0-100. Every result prints its top signals, so you can ignore the
number and trust the reasons instead.

## Roadmap

- [ ] web dashboard over your PR history
- [ ] watch list diffs: tell me when someone claims an issue after I saved it
- [ ] portfolio themes
- [ ] company tier: post issues where contributors already look

## Contributing

Issues and PRs are welcome. Run the tests with `python -m pytest`.

## License

MIT
