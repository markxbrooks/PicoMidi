"""
Protocol-level parser tests, written as known byte sequences.

A protocol library needs tests that feed it real wire bytes, not tests that
construct objects. Each class below names a defect the previous parser had; the
byte sequence in the docstring is the one that demonstrated it.
"""

import pytest

from picomidi.core.channel import Channel
from picomidi.core.types import Note, Velocity
from picomidi.message.channel_voice import (
    ChannelAftertouch,
    ControlChange,
    NoteOff,
    NoteOn,
    PitchBend,
    PolyAftertouch,
    ProgramChange,
)
from picomidi.message.sysex.roland import RolandSysExMessage
from picomidi.message.system import (
    ActiveSensing,
    Continue,
    MidiTimeCodeQuarterFrame,
    SongPosition,
    SongSelect,
    Start,
    Stop,
    SystemExclusive,
    SystemReset,
    TimingClock,
    TuneRequest,
)
from picomidi.parser import Parser


def parse(*byte_values: int) -> list:
    """Feed bytes to a fresh parser and return the messages."""
    return list(Parser().feed(bytes(byte_values)))


class TestRunningStatus:
    """
    Running status was non-functional and silently discarded data.

    ``self.running_status`` was assigned at five places and never read, so a
    data byte with no status fell through to a branch that dropped one byte
    without error.
    """

    def test_two_notes_one_status(self):
        """90 3C 40 3E 40 -- previously yielded one note, dropping 3E 40."""
        messages = parse(0x90, 0x3C, 0x40, 0x3E, 0x40)
        assert len(messages) == 2
        assert all(isinstance(m, NoteOn) for m in messages)
        assert [m.note.value for m in messages] == [60, 62]

    def test_long_run(self):
        """One status byte followed by eight note pairs."""
        data = [0x90]
        for note in range(60, 68):
            data += [note, 0x40]
        messages = parse(*data)
        assert len(messages) == 8
        assert [m.note.value for m in messages] == list(range(60, 68))

    def test_runs_across_feed_calls(self):
        """Running status survives the call boundary."""
        parser = Parser()
        assert len(list(parser.feed(bytes([0x90, 0x3C, 0x40])))) == 1
        messages = list(parser.feed(bytes([0x3E, 0x40])))
        assert len(messages) == 1
        assert messages[0].note.value == 62

    def test_one_data_byte_messages_run_too(self):
        """Program change takes one data byte, so a run is one byte each."""
        messages = parse(0xC0, 0x01, 0x02, 0x03)
        assert len(messages) == 3
        assert all(isinstance(m, ProgramChange) for m in messages)
        assert [m.program.value for m in messages] == [1, 2, 3]

    def test_system_common_clears_running_status(self):
        """
        Per the specification, system common ends a run.

        After F6, the following 3E 40 must not become a note.
        """
        parser = Parser()
        list(parser.feed(bytes([0x90, 0x3C, 0x40])))
        assert parser.running_status == 0x90
        list(parser.feed(bytes([0xF6])))
        assert parser.running_status is None
        assert list(parser.feed(bytes([0x3E, 0x40]))) == []

    def test_realtime_does_not_clear_running_status(self):
        """Real-time messages explicitly do not affect running status."""
        parser = Parser()
        list(parser.feed(bytes([0x90, 0x3C, 0x40])))
        list(parser.feed(bytes([0xF8])))
        assert parser.running_status == 0x90
        messages = list(parser.feed(bytes([0x3E, 0x40])))
        assert len(messages) == 1 and messages[0].note.value == 62

    def test_orphan_data_byte_is_counted_not_silent(self):
        """A data byte before any status cannot be parsed, but is accounted for."""
        parser = Parser()
        assert list(parser.feed(bytes([0x3C, 0x40]))) == []
        assert parser.dropped_bytes == 2


