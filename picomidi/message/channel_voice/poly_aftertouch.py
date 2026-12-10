"""
Polyphonic Aftertouch Message

Reports pressure applied to one held key, so each note on a channel can carry
its own pressure. Compare ``ChannelAftertouch``, which carries a single
pressure for the whole channel.
"""

from typing import List

from picomidi.core.channel import Channel
from picomidi.core.midistatus import MidiStatus
from picomidi.core.types import Note, Pressure
from picomidi.message.base import Message


class PolyAftertouch(Message):
    """
    MIDI Polyphonic Aftertouch (Key Pressure) message, status ``0xA0``.

    Before this class existed the parser routed ``0xA0`` through the note
    handler, which returned a :class:`NoteOff` -- the wrong message type, with
    no error raised.
    """

    def __init__(self, channel: Channel, note: Note, pressure: Pressure):
        """
        Create a Polyphonic Aftertouch message.

        :param channel: MIDI channel (0-15, use Channel enum)
        :param note: Note the pressure applies to (0-127, use Note class)
        :param pressure: Pressure value (0-127, use Pressure class)
        """
        self.channel = channel
        self.note = note
        self.pressure = pressure

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        status = MidiStatus.make_channel_voice(MidiStatus.POLY_AFTERTOUCH, self.channel.value)
        return [status, self.note.value, self.pressure.value]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __repr__(self) -> str:
        return (
            f"PolyAftertouch(channel={self.channel.to_display()}, "
            f"note={self.note.to_name()}, pressure={self.pressure.value})"
        )
