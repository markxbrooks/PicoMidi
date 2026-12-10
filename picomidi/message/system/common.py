"""
System Common Messages (0xF1-0xF6)

Unlike real-time messages these carry data bytes, and they **clear running
status**. The parser previously dropped them one byte at a time, so a Song
Position Pointer vanished silently along with its two data bytes.

System Exclusive (0xF0) is also system common, but is variable length and lives
in :mod:`picomidi.message.system.sysex`.
"""

from typing import List

from picomidi.core.midistatus import MidiStatus
from picomidi.message.base import Message
from picomidi.utils.conversion import combine_7bit_msb_lsb, split_14bit_to_7bit


class MidiTimeCodeQuarterFrame(Message):
    """
    MIDI Time Code Quarter Frame (``0xF1``), one data byte.

    The data byte packs a 3-bit message type in bits 6-4 and a 4-bit value in
    bits 3-0; eight of these in sequence carry one full timecode position.
    """

    def __init__(self, message_type: int, value: int):
        """
        Create an MTC Quarter Frame message.

        :param message_type: Piece of the timecode this frame carries (0-7)
        :param value: Nibble of data for that piece (0-15)
        """
        if not 0 <= message_type <= 7:
            raise ValueError(f"MTC message type must be 0-7, got {message_type}")
        if not 0 <= value <= 15:
            raise ValueError(f"MTC value must be 0-15, got {value}")
        self.message_type = message_type
        self.value = value

    @classmethod
    def from_data_byte(cls, data: int) -> "MidiTimeCodeQuarterFrame":
        """
        Build from the raw data byte.

        :param data: Data byte (0-127)
        :return: The parsed message
        """
        if not 0 <= data <= 127:
            raise ValueError(f"MTC data byte must be 0-127, got {data}")
        return cls(message_type=(data >> 4) & 0x07, value=data & 0x0F)

    @property
    def data_byte(self) -> int:
        """The packed data byte."""
        return ((self.message_type & 0x07) << 4) | (self.value & 0x0F)

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        return [MidiStatus.MIDI_TIME_CODE, self.data_byte]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MidiTimeCodeQuarterFrame):
            return NotImplemented
        return (self.message_type, self.value) == (other.message_type, other.value)

    def __repr__(self) -> str:
        return f"MidiTimeCodeQuarterFrame(message_type={self.message_type}, value={self.value})"


class SongPosition(Message):
    """
    Song Position Pointer (``0xF2``), two data bytes, LSB first.

    The position is a 14-bit count of MIDI beats, where one beat is six timing
    clocks (a sixteenth note).
    """

    def __init__(self, position: int):
        """
        Create a Song Position Pointer message.

        :param position: Position in MIDI beats (0-16383)
        """
        if not 0 <= position <= 16383:
            raise ValueError(f"Song position must be 0-16383, got {position}")
        self.position = position

    @classmethod
    def from_data_bytes(cls, lsb: int, msb: int) -> "SongPosition":
        """
        Build from the two data bytes, in wire order.

        :param lsb: Least significant 7 bits (sent first)
        :param msb: Most significant 7 bits
        :return: The parsed message
        """
        return cls(combine_7bit_msb_lsb(msb, lsb))

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        msb, lsb = split_14bit_to_7bit(self.position)
        return [MidiStatus.SONG_POSITION, lsb, msb]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SongPosition):
            return NotImplemented
        return self.position == other.position

    def __repr__(self) -> str:
        return f"SongPosition(position={self.position})"


class SongSelect(Message):
    """Song Select (``0xF3``), one data byte."""

    def __init__(self, song: int):
        """
        Create a Song Select message.

        :param song: Song number (0-127)
        """
        if not 0 <= song <= 127:
            raise ValueError(f"Song number must be 0-127, got {song}")
        self.song = song

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        return [MidiStatus.SONG_SELECT, self.song]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SongSelect):
            return NotImplemented
        return self.song == other.song

    def __repr__(self) -> str:
        return f"SongSelect(song={self.song})"


class TuneRequest(Message):
    """Tune Request (``0xF6``), no data bytes."""

    def to_list(self) -> List[int]:
        """Convert to list of integers."""
        return [MidiStatus.TUNE_REQUEST]

    def to_bytes(self) -> bytes:
        """Convert to bytes."""
        return bytes(self.to_list())

    def __eq__(self, other: object) -> bool:
        return isinstance(other, TuneRequest)

    def __hash__(self) -> int:
        return hash(TuneRequest)

    def __repr__(self) -> str:
        return "TuneRequest()"