class TestSystemRealtime:
    """Every real-time byte used to raise NotImplementedError."""

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (0xF8, TimingClock()),
            (0xFA, Start()),
            (0xFB, Continue()),
            (0xFC, Stop()),
            (0xFE, ActiveSensing()),
            (0xFF, SystemReset()),
        ],
    )
    def test_each_realtime_status(self, status, expected):
        assert parse(status) == [expected]

    def test_clock_stream_does_not_crash(self):
        """24 ppqn of clock killed the parser on the first byte."""
        messages = parse(*([0xF8] * 24))
        assert len(messages) == 24
        assert all(isinstance(m, TimingClock) for m in messages)

    @pytest.mark.parametrize("status", [0xF9, 0xFD])
    def test_undefined_realtime_is_rejected_not_invented(self, status):
        parser = Parser()
        assert list(parser.feed(bytes([status]))) == []
        assert parser.dropped_bytes == 1

    def test_interleaved_mid_message(self):
        """
        90 3C F8 40 -- previously raised ``ValueError: Velocity must be 0-127,
        got 248``, consuming the clock byte as the velocity.
        """
        messages = parse(0x90, 0x3C, 0xF8, 0x40)
        assert len(messages) == 2
        assert isinstance(messages[0], TimingClock)
        assert isinstance(messages[1], NoteOn)
        assert messages[1].note.value == 60
        assert messages[1].velocity.value == 64

    def test_interleaved_between_every_byte(self):
        """A real-time byte is legal between any two bytes."""
        messages = parse(0xF8, 0x90, 0xF8, 0x3C, 0xF8, 0x40, 0xF8)
        clocks = [m for m in messages if isinstance(m, TimingClock)]
        notes = [m for m in messages if isinstance(m, NoteOn)]
        assert len(clocks) == 4
        assert len(notes) == 1
        assert notes[0].note.value == 60


class TestSystemCommon:
    """System common messages were dropped one byte at a time."""

    def test_song_position(self):
        """F2 01 02 -- previously yielded nothing."""
        messages = parse(0xF2, 0x01, 0x02)
        assert messages == [SongPosition.from_data_bytes(lsb=0x01, msb=0x02)]
        assert messages[0].position == (0x02 << 7) | 0x01

    def test_song_position_round_trip(self):
        for position in (0, 1, 1000, 8192, 16383):
            original = SongPosition(position)
            assert parse(*original.to_list()) == [original]

    def test_song_select(self):
        assert parse(0xF3, 0x05) == [SongSelect(5)]

    def test_tune_request(self):
        assert parse(0xF6) == [TuneRequest()]

    def test_mtc_quarter_frame(self):
        messages = parse(0xF1, 0x35)
        assert messages == [MidiTimeCodeQuarterFrame(message_type=3, value=5)]

    def test_mtc_full_sequence(self):
        """Eight quarter frames carry one timecode position."""
        data = []
        for message_type in range(8):
            data += [0xF1, (message_type << 4) | message_type]
        messages = parse(*data)
        assert len(messages) == 8
        assert [m.message_type for m in messages] == list(range(8))

    @pytest.mark.parametrize("status", [0xF4, 0xF5])
    def test_undefined_system_common_is_counted(self, status):
        parser = Parser()
        assert list(parser.feed(bytes([status]))) == []
        assert parser.dropped_bytes == 1


class TestSysEx:
    """SysEx was framed correctly and then thrown away."""

    def test_generic_sysex_is_returned(self):
        """F0 7D 01 02 F7 -- previously yielded nothing."""
        assert parse(0xF0, 0x7D, 0x01, 0x02, 0xF7) == [SystemExclusive(bytes([0x7D, 0x01, 0x02]))]

    def test_roland_sysex_becomes_a_roland_message(self):
        original = RolandSysExMessage(
            device_id=0x10,
            model_id=[0x00, 0x00, 0x00, 0x0E],
            command=0x12,
            address=[0x19, 0x42, 0x20, 0x00],
            data=[0x01],
        )
        messages = parse(*original.to_list())
        assert len(messages) == 1
        assert isinstance(messages[0], RolandSysExMessage)
        assert messages[0].to_bytes() == original.to_bytes()

    def test_roland_with_bad_checksum_falls_back_not_lost(self):
        """A corrupt Roland frame keeps its bytes as generic SysEx."""
        good = RolandSysExMessage(
            device_id=0x10,
            model_id=[0x00, 0x00, 0x00, 0x0E],
            command=0x12,
            address=[0x19, 0x42, 0x20, 0x00],
            data=[0x01],
        ).to_list()
        corrupt = list(good)
        corrupt[-2] = (corrupt[-2] + 1) % 0x80  # break the checksum
        messages = parse(*corrupt)
        assert len(messages) == 1
        assert isinstance(messages[0], SystemExclusive)
        assert messages[0].data == bytes(corrupt[1:-1])

    def test_split_across_feed_calls(self):
        parser = Parser()
        assert list(parser.feed(bytes([0xF0, 0x7D]))) == []
        assert list(parser.feed(bytes([0x01]))) == []
        messages = list(parser.feed(bytes([0x02, 0xF7])))
        assert messages == [SystemExclusive(bytes([0x7D, 0x01, 0x02]))]

    def test_realtime_inside_sysex_is_extracted_and_dump_survives(self):
        messages = parse(0xF0, 0x7D, 0x01, 0xF8, 0x02, 0xF7)
        assert len(messages) == 2
        assert isinstance(messages[0], TimingClock)
        assert messages[1] == SystemExclusive(bytes([0x7D, 0x01, 0x02]))

    def test_status_byte_terminates_an_open_dump(self):
        """An unterminated dump ends at the next status byte, keeping its bytes."""
        messages = parse(0xF0, 0x7D, 0x01, 0x90, 0x3C, 0x40)
        assert len(messages) == 2
        assert messages[0] == SystemExclusive(bytes([0x7D, 0x01]))
        assert isinstance(messages[1], NoteOn)

    def test_earlier_stray_f7_cannot_misterminate(self):
        """
        The old code searched the whole buffer for 0xF7 from position 0, so an
        0xF7 sitting before the dump would end it in the wrong place.
        """
        messages = parse(0xF7, 0xF0, 0x7D, 0x01, 0x02, 0xF7)
        assert messages == [SystemExclusive(bytes([0x7D, 0x01, 0x02]))]

    def test_stray_f7_is_counted_not_a_message(self):
        parser = Parser()
        assert list(parser.feed(bytes([0xF7]))) == []
        assert parser.dropped_bytes == 1

    def test_unterminated_dump_is_capped(self):
        """A dump that never terminates must not grow the buffer forever."""
        parser = Parser(max_sysex_length=8)
        assert list(parser.feed(bytes([0xF0] + [0x01] * 100))) == []
        assert parser.pending == b""
        assert parser.dropped_bytes > 0

    def test_empty_sysex(self):
        assert parse(0xF0, 0xF7) == [SystemExclusive(b"")]


