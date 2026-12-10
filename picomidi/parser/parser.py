"""
MIDI Message Parser

Converts a raw MIDI byte stream into message objects.

The parser is a byte-oriented state machine, which is what the MIDI wire
protocol requires:

- **Running status** is honoured. A data byte with no preceding status byte
  continues the last channel voice message type.
- **System real-time bytes** (``0xF8``-``0xFF``) are extracted transparently
  from any position, including between the bytes of another message and inside
  a System Exclusive dump, and do not disturb the message they interrupt.
- **System common messages** (``0xF1``-``0xF6``) are decoded, and clear running
  status as the specification requires.
- **System Exclusive** is accumulated from ``0xF0`` to ``0xF7`` and returned as
  a message: a :class:`~picomidi.message.sysex.roland.RolandSysExMessage` when
  the payload is Roland's, otherwise a
  :class:`~picomidi.message.system.sysex.SystemExclusive`.
- Input may be **split across calls** at any byte boundary.

Every one of those points was broken or missing before. Most seriously,
running status silently *discarded* data: ``90 3C 40 3E 40`` produced one note
and dropped the second, with no error.

Example::

    >>> parser = Parser()
    >>> list(parser.feed(b"\\x90\\x3c\\x40\\x3e\\x40"))
    [NoteOn(channel=1, note=C4, velocity=64), NoteOn(channel=1, note=D4, velocity=64)]
"""

from typing import Dict, Iterator, List, Optional, Union

from picomidi.core.bitmask import BitMask
from picomidi.core.channel import Channel
from picomidi.core.midistatus import MidiStatus
from picomidi.core.types import (
    ControlValue,
    Note,
    PitchBendValue,
    Pressure,
    ProgramNumber,
    Velocity,
)
from picomidi.message.base import Message
from picomidi.message.channel_voice.channel_aftertouch import ChannelAftertouch
from picomidi.message.channel_voice.control_change import ControlChange
from picomidi.message.channel_voice.note_off import NoteOff
from picomidi.message.channel_voice.note_on import NoteOn
from picomidi.message.channel_voice.pitch_bend import PitchBend
from picomidi.message.channel_voice.poly_aftertouch import PolyAftertouch
from picomidi.message.channel_voice.program_change import ProgramChange
from picomidi.message.sysex.roland import RolandSysExMessage
from picomidi.message.system.common import (
    MidiTimeCodeQuarterFrame,
    SongPosition,
    SongSelect,
    TuneRequest,
)
from picomidi.message.system.realtime import SystemRealtime
from picomidi.message.system.sysex import SystemExclusive
from picomidi.messages.sysex import MidiSysExByte
from picomidi.utils.conversion import combine_7bit_msb_lsb

#: Anything the parser can return.
ParsedMessage = Union[Message, SystemExclusive, RolandSysExMessage]

#: Number of data bytes each status expects.
_DATA_LENGTHS: Dict[int, int] = {
    MidiStatus.NOTE_OFF: 2,
    MidiStatus.NOTE_ON: 2,
    MidiStatus.POLY_AFTERTOUCH: 2,
    MidiStatus.CONTROL_CHANGE: 2,
    MidiStatus.PROGRAM_CHANGE: 1,
    MidiStatus.CHANNEL_AFTERTOUCH: 1,
    MidiStatus.PITCH_BEND: 2,
    MidiStatus.MIDI_TIME_CODE: 1,
    MidiStatus.SONG_POSITION: 2,
    MidiStatus.SONG_SELECT: 1,
    MidiStatus.TUNE_REQUEST: 0,
}

#: Roland's manufacturer ID, and the shortest valid Roland frame.
_ROLAND_ID = 0x41
_ROLAND_MIN_FRAME = 13


