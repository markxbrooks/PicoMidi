"""
Channel Aftertouch Message

Reports a single pressure value for an entire channel. Two bytes, unlike
polyphonic aftertouch, which carries a note number as well.
"""

from typing import List

from picomidi.core.channel import Channel
from picomidi.core.midistatus import MidiStatus
from picomidi.core.types import Pressure
from picomidi.message.base import Message


class ChannelAftertouch(Message):
    """
    MIDI Channel Aftertouch (Channel Pressure) message, status ``0xD0``.

    The parser previously raised ``NotImplementedError`` for ``0xD0`` because
    this class did not exist.
    """

    def __init__(self, channel: Channel, pressure: Pressure):
        """
        Create a Channel Aftertouch message.

        :param channel: MIDI channel (0-15, use Channel enum)
        :param pressure: Pressure value (0-127, use Pressure class)
        """
        self.channel = channel
        self.pressure = pressure

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        status = MidiStatus.make_channel_voice(MidiStatus.CHANNEL_AFTERTOUCH, self.channel.value)
        return [status, self.pressure.value]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __repr__(self) -> str:
        return (
            f"ChannelAftertouch(channel={self.channel.to_display()}, "
            f"pressure={self.pressure.value})"
        )
