# Contributing

Small repo, small rules.

1. Open an issue for anything bigger than a typo.
2. `python -m pytest` must pass.
3. Keep the diff focused. One fix, one PR.
4. If you touch scoring, add or update a test in `tests/test_scoring.py` and
   explain why the weight or signal changed in the PR body.

The GitHub calls go through the `gh` CLI, so you don't need a token to develop.
Mock at the module boundary (`contrib.gh.run_gh`) when you need to.