class Parser:
    """
    Parse a raw MIDI byte stream into message objects.

    The parser is stateful: it remembers running status and any partially
    received message between calls to :meth:`feed`. Use :meth:`reset` when the
    stream is discontinuous, for example after reconnecting to a port.
    """

    #: Default cap on an in-progress SysEx payload, in bytes.
    DEFAULT_MAX_SYSEX_LENGTH = 65536

    def __init__(self, max_sysex_length: int = DEFAULT_MAX_SYSEX_LENGTH):
        """
        Initialize the parser.

        :param max_sysex_length: Largest SysEx payload to accumulate. A dump
            that never sends its ``0xF7`` terminator would otherwise grow the
            buffer without bound. On overflow the dump is abandoned and its
            byte count added to :attr:`dropped_bytes`.
        """
        if max_sysex_length < 1:
            raise ValueError(f"max_sysex_length must be positive, got {max_sysex_length}")
        self.max_sysex_length = max_sysex_length

        #: Bytes discarded as unparseable, for observability. A healthy stream
        #: leaves this at zero; the old parser dropped bytes silently.
        self.dropped_bytes = 0

        self._running_status: Optional[int] = None
        self._status: Optional[int] = None
        self._data: List[int] = []
        self._sysex: Optional[bytearray] = None

    # -- public API ------------------------------------------------------

    def feed(self, data: bytes) -> Iterator[ParsedMessage]:
        """
        Feed raw bytes and return the messages they completed.

        The bytes are consumed immediately, before anything is returned, so
        two calls to ``feed`` cannot be reordered by delaying iteration. (This
        method used to be a generator, which meant the buffer was not extended
        until the caller started iterating.)

        :param data: Raw MIDI bytes
        :return: Iterator over the messages completed by these bytes
        """
        messages: List[ParsedMessage] = []
        for byte in data:
            self._consume(byte, messages)
        return iter(messages)

    def reset(self) -> None:
        """Discard all state: running status, partial message and partial SysEx."""
        self._running_status = None
        self._status = None
        self._data = []
        self._sysex = None

    @property
    def pending(self) -> bytes:
        """
        The bytes of the message currently being assembled, if any.

        Empty between messages. Replaces the old public ``buffer`` attribute,
        which held unparsed input; the parser now consumes every byte as it
        arrives and keeps only the partial message.
        """
        if self._sysex is not None:
            return bytes([MidiSysExByte.START, *self._sysex])
        if self._status is None:
            return b""
        return bytes([self._status, *self._data])

    @property
    def running_status(self) -> Optional[int]:
        """The status byte running status would currently supply, if any."""
        return self._running_status

    # -- state machine ---------------------------------------------------

    def _consume(self, byte: int, out: List[ParsedMessage]) -> None:
        """
        Process one byte, appending any completed message to ``out``.

        :param byte: The byte to process (0-255)
        :param out: Accumulator for completed messages
        """
        # System real-time: one byte, legal anywhere, interrupts nothing.
        # Checked first so it works mid-message and inside a SysEx dump.
        if MidiStatus.is_system_realtime(byte):
            try:
                out.append(SystemRealtime.from_status(byte))
            except ValueError:
                # 0xF9 and 0xFD are undefined in the specification.
                self.dropped_bytes += 1
            return

        if byte == MidiSysExByte.END:
            self._finish_sysex(out)
            return

        if byte >= 0x80:
            self._begin_message(byte, out)
            return

        self._data_byte(byte, out)

    def _begin_message(self, status: int, out: List[ParsedMessage]) -> None:
        """
        Start a new message from a status byte.

        :param status: Status byte (0x80-0xF6)
        :param out: Accumulator for completed messages
        """
        # Any status byte terminates an open SysEx dump. Emit what arrived
        # rather than discarding it, then handle this byte normally.
        if self._sysex is not None:
            self._finish_sysex(out)

        if status == MidiSysExByte.START:
            self._sysex = bytearray()
            self._status = None
            self._data = []
            self._running_status = None
            return

        if MidiStatus.is_channel_voice(status):
            self._running_status = status
        else:
            # System common clears running status; 0xF4 and 0xF5 are undefined.
            self._running_status = None
            if status not in _DATA_LENGTHS:
                self.dropped_bytes += 1
                self._status = None
                self._data = []
                return

        self._status = status
        self._data = []
        self._complete_if_ready(out)

    def _data_byte(self, byte: int, out: List[ParsedMessage]) -> None:
        """
        Process a data byte (0x00-0x7F).

        :param byte: The data byte
        :param out: Accumulator for completed messages
        """
        if self._sysex is not None:
            if len(self._sysex) >= self.max_sysex_length:
                # Unterminated dump: abandon it rather than grow without bound.
                self.dropped_bytes += len(self._sysex) + 1
                self._sysex = None
                return
            self._sysex.append(byte)
            return

        if self._status is None:
            if self._running_status is None:
                # No status has ever been seen: nothing can be made of this.
                self.dropped_bytes += 1
                return
            # Running status: continue the previous channel voice message type.
            self._status = self._running_status
            self._data = []

        self._data.append(byte)
        self._complete_if_ready(out)

    def _complete_if_ready(self, out: List[ParsedMessage]) -> None:
        """
        Emit the pending message if it now has all its data bytes.

        :param out: Accumulator for completed messages
        """
        status = self._status
        if status is None:
            return

        key = status if status >= 0xF0 else MidiStatus.get_message_type(status)
        expected = _DATA_LENGTHS.get(key)
        if expected is None or len(self._data) < expected:
            return

        out.append(self._build(status, key, self._data))
        self._data = []
        # The message is complete, so nothing is pending. Running status is
        # kept separately in ``_running_status`` and supplies the status byte
        # again if a bare data byte follows, so clearing ``_status`` here does
        # not end the run -- it just keeps ``pending`` honest.
        self._status = None

    def _build(self, status: int, key: int, data: List[int]) -> ParsedMessage:
        """
        Build a message object from a complete status/data pair.

        :param status: The status byte
        :param key: Status for system messages, high nibble for channel voice
        :param data: The data bytes, of the length the status requires
        :return: The message object
        """
        if key == MidiStatus.TUNE_REQUEST:
            return TuneRequest()
        if key == MidiStatus.MIDI_TIME_CODE:
            return MidiTimeCodeQuarterFrame.from_data_byte(data[0])
        if key == MidiStatus.SONG_POSITION:
            return SongPosition.from_data_bytes(lsb=data[0], msb=data[1])
        if key == MidiStatus.SONG_SELECT:
            return SongSelect(data[0])

        # The status is known to be channel voice here, so the low nibble is
        # the channel. (MidiStatus.get_channel returns Optional[int], as it
        # answers None for non-channel-voice status bytes.)
        channel = Channel(status & BitMask.LOW_4_BITS)

        if key == MidiStatus.NOTE_ON:
            return NoteOn(channel, Note(data[0]), Velocity(data[1]))
        if key == MidiStatus.NOTE_OFF:
            return NoteOff(channel, Note(data[0]), Velocity(data[1]))
        if key == MidiStatus.POLY_AFTERTOUCH:
            return PolyAftertouch(channel, Note(data[0]), Pressure(data[1]))
        if key == MidiStatus.CONTROL_CHANGE:
            return ControlChange(channel, data[0], ControlValue(data[1]))
        if key == MidiStatus.PROGRAM_CHANGE:
            return ProgramChange(channel, ProgramNumber(data[0]))
        if key == MidiStatus.CHANNEL_AFTERTOUCH:
            return ChannelAftertouch(channel, Pressure(data[0]))
        if key == MidiStatus.PITCH_BEND:
            # Sent LSB first.
            return PitchBend(
                channel, PitchBendValue.from_14bit(combine_7bit_msb_lsb(data[1], data[0]))
            )

        raise AssertionError(f"unhandled status 0x{status:02X}")  # pragma: no cover

    def _finish_sysex(self, out: List[ParsedMessage]) -> None:
        """
        Close an open SysEx dump and emit it.

        A ``0xF7`` with no open dump is a stray byte and is counted, not
        reported as a message.

        :param out: Accumulator for completed messages
        """
        if self._sysex is None:
            self.dropped_bytes += 1
            return

        payload = bytes(self._sysex)
        self._sysex = None

        if payload[:1] == bytes([_ROLAND_ID]):
            frame = bytes([MidiSysExByte.START, *payload, MidiSysExByte.END])
            if len(frame) >= _ROLAND_MIN_FRAME:
                try:
                    out.append(RolandSysExMessage.from_bytes(frame))
                    return
                except ValueError:
                    # Malformed or bad checksum: keep the bytes as generic
                    # SysEx rather than losing them.
                    pass

        out.append(SystemExclusive(payload))
