## What this changes

## Why

## Checklist

- [ ] `python -m pytest` passes
- [ ] `python -m flake8 picomidi tests` is clean; `black` and `isort` have run
- [ ] `import picomidi` still works with no third-party package installed
      (the `wheel` CI job checks this)
- [ ] `CHANGELOG.md` updated under `# [Unreleased]` if this is user-visible
- [ ] `tests/test_public_api.py` still passes, or the break is intentional and
      noted in the changelog -- it pins what JD-Xi Editor imports
