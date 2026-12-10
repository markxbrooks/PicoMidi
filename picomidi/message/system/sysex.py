"""
System Exclusive Messages (0xF0 ... 0xF7)

A generic, manufacturer-agnostic SysEx message. The parser frames a dump from
``0xF0`` to ``0xF7`` and returns one of these; when the payload is Roland's it
returns a :class:`~picomidi.message.sysex.roland.RolandSysExMessage` instead.

Previously the parser framed SysEx correctly and then threw it away, so no
amount of valid SysEx ever produced a message.
"""

from typing import List

from picomidi.messages.sysex import MidiSysExByte


class SystemExclusive:
    """
    A System Exclusive message.

    Not a :class:`~picomidi.message.base.Message` subclass: ``Message`` models
    short messages with a fixed layout, while SysEx is a variable-length frame
    whose interior is defined by the manufacturer rather than by MIDI.

    :ivar data: The payload between ``0xF0`` and ``0xF7``, exclusive.
    """

    def __init__(self, data: bytes):
        """
        Create a System Exclusive message.

        :param data: Payload bytes, without the ``0xF0`` and ``0xF7`` framing.
            Every byte must be a data byte (0-127).
        :raises ValueError: If any byte has its high bit set
        """
        bad = [b for b in data if b > 0x7F]
        if bad:
            offenders = ", ".join(f"0x{b:02X}" for b in bad)
            raise ValueError(f"SysEx payload may only contain data bytes (0-127), got {offenders}")
        self.data = bytes(data)

    @property
    def manufacturer_id(self) -> bytes:
        """
        The manufacturer ID.

        One byte, or three when the first byte is ``0x00`` (the extended ID
        prefix). Empty for an empty payload.
        """
        if not self.data:
            return b""
        if self.data[0] == 0x00:
            return self.data[:3]
        return self.data[:1]

    def to_list(self) -> List[int]:
        """Convert to list of integers, framing included."""
        return [MidiSysExByte.START, *self.data, MidiSysExByte.END]

    def to_bytes(self) -> bytes:
        """Convert to bytes, framing included."""
        return bytes(self.to_list())

    def to_hex_string(self, separator: str = " ") -> str:
        """
        Convert to a hexadecimal string.

        :param separator: String to separate hex bytes
        :return: Hexadecimal string, e.g. ``"F0 41 10 F7"``
        """
        return separator.join(f"{b:02X}" for b in self.to_list())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SystemExclusive):
            return NotImplemented
        return self.data == other.data

    def __repr__(self) -> str:
        return f"SystemExclusive({self.to_hex_string()})"
