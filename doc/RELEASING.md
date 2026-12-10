# Releasing picomidi

The version lives in exactly one place: `__version__` in
[`picomidi/__init__.py`](../picomidi/__init__.py). `pyproject.toml` reads it from
there via `[tool.setuptools.dynamic]`, so there is nothing else to bump.

Publishing happens in CI through PyPI trusted publishing (OIDC), gated on the
test suite. Do not upload by hand: the previous process was a local
`uv build` + `twine upload` recorded in `pypi.md`, which bypassed CI entirely.
That is how `[release] v1.0.2` was committed with no version bump, no changelog
entry and no tag.

## Steps

1. **Land the work.** `main` must be green: the `tests`, `lint` and
   `wheel` jobs of [`tests.yml`](../.github/workflows/tests.yml) all pass.

2. **Write the changelog entry.** Add a `# [X.Y.Z] — YYYY-MM-DD` section to
   [`CHANGELOG.md`](../CHANGELOG.md) above the previous one, moving anything
   from `# [Unreleased]` into it. Say what changed for a *consumer*: what
   breaks, what is fixed, what is new.

3. **Bump the version.**

   ```bash
   # edit __version__ in picomidi/__init__.py, then confirm:
   python -c "import picomidi; print(picomidi.__version__)"
   ```

4. **Commit with a real release subject**, not `[docs] updating CHANGELOG.md`:

   ```bash
   git commit -am "[release] vX.Y.Z"
   git push
   ```

5. **Check the build locally** (optional; CI repeats it):

   ```bash
   rm -rf dist build *.egg-info
   python -m build
   python -m twine check --strict dist/*
   ```

6. **Tag and publish.** Create a GitHub release whose tag is `vX.Y.Z`. The
   publish workflow runs the full test suite first, verifies that the tag
   matches `picomidi.__version__`, and only then uploads to PyPI.

   ```bash
   git tag -a vX.Y.Z -m "picomidi X.Y.Z"
   git push origin vX.Y.Z
   gh release create vX.Y.Z --title "picomidi X.Y.Z" --notes-file <(...)
   ```

7. **Verify what landed.**

   ```bash
   python -m venv /tmp/check && /tmp/check/bin/pip install picomidi==X.Y.Z
   /tmp/check/bin/python -c "import picomidi; print(picomidi.__version__)"
   ```

   This must work with no other package installed: the core is pure standard
   library. 0.3.0 shipped a wheel that was installable but not importable,
   because `mido` was an undeclared import on the `import picomidi` path.

## Versioning

Semantic versioning, with the public API being everything in
`picomidi.__all__` plus the documented submodule paths that
[`tests/test_public_api.py`](../tests/test_public_api.py) pins.

- **Patch** — fixes that change no signature.
- **Minor** — new capability; existing code keeps working. Deprecations land
  here, as a `DeprecationWarning` raised lazily, never at package import.
- **Major** — a removal or a changed signature. A deprecation shim stays for at
  least one minor release first.

JD-Xi Editor is the main consumer and pins a floor (`picomidi>=X.Y.Z`). Its
imports are pinned by `tests/test_public_api.py`; if you change that file, the
editor needs a coordinated change.
