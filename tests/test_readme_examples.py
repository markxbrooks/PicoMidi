"""
The README's examples, as assertions.

Every claim the README makes about a return value is checked here. Three of
them were wrong before this file existed:

- ``combine_7bit_msb_lsb(0x40, 0x20)`` was documented as 8256; it is 8224.
- ``ticks_to_milliseconds(480, 480, 120)`` was documented as 1000.0 "(1 second)";
  it is 500.0, because one beat at 120 BPM is half a second.
- ``from picomidi.parser import Parser`` raised ``ImportError``, because
  ``parser/__init__.py`` exported nothing.

Documentation drift is now a test failure rather than something a reader finds.
Nothing here may import an optional extra: the README's quick start must work
on a bare ``pip install picomidi``.
"""

from picomidi import NoteOn
from picomidi.core import Channel, Note, Velocity
from picomidi.parser import Parser
from picomidi.utils.conversion import clamp_midi_value, combine_7bit_msb_lsb, split_14bit_to_7bit
from picomidi.utils.timing import bpm_to_microseconds_per_quarter, ticks_to_milliseconds


def test_creating_messages() -> None:
    """README: Quick Start > Creating Messages."""
    note_on = NoteOn(channel=Channel.CH1, note=Note(60), velocity=Velocity(127))
    assert note_on.to_bytes() == b"\x90<\x7f"
    assert note_on.to_hex_string() == "90 3C 7F"


def test_using_note_names() -> None:
    """README: Quick Start > Using Note Names."""
    assert Note.from_name("C4") == Note(60)
    assert Note.from_name("A#3") == Note(58)
    assert Note.from_name("Bb5") == Note(82)
    assert Note(60).to_name() == "C4"
    assert Note(61).to_name() == "C#4"
    assert Note(61).to_name(use_sharps=False) == "Db4"


def test_parsing_messages() -> None:
    """README: Quick Start > Parsing Messages."""
    parser = Parser()
    messages = list(parser.feed(b"\x90<\x7f"))
    assert len(messages) == 1
    message = messages[0]
    assert isinstance(message, NoteOn)
    assert message.to_hex_string() == "90 3C 7F"
    # The README prints the message, so repr must not raise.
    assert repr(message) == "NoteOn(channel=1, note=C4, velocity=127)"


def test_value_conversions() -> None:
    """README: Quick Start > Value Conversions."""
    value_14bit = combine_7bit_msb_lsb(0x40, 0x20)
    assert value_14bit == 8224
    assert value_14bit == (0x40 << 7) | 0x20
    assert split_14bit_to_7bit(value_14bit) == (64, 32)
    assert clamp_midi_value(200) == 127


def test_timing_calculations() -> None:
    """README: Quick Start > Timing Calculations."""
    assert bpm_to_microseconds_per_quarter(120) == 500000
    assert ticks_to_milliseconds(ticks=480, ticks_per_beat=480, bpm=120) == 500.0


def test_repr_of_every_channel_voice_message() -> None:
    """
    The README prints parsed messages, so no ``__repr__`` may raise.

    ``ControlChange.__repr__`` read ``self.value`` while ``__init__`` sets
    ``self.control_value``, so printing any parsed CC raised ``AttributeError``.
    """
    from picomidi import ControlChange, PitchBend, ProgramChange
    from picomidi.core import ControlValue, PitchBendValue, ProgramNumber
    from picomidi.message.channel_voice.note_off import NoteOff

    messages = [
        NoteOn(Channel.CH1, Note(60), Velocity(127)),
        NoteOff(Channel.CH1, Note(60), Velocity(0)),
        ControlChange(Channel.CH1, 7, ControlValue(100)),
        ProgramChange(Channel.CH1, ProgramNumber(5)),
        PitchBend(Channel.CH1, PitchBendValue(0)),
    ]
    for message in messages:
        assert repr(message), message.__class__.__name__
        assert message.to_bytes()
