# Changelog

All notable changes to picomidi are documented in this file.

# [Unreleased]

# [0.4.0] — 2026-12-10

Correctness and packaging release. The advertised surface of 0.3.0 was not
true in two ways that broke a clean install, and both are fixed here.

### Fixed

- **`import picomidi` now works on a clean install.** 0.3.0 declared
  `dependencies = []` and described itself as having no runtime dependencies,
  but `mido` was imported unguarded in three modules on the `import picomidi`
  path, so the published wheel was installable and then raised
  `ModuleNotFoundError`. `parser.parser` now uses the library's own
  `MidiSysExByte.END` instead of `mido.messages.specs.SYSEX_END`,
  `core.tempo` imports `MidiTrack` only under `TYPE_CHECKING` (it is an
  annotation), and `messages.note` imports `mido.Message` at call time. The
  core is now pure standard library, and CI proves it by installing the wheel
  into an empty virtual environment.
- **`requires-python` is now `>=3.10`, which is achievable.** 0.3.0 advertised
  `>=3.8`, but PEP 585/604 annotations are evaluated at definition time in
  modules on the import path (`core/channel.py`, `core/tempo.py`,
  `utils/conversion.py`), so the package could not be imported on 3.8 or 3.9
  at all and the test suite collected nothing there.
- **`Channel.all()` returned 17 channels**, the last being the illegal channel
  value 16, because the deprecated `TOTAL_CHANNELS` count is an `IntEnum`
  member and `all()` was `list(cls)`. It now returns exactly `CH1`–`CH16`, as
  does `all_channels()`.
- **`repr()` of any `ControlChange` raised `AttributeError`** — `__repr__` read
  `self.value` while `__init__` sets `self.control_value`. Since the parser
  returns `ControlChange` for every CC, printing a parsed CC crashed.
- **`picomidi.sysex` no longer warns on package import.** The
  `DeprecationWarning` fired for consumers of the live submodules
  (`sysex.conversion`, `sysex.roland`, `sysex.parameter.*`) and pointed them at
  an unrelated module. It is now raised lazily, only on access to the one
  deprecated re-export, `picomidi.sysex.MidiSysExByte`.
- **`from picomidi.parser import Parser`** — the form the README documents —
  works; `parser/__init__.py` exported nothing and raised `ImportError`.
- `py.typed` is now actually shipped. It was declared in `package-data` but the
  file did not exist, so PEP 561 consumers got no types despite the claim.

### Fixed -- the parser

`picomidi.parser.Parser` is rewritten as a byte-oriented state machine. It had
seven defects, all now covered by byte-level test vectors in
`tests/test_parser_protocol.py`:

- **Running status silently discarded data.** `self.running_status` was
  assigned at five places and never read, so a data byte with no preceding
  status fell through to a branch that dropped one byte without error. Feeding
  `90 3C 40 3E 40` produced one note and lost the second. This was the worst of
  the defects: data loss with no signal.
- **Any system real-time byte raised `NotImplementedError`.** A stream carrying
  MIDI clock -- 24 bytes per quarter note -- died on the first one.
- **Real-time bytes interleaved mid-message corrupted it.** `90 3C F8 40` raised
  `ValueError: Velocity must be 0-127, got 248`, having consumed the clock byte
  as the velocity, then dropped three more bytes. Real-time bytes are now
  extracted transparently from any position, including inside a SysEx dump.
- **Poly Aftertouch (`0xA0`) decoded as Note Off**, the wrong message type, with
  no error.
- **Channel Aftertouch (`0xD0`) raised `NotImplementedError`.**
- **SysEx was framed and then thrown away.** It is now returned as a message:
  `RolandSysExMessage` for a Roland payload, otherwise `SystemExclusive`. A
  Roland frame that fails its checksum falls back to `SystemExclusive` rather
  than losing the bytes. The terminator is also searched from the start of the
  dump rather than from buffer position 0, so an earlier stray `0xF7` can no
  longer end it in the wrong place, and an unterminated dump is capped instead
  of growing without bound.
- **System common messages (`0xF1`-`0xF6`) were dropped one byte at a time.**
  They are now decoded, and they clear running status as the specification
  requires -- while real-time messages correctly do not.
- **`feed()` was a generator**, so `buffer.extend(data)` did not run until the
  caller iterated; two un-iterated calls applied in consumption order rather
  than call order. It now consumes its input before returning.

Bytes that genuinely cannot be parsed are counted in the new
`Parser.dropped_bytes` rather than vanishing. A well-formed stream leaves it at
zero.

### Added

- `PolyAftertouch` and `ChannelAftertouch` message classes; neither existed.
- `picomidi.message.system`, holding the system message families: `TimingClock`,
  `Start`, `Continue`, `Stop`, `ActiveSensing`, `SystemReset`,
  `MidiTimeCodeQuarterFrame`, `SongPosition`, `SongSelect`, `TuneRequest` and a
  generic `SystemExclusive`. All are exported at the top level.
