# Architecture

Small on purpose: one package, zero runtime dependencies, `gh` is the only
external requirement.

| Module | Job |
| --- | --- |
| `cli.py` | argparse wiring, output, exit codes |
| `gh.py` | subprocess wrapper around `gh`, retries rate limits |
| `scanner.py` | search query, batched GraphQL repo metadata, scoring input |
| `scoring.py` | six weighted signals -> 0-100 |
| `claim.py` | "is this issue taken?" from assignees, PRs and comments |
| `track.py` | your open PRs with CI summary, merged PRs for the portfolio |
| `portfolio.py` | markdown / HTML renderer |
| `state.py` | SQLite: repo cache and the watch list |

## Data flow

```
scan      gh search API -> normalize -> batch repo metadata (GraphQL, 24h cache) -> score -> sort
claim     issue + comments + timeline -> assess_claim -> safe | risky | taken | closed
track     gh pr list -> statusCheckRollup -> pass | pending | fail
portfolio gh search prs --merged -> group by repo -> markdown | html
watch     saved issue -> assess_claim -> status updated in SQLite
```

## Testing

Tests mock at the `gh` boundary (`contrib.gh.run_gh`,
`contrib.scanner.run_gh`), never at the HTTP level, so the parsing code is
always exercised. Scoring and claim assessment are pure functions and are
tested directly.
