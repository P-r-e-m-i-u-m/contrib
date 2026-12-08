# Releasing

The package is published to PyPI as **`contrib-cli`** (the name `contrib` was
taken by an unrelated project in 2019). The installed command is still
`contrib`.

Publishing uses PyPI **Trusted Publishing** - no API tokens live in this repo
or on anyone's laptop.

## One-time setup (PyPI account required)

1. Create the project on PyPI: <https://pypi.org/manage/account/publishing/>
   (or let the first publish create it).
2. Add a trusted publisher with exactly these values:
   - Owner: `P-r-e-m-i-u-m`
   - Repository: `contrib`
   - Workflow name: `publish.yml`
   - Environment: `pypi`
3. In the GitHub repo, make sure the `pypi` environment exists
   (Settings → Environments → new environment `pypi`).

## Every release

1. Bump `version` in `pyproject.toml` and add a `CHANGELOG.md` entry.
2. Commit and tag:

   ```bash
   git tag v0.1.1
   git push origin v0.1.1
   ```

3. Run the publish workflow from the Actions tab (or
   `gh workflow run publish.yml`). It builds the sdist and wheel and uploads
   them. The tag trigger is commented out in `publish.yml` until trusted
   publishing is set up - re-enable it after the first manual publish if you
   want tag pushes to publish automatically.

## Local dry run

```bash
python -m build
# inspect dist/, then install the wheel somewhere clean:
python -m venv .check && .check/bin/pip install dist/contrib_cli-*.whl
```

## Why Trusted Publishing

Short-lived OIDC credentials instead of a long-lived token. Nothing to leak,
nothing to rotate, and PyPI marks the release as coming from this exact
workflow.
