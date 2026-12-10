# Contributing to picomidi

## Setup

```bash
git clone https://github.com/markxbrooks/PicoMidi.git
cd PicoMidi
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,playback]"
```

Python 3.10 or newer. The `playback` extra is worth installing even if you are
not touching playback, so the optional-extra tests run instead of skipping.

## Before you push

```bash
python -m pytest                 # must pass
python -m black . && python -m isort .
python -m flake8 picomidi tests  # must be clean
python -m mypy picomidi          # advisory; not yet clean
```

CI runs all of these on 3.10/3.11/3.12 across Linux, macOS and Windows, plus a
wheel-install smoke test. See [`.github/workflows/tests.yml`](.github/workflows/tests.yml).

## The one rule that is easy to break

**The core must import with no third-party package installed.** `import
picomidi` has to work on a bare `pip install picomidi`. If you need `mido`,
`decologr`, `PySide6` or `picoui`:

- in `picomidi.playback` or `picomidi.ui`, import it normally -- those
  subpackages are gated behind the `playback` and `qt` extras;
- anywhere else, import it inside the function that uses it, or under
  `if TYPE_CHECKING:` when it is only an annotation.

0.3.0 shipped a wheel that installed and then raised `ModuleNotFoundError` on
`import picomidi`, because three modules on the import path imported `mido`
while `pyproject.toml` declared `dependencies = []`. The `wheel` CI job exists
to catch exactly this, and it will fail your pull request.

To check locally:

```bash
python -m build
python -m venv /tmp/clean && /tmp/clean/bin/pip install dist/*.whl
/tmp/clean/bin/python -c "import picomidi; print(picomidi.__version__)"
```

## Tests

`tests/` is at the top level, not inside the package, so the suite can run
against an installed wheel.

This is a protocol library, so prefer tests written as **known byte sequences**
over tests that only construct objects. For parser work, cover: running status,
input split across arbitrary chunks, real-time bytes interleaved mid-message,
each system-common message, malformed and truncated input, and
message -> bytes -> parse round trips.

Two test files have a special role:

- [`tests/test_public_api.py`](tests/test_public_api.py) pins the names JD-Xi
  Editor imports. A failure there is a breaking change for the editor, not a
  broken test.
- [`tests/test_readme_examples.py`](tests/test_readme_examples.py) asserts every
  value the README claims. If you change an example, change it in both places.

## Code style

- black and isort, line length 100.
- Sphinx-style docstrings (`:param x:`, `:return:`).
- Type hints throughout. `py.typed` is shipped, so consumers see these types.
- New deprecations: raise `DeprecationWarning` lazily from a module-level
  `__getattr__`, as [`picomidi/sysex/__init__.py`](picomidi/sysex/__init__.py)
  does. Raised at import time it fires for everyone who imports a live
  submodule of the same package, pointing them somewhere irrelevant.

## Commits

Use a bracketed tag: `[fix]`, `[feat]`, `[docs]`, `[test]`, `[release]`. Say
what changed -- the history has eleven consecutive commits titled
`[docs] updating CHANGELOG.md`, and both release tags point at one of them.

## Releasing

See [`doc/RELEASING.md`](doc/RELEASING.md). Never `twine upload` by hand.