- `Pressure` value type for aftertouch, validating its range and rejecting
  non-integers. Distinct from `Velocity`, which aftertouch is not.
- `Parser.pending`, `Parser.running_status` and `Parser.dropped_bytes` for
  inspecting parser state.
- `Parser(max_sysex_length=...)` to bound an unterminated SysEx dump.
- `tests/test_parser_protocol.py`: protocol tests written as known wire byte
  sequences -- running status, chunk-split streams, interleaved real-time, every
  system common message, malformed and truncated input, and
  bytes -> message -> bytes round trips. Includes a test that splits one stream
  at every byte position and requires identical output.
- `tests/test_readme_examples.py`, asserting every value the README claims.
- `CONTRIBUTING.md` and `doc/RELEASING.md`.

- `playback` and `qt` extras. `picomidi[playback]` pulls `mido` and `decologr`
  for `picomidi.playback`; `picomidi[qt]` pulls `PySide6` and `picoui` for
  `picomidi.ui` and `picomidi.playback.worker`. These were previously
  undeclared imports.
- Module-level `TOTAL_CHANNELS` and `TOTAL_JDXI_CHANNELS` in
  `picomidi.core.channel`, the preferred form of the deprecated enum members
  of the same name.
- A CI workflow that runs the test suite on 3.10/3.11/3.12 across Linux, macOS
  and Windows, lints, and installs the built wheel into a clean environment to
  check that the core imports with no extras. Nothing previously ran on push
  or pull request.
- `tests/test_public_api.py`, pinning the public names JD-Xi Editor imports.
  The coupling was otherwise invisible from this repository.

### Changed

- **`Parser.buffer` is gone.** It held unparsed input; the parser now consumes
  every byte as it arrives, so there is none. `Parser.pending` exposes the
  partially-assembled message instead. Nothing in JD-Xi Editor imports the
  parser, so this breaks no known consumer.
- Tests moved from `picomidi/tests/` to a top-level `tests/`, so the suite
  tests the installed package rather than the source tree.
- Coverage flags moved out of pytest's `addopts` into the CI command. Wired
  into `addopts` they made `pytest-cov` mandatory, so a plain
  `python -m pytest` failed wherever it was not installed.
- `setup.py` removed. Under PEP 621 `[project]` won anyway, and the duplicate
  metadata had already drifted from `pyproject.toml`.
- The version is declared once, in `picomidi/__init__.py`, and read from there
  by `pyproject.toml`. Releases now verify that the git tag matches it.

# [0.3.0] — 2026-11-19

Playback release. `PlaybackEngine` grows the per-track controls and the
deadline scheduler that JD-Xi Editor's MIDI player needs. Nothing public was
removed, so 0.2.0 code keeps working; the engine's playback tests live in the
JD-Xi Editor repository (`tests/test_playback_engine.py`,
`tests/test_playback_scheduler.py`) and gate this release.

### Added

- **`picomidi.playback.scheduler.PlaybackScheduler`**: Drives a
  `PlaybackEngine` from a background thread, waiting until the next event,
  clock pulse, or loop boundary is due instead of polling on a fixed interval.
  `wake()` interrupts the wait after a seek, pause, resume, or speed change.
  A single sleep is capped (`DEFAULT_MAX_SLEEP_S`) so a missed wake cannot
  stall playback. The engine itself stays deterministic and Qt-free.
- **Per-track playback controls on `PlaybackEngine`**: `set_track_volume`,
  `set_track_transpose`, and `set_track_channel_map`.
- **Engine state snapshots**: `copy`, `apply`, `freeze`, and `thaw`, plus the
  `ControllerSnapshot` and `ParamEntryState` types, so controller state can be
  captured and restored around a seek.
- **`wall_seconds_until_next_due`**: What the scheduler waits on — the wall
  time until the engine's next deadline, or `math.inf` when nothing is due.
- **RPN/NRPN chasing**: Controller chasing (CC, bank/program, pitch wheel)
  already reconstructed state before the seek target; it now also replays
  RPN/NRPN parameter-entry sequences, with the null-parameter terminator, so a
  seek into the middle of a file no longer leaves parameter entry half-set.
- **`picomidi.message.type.MidoMessageAttrs`**: The `channel` and `note`
  attribute names, for code that reads them off a mido message.

### Changed

- **`MidoMessageType` and `MidoMetaMessageType` are now `str` enums**. Their
  members compare equal to mido's `msg.type` and can be passed straight to
  `mido.Message(...)`, which removes the `.value` dance at each call site.
  Existing comparisons against members are unaffected.
- **`testpaths`** points at `picomidi/tests`, where the tests actually live.
  It previously named a `tests/` directory that does not exist, so a strict
  `pytest` run collected nothing.

# [0.2.0] — 2026-11-06

First release that ships the subpackages (`core`, `playback`, `sysex`, ...);
0.1.2 contained the top-level package only.