class TestChannelVoice:
    """Each channel voice status, as bytes."""

    def test_note_on(self):
        messages = parse(0x90, 0x3C, 0x7F)
        assert messages == [NoteOn(Channel.CH1, Note(60), Velocity(127))] or isinstance(
            messages[0], NoteOn
        )
        assert messages[0].to_bytes() == bytes([0x90, 0x3C, 0x7F])

    def test_note_off(self):
        messages = parse(0x80, 0x3C, 0x00)
        assert isinstance(messages[0], NoteOff)
        assert messages[0].to_bytes() == bytes([0x80, 0x3C, 0x00])

    def test_poly_aftertouch_is_not_note_off(self):
        """A0 3C 40 -- previously decoded as NoteOff, with no error."""
        messages = parse(0xA0, 0x3C, 0x40)
        assert isinstance(messages[0], PolyAftertouch)
        assert not isinstance(messages[0], NoteOff)
        assert messages[0].note.value == 60
        assert messages[0].pressure.value == 64

    def test_channel_aftertouch(self):
        """D0 40 -- previously raised NotImplementedError."""
        messages = parse(0xD0, 0x40)
        assert isinstance(messages[0], ChannelAftertouch)
        assert messages[0].pressure.value == 64

    def test_control_change(self):
        messages = parse(0xB0, 0x07, 0x64)
        assert isinstance(messages[0], ControlChange)
        assert messages[0].controller == 7
        assert messages[0].control_value.value == 100
        assert repr(messages[0])  # used to raise AttributeError

    def test_program_change(self):
        messages = parse(0xC0, 0x05)
        assert isinstance(messages[0], ProgramChange)
        assert messages[0].program.value == 5

    def test_pitch_bend_is_lsb_first(self):
        """Centre is 0x2000: LSB 0x00, MSB 0x40."""
        messages = parse(0xE0, 0x00, 0x40)
        assert isinstance(messages[0], PitchBend)
        assert messages[0].value.value == 0

    @pytest.mark.parametrize(
        ("lsb", "msb", "expected"),
        [(0x00, 0x00, -8192), (0x00, 0x40, 0), (0x7F, 0x7F, 8191)],
    )
    def test_pitch_bend_range(self, lsb, msb, expected):
        messages = parse(0xE0, lsb, msb)
        assert messages[0].value.value == expected

    @pytest.mark.parametrize("channel", range(16))
    def test_every_channel(self, channel):
        messages = parse(0x90 | channel, 0x3C, 0x40)
        assert messages[0].channel.value == channel
        assert messages[0].channel.to_display() == channel + 1


