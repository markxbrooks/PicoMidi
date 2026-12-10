"""
System Real-Time Messages (0xF8-0xFF)

Single-byte messages that carry no data and may appear **between any two bytes
of another message**, including inside a System Exclusive dump. A parser has to
extract them transparently without disturbing whatever message they interrupt.

These messages do not clear running status.
"""

from typing import Dict, List, Type

from picomidi.core.midistatus import MidiStatus
from picomidi.message.base import Message


class SystemRealtime(Message):
    """
    Base class for the single-byte system real-time messages.

    Subclasses set :attr:`STATUS`. The parser previously raised
    ``NotImplementedError`` for every one of these, so a stream carrying MIDI
    clock -- 24 bytes per quarter note -- killed it immediately.
    """

    #: Status byte, set by each subclass.
    STATUS: int = 0

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        return [self.STATUS]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __eq__(self, other: object) -> bool:
        return type(other) is type(self)

    def __hash__(self) -> int:
        return hash((self.__class__, self.STATUS))

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}()"

    @staticmethod
    def from_status(status: int) -> "SystemRealtime":
        """
        Build the message for a real-time status byte.

        :param status: Status byte (0xF8-0xFF)
        :return: The matching message instance
        :raises ValueError: If the byte is not a defined real-time status
        """
        try:
            return _BY_STATUS[status]()
        except KeyError:
            raise ValueError(
                f"Not a defined system real-time status byte: 0x{status:02X}"
            ) from None


class TimingClock(SystemRealtime):
    """MIDI Timing Clock (``0xF8``), sent 24 times per quarter note."""

    STATUS = MidiStatus.TIMING_CLOCK


class Start(SystemRealtime):
    """Start playback from the beginning (``0xFA``)."""

    STATUS = MidiStatus.START


class Continue(SystemRealtime):
    """Resume playback from the current position (``0xFB``)."""

    STATUS = MidiStatus.CONTINUE


class Stop(SystemRealtime):
    """Stop playback (``0xFC``)."""

    STATUS = MidiStatus.STOP


class ActiveSensing(SystemRealtime):
    """Active Sensing keep-alive (``0xFE``)."""

    STATUS = MidiStatus.ACTIVE_SENSING


class SystemReset(SystemRealtime):
    """Reset all receivers to power-up state (``0xFF``)."""

    STATUS = MidiStatus.SYSTEM_RESET


# 0xF9 and 0xFD are undefined in the MIDI specification and are deliberately
# absent: from_status rejects them rather than inventing a message.
_BY_STATUS: Dict[int, Type[SystemRealtime]] = {
    cls.STATUS: cls for cls in (TimingClock, Start, Continue, Stop, ActiveSensing, SystemReset)
}
