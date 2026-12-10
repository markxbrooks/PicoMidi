<div align="center">

![PicoMidi Logo](resources/picomidi_logo_640.png)

# PicoMidi

**A lightweight, focused MIDI library for Python**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![PyPI](https://img.shields.io/pypi/v/picomidi.svg)](https://pypi.org/project/picomidi/)
[![Tests](https://github.com/markxbrooks/PicoMidi/actions/workflows/tests.yml/badge.svg)](https://github.com/markxbrooks/PicoMidi/actions/workflows/tests.yml)

</div>

---

## Overview

PicoMidi provides core MIDI protocol functionality with a clean, type-safe API. Built for developers who need reliable MIDI message handling without the bloat.

## Features

- **Type-safe MIDI values**: `Note`, `Velocity`, `ControlValue`, `ProgramNumber`, `PitchBendValue`
- **Message classes**: `NoteOn`, `NoteOff`, `ControlChange`, `ProgramChange`,
  `PitchBend`, `PolyAftertouch`, `ChannelAftertouch`, `RPN`, `NRPN`
- **System messages**: real-time (clock, start/stop/continue), system common
  (song position, song select, MTC quarter frame, tune request)
- **Roland SysEx**: `RolandSysExMessage`, with address/data/checksum handling
- **Parser**: Convert a raw MIDI byte stream to message objects, with running
  status, transparent system real-time extraction, and SysEx framing
- **Playback**: `PlaybackEngine`, `PlaybackScheduler` -- tempo maps, transport, per-track
  volume/transpose/channel mapping (extra: `playback`)
- **Utilities**: Value conversions, validation, formatting, timing calculations
- **Core constants**: Status bytes, channels, bitmasks

### Capability matrix

What the MIDI protocol layer does and does not yet handle. This table is
deliberately conservative: anything marked partial or missing should not be
relied on until it has test vectors behind it.

| Capability | Status |
|---|---|
| Channel voice: note on/off, CC, program change, pitch bend | Supported, tested |
| Channel voice: poly and channel aftertouch | Supported, tested |
| RPN / NRPN construction | Supported (untested) |
| Roland SysEx construction and parsing | Supported, tested |
| Generic SysEx | Supported, tested |
| 14-bit value helpers (combine/split/clamp) | Supported, tested |
| Tempo, tick and timing conversions | Supported, tested |
| Parsing: running status | Supported, tested |
| Parsing: a stream split at arbitrary byte boundaries | Supported, tested |
| Parsing: system real-time (`0xF8`-`0xFF`) | Supported, tested |
| Parsing: system common (`0xF1`-`0xF6`) | Supported, tested |
| Parsing: SysEx, returned as a message | Supported, tested |
| Parsing: real-time bytes interleaved mid-message or inside SysEx | Supported, tested |
| Parsing: malformed and truncated input | Supported, tested -- counted in `Parser.dropped_bytes`, never dropped silently |
| MIDI file reading/writing | Not provided -- use `mido` |
| MIDI port I/O | Not provided -- use `mido` or `python-rtmidi` |

Everything marked tested is covered by byte-level test vectors in
[`tests/test_parser_protocol.py`](tests/test_parser_protocol.py) -- known wire
sequences, not object construction. RPN/NRPN construction is the one piece
still without tests.

## Installation

```bash
pip install picomidi
```

The core is pure standard library -- `import picomidi` pulls in no third-party
package. Two subpackages need more, and each has an extra:

```bash
pip install "picomidi[playback]"   # picomidi.playback -- needs mido, decologr
pip install "picomidi[qt]"         # picomidi.ui, playback.worker -- needs PySide6, picoui
```

Python 3.10 or newer.

## Quick Start

### Creating Messages

```python
from picomidi import NoteOn, NoteOff, ControlChange, ProgramChange, PitchBend
from picomidi.core import Channel, Note, Velocity, ControlValue, ProgramNumber, PitchBendValue

# Create a Note On message (Middle C, full velocity, channel 1)
note_on = NoteOn(
    channel=Channel.CH1,
    note=Note(60),  # Middle C
    velocity=Velocity(127)
)

# Convert to bytes
bytes_data = note_on.to_bytes()  # b'\x90<\x7f'

# Convert to hex string
hex_str = note_on.to_hex_string()  # "90 3C 7F"
```

### Using Note Names

```python
from picomidi.core import Note

# Create note from name
note = Note.from_name("C4")  # Middle C
note = Note.from_name("A#3")  # A sharp, octave 3
note = Note.from_name("Bb5")  # B flat, octave 5

# Convert to name
name = note.to_name()  # "C4"
name = note.to_name(use_sharps=False)  # "Db4" instead of "C#4"
```

### Parsing Messages

```python
from picomidi.parser import Parser

parser = Parser()

# Feed raw MIDI bytes
raw_bytes = b'\x90<\x7f'  # Note On message
for message in parser.feed(raw_bytes):
    print(message)  # NoteOn(channel=1, note=Note(C4), velocity=127)
    print(message.to_hex_string())  # "90 3C 7F"
```

### Value Conversions

```python
from picomidi.utils.conversion import (
    combine_7bit_msb_lsb,
    split_14bit_to_7bit,
    clamp_midi_value
)

# Combine two 7-bit values into 14-bit
msb, lsb = 0x40, 0x20
value_14bit = combine_7bit_msb_lsb(msb, lsb)  # 8224  == (0x40 << 7) | 0x20

# Split 14-bit value
msb, lsb = split_14bit_to_7bit(value_14bit)  # (64, 32)

# Clamp values
clamped = clamp_midi_value(200)  # 127 (max MIDI value)
```

### Timing Calculations

```python
from picomidi.utils.timing import (
    bpm_to_microseconds_per_quarter,
    ticks_to_milliseconds
)

# Convert BPM to microseconds per quarter note (for MIDI files)
usec = bpm_to_microseconds_per_quarter(120)  # 500000

# Convert ticks to milliseconds
ms = ticks_to_milliseconds(
    ticks=480,
    ticks_per_beat=480,
    bpm=120
)  # 500.0  -- one beat at 120 BPM is half a second
```

## Project Structure

```
picomidi/
├── core/               # Core protocol definitions
│   ├── bitmask.py      # Bit masks
│   ├── channel.py      # Channel handling
│   ├── midistatus.py   # Status bytes
│   ├── tempo.py        # Tempo constants and conversions
│   ├── types.py        # Type-safe value classes
│   ├── value.py        # Value constants and validation
│   └── parameter/      # Parameter address model
├── constant.py         # MIDI constants (Midi)
├── message/            # Message classes (behaviour)
│   ├── base.py         # Base message class
│   ├── type.py         # mido-compatible type enums
│   ├── channel_voice/  # Note on/off, CC, PC, pitch bend, RPN, NRPN
│   └── sysex/          # RolandSysExMessage
├── messages/           # Message constants (byte tables) -- see note below
├── parser/             # Message parsing
│   └── parser.py       # Parser implementation
├── sysex/              # SysEx conversion, Roland encoding, parameter addresses
├── rpn/                # RPN/NRPN parameter maps
├── playback/           # Playback engine, scheduler, Qt worker  [extra: playback]
├── pattern/            # Pattern measures and steps
├── sequencer/          # Sequencer events
├── ui/                 # Qt widget specs  [extra: qt]
└── utils/              # Utilities
    ├── conversion.py   # Value conversions
    ├── validation.py   # Value validation
    ├── formatting.py   # Message formatting
    └── timing.py       # Timing calculations
```

> **`message` vs `messages`.** These are different things with confusingly
> similar names. `picomidi.message` holds message *classes* with behaviour
> (`NoteOn`, `ControlChange`, ...). `picomidi.messages` holds *constant tables*
> (`MidiNote`, `MidiSysExByte`, and CC/PC/pitch-bend status bytes). Both export
> names like `ControlChange`, so importing from the subpackages directly can
> collide; the top level disambiguates them as `ControlChange` and
> `ControlChangeStatus`. Prefer the top-level imports.

Several top-level modules (`channel.py`, `note.py`, `tempo.py`, `value.py`,
`aftertouch.py`, `song.py`, and the `pc/` and `pitch/` packages) are backward
compatibility shims that re-export from the locations above and raise a
`DeprecationWarning`. They are not part of the current API.

## Design Principles

1. **Lightweight**: A pure-standard-library core, with third-party
   dependencies confined to optional extras
2. **Type-safe**: Use dataclasses and type hints throughout
3. **Composable**: Messages can be easily combined and extended
4. **Well-tested**: Every capability claimed above is backed by tests; see
   the capability matrix for what is not yet there
5. **Documented**: Clear docstrings and examples

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<div align="center">

Made with ❤️ for the MIDI community

</div>
