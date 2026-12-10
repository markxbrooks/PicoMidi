"""
Public API contract tests.

These pin the surface that JDXi-Editor imports. The coupling is otherwise
invisible: PicoMidi has no reference to its consumer, so a rename or a moved
module here shows up only when the editor's main window fails to import.

The lists below were produced by extracting every ``import picomidi`` line from
the JDXi-Editor tree and expanding the parenthesised ones. Keep them in step
with that repo; removing an entry is an intentional, breaking API change and
belongs in CHANGELOG.md.

Nothing here needs the optional extras except the two cases marked below, which
are skipped when ``mido`` / ``PySide6`` / ``picoui`` are absent.
"""

import importlib

import pytest

# (module, name) pairs reachable with no extras installed: the pure-stdlib core.
CORE_API: list[tuple[str, str]] = [
    ("picomidi", "BitMask"),
    ("picomidi", "Channel"),
    ("picomidi", "Midi"),
    ("picomidi", "MidiNote"),
    ("picomidi", "MidiStatus"),
    ("picomidi", "MidiSysExByte"),
    ("picomidi", "MidiTempo"),
    ("picomidi", "RolandSysExMessage"),
    ("picomidi.constant", "Midi"),
    ("picomidi.core.bitmask", "BitMask"),
    ("picomidi.core.channel", "Channel"),
    ("picomidi.core.parameter.address", "ParameterAddress"),
    ("picomidi.core.parameter.factory", "AddressFactory"),
    ("picomidi.core.parameter.kind", "ByteGroupKind"),
    ("picomidi.core.tempo", "MeasureBeats"),
    ("picomidi.core.tempo", "convert_absolute_time_to_delta_time"),
    ("picomidi.core.tempo", "milliseconds_per_note"),
    ("picomidi.core.tempo", "ms_to_ticks"),
    ("picomidi.message.sysex.roland", "RolandSysExMessage"),
    ("picomidi.message.type", "MidoMessageType"),
    ("picomidi.message.type", "MidoMetaMessageType"),
    ("picomidi.messages.note", "MidiNote"),
    ("picomidi.pattern.measure", "PatternMeasure"),
    ("picomidi.rpn", "NRPNMap"),
    ("picomidi.rpn", "ParameterMap"),
    ("picomidi.rpn", "RPNMap"),
    ("picomidi.sysex.conversion", "bytes_to_hex"),
    ("picomidi.sysex.parameter.address", "AddressParameter"),
    ("picomidi.sysex.parameter.map", "map_range"),
    ("picomidi.utils.conversion", "fraction_to_midi_value"),
    ("picomidi.utils.conversion", "midi_value_to_fraction"),
    ("picomidi.utils.conversion", "midi_value_to_ms"),
    ("picomidi.utils.conversion", "ms_to_midi_value"),
    ("picomidi.utils.conversion", "split_16bit_value_to_nibbles"),
    ("picomidi.utils.formatting", "format_message_to_hex_string"),
]

# Needs the [playback] extra: mido and decologr.
PLAYBACK_API: list[tuple[str, str]] = [
    ("picomidi.playback.engine", "PlaybackEngine"),
    ("picomidi.playback.engine", "TransportState"),
    ("picomidi.playback.scheduler", "PlaybackScheduler"),
]

# Needs the [qt] extra: PySide6 and picoui.
QT_API: list[tuple[str, str]] = [
    ("picomidi.playback.worker", "MidiPlaybackWorker"),
    ("picomidi.ui.widget.button.note", "NoteButtonEvent"),
    ("picomidi.ui.widget.transport.spec", "TransportSpec"),
]


def _assert_exports(module_name: str, attr: str) -> None:
    module = importlib.import_module(module_name)
    assert hasattr(module, attr), f"{module_name} no longer exports {attr!r}"


@pytest.mark.parametrize(("module_name", "attr"), CORE_API, ids=lambda v: str(v))
def test_core_api_is_importable_without_extras(module_name: str, attr: str) -> None:
    """The core contract must hold with no third-party package installed."""
    _assert_exports(module_name, attr)


@pytest.mark.parametrize(("module_name", "attr"), PLAYBACK_API, ids=lambda v: str(v))
def test_playback_api(module_name: str, attr: str) -> None:
    pytest.importorskip("mido", reason="needs the [playback] extra")
    pytest.importorskip("decologr", reason="needs the [playback] extra")
    _assert_exports(module_name, attr)


@pytest.mark.parametrize(("module_name", "attr"), QT_API, ids=lambda v: str(v))
def test_qt_api(module_name: str, attr: str) -> None:
    pytest.importorskip("PySide6", reason="needs the [qt] extra")
    pytest.importorskip("picoui", reason="needs the [qt] extra")
    _assert_exports(module_name, attr)


def test_top_level_all_is_consistent() -> None:
    """Every name in ``__all__`` must actually be bound on the package."""
    import picomidi

    missing = [name for name in picomidi.__all__ if not hasattr(picomidi, name)]
    assert not missing, f"__all__ lists names that do not exist: {missing}"


def test_version_is_exposed() -> None:
    """pyproject reads the version from here, so it must stay a plain literal."""
    import picomidi

    assert isinstance(picomidi.__version__, str)
    assert picomidi.__version__.count(".") >= 2, picomidi.__version__