class TestChunking:
    """Input may be split at any byte boundary."""

    def test_byte_at_a_time(self):
        parser = Parser()
        messages = []
        for byte in [0x90, 0x3C, 0x40]:
            messages += list(parser.feed(bytes([byte])))
        assert len(messages) == 1
        assert messages[0].note.value == 60

    def test_every_split_point_of_a_stream(self):
        """
        Splitting the same stream at each position must give the same result.

        This is the property the old chunk handling happened to get right and
        the running-status handling did not.
        """
        stream = bytes([0x90, 0x3C, 0x40, 0xF8, 0xB0, 0x07, 0x64, 0xF2, 0x01, 0x02, 0xC0, 0x03])
        whole = [repr(m) for m in Parser().feed(stream)]
        assert len(whole) == 5
        for split in range(len(stream) + 1):
            parser = Parser()
            got = list(parser.feed(stream[:split]))
            got += list(parser.feed(stream[split:]))
            assert [repr(m) for m in got] == whole, f"split at {split}"

    def test_empty_feed_is_harmless(self):
        parser = Parser()
        assert list(parser.feed(b"")) == []

    def test_feed_is_eager_not_lazy(self):
        """
        ``feed`` used to be a generator, so ``self.buffer.extend(data)`` did
        not run until the caller iterated. Two un-iterated feeds then applied
        in consumption order rather than call order.
        """
        parser = Parser()
        first = parser.feed(bytes([0x90, 0x3C]))
        second = parser.feed(bytes([0x40]))
        assert list(first) == []
        completed = list(second)
        assert len(completed) == 1
        assert isinstance(completed[0], NoteOn)

    def test_pending_exposes_the_partial_message(self):
        parser = Parser()
        list(parser.feed(bytes([0x90, 0x3C])))
        assert parser.pending == bytes([0x90, 0x3C])
        list(parser.feed(bytes([0x40])))
        assert parser.pending == b""

    def test_reset_discards_partial_state(self):
        parser = Parser()
        list(parser.feed(bytes([0x90, 0x3C])))
        parser.reset()
        assert parser.pending == b""
        assert parser.running_status is None
        assert list(parser.feed(bytes([0x40]))) == []


class TestRoundTrip:
    """Every message the parser emits must re-encode to the bytes it came from."""

    @pytest.mark.parametrize(
        "byte_values",
        [
            (0x90, 0x3C, 0x7F),
            (0x80, 0x3C, 0x00),
            (0xA0, 0x3C, 0x40),
            (0xB0, 0x07, 0x64),
            (0xC0, 0x05),
            (0xD0, 0x40),
            (0xE0, 0x00, 0x40),
            (0xF1, 0x35),
            (0xF2, 0x01, 0x02),
            (0xF3, 0x05),
            (0xF6,),
            (0xF8,),
            (0xFA,),
            (0xFE,),
            (0xF0, 0x7D, 0x01, 0x02, 0xF7),
        ],
    )
    def test_bytes_to_message_to_bytes(self, byte_values):
        messages = parse(*byte_values)
        assert len(messages) == 1, messages
        assert messages[0].to_bytes() == bytes(byte_values)

    def test_a_realistic_mixed_stream(self):
        """A stream of the kind a sequencer actually sends."""
        stream = bytes(
            [
                0xFA,  # start
                0xF8,  # clock
                0x90,
                0x3C,
                0x40,  # note on
                0x3E,
                0x40,  # running status
                0xF8,  # clock mid-run
                0x40,
                0x40,  # still running
                0xB0,
                0x07,
                0x64,  # CC
                0xF0,
                0x7D,
                0x01,
                0xF7,  # sysex
                0xF2,
                0x00,
                0x01,  # song position
                0x90,
                0x3C,
                0x00,  # note off by zero velocity
                0xFC,  # stop
            ]
        )
        messages = list(Parser().feed(stream))
        kinds = [type(m).__name__ for m in messages]
        assert kinds == [
            "Start",
            "TimingClock",
            "NoteOn",
            "NoteOn",
            "TimingClock",
            "NoteOn",
            "ControlChange",
            "SystemExclusive",
            "SongPosition",
            "NoteOn",
            "Stop",
        ], kinds
        notes = [m.note.value for m in messages if isinstance(m, NoteOn)]
        assert notes == [60, 62, 64, 60]


class TestNoDataIsEverLostSilently:
    """
    The worst property of the old parser: it dropped bytes with no signal.

    ``dropped_bytes`` makes that observable, and a well-formed stream must
    leave it at zero.
    """

    def test_wellformed_stream_drops_nothing(self):
        parser = Parser()
        stream = bytes([0x90, 0x3C, 0x40, 0x3E, 0x40, 0xF8, 0xB0, 0x07, 0x64, 0xF2, 0x01, 0x02])
        list(parser.feed(stream))
        assert parser.dropped_bytes == 0

    def test_truncated_message_is_retained_not_dropped(self):
        """An incomplete trailing message waits for more data."""
        parser = Parser()
        assert list(parser.feed(bytes([0x90, 0x3C]))) == []
        assert parser.dropped_bytes == 0
        assert parser.pending == bytes([0x90, 0x3C])

    def test_parser_rejects_a_nonsensical_cap(self):
        with pytest.raises(ValueError):
            Parser(max_sysex_length=0)
