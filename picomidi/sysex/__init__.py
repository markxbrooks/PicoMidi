"""
SysEx helpers.

Only the ``MidiSysExByte`` re-export from this package is deprecated; use
:mod:`picomidi.messages.sysex` for it instead. The rest of the package is live
code -- :mod:`picomidi.sysex.conversion`, :mod:`picomidi.sysex.roland` and
:mod:`picomidi.sysex.parameter` -- and is not going away.

The deprecation warning is raised lazily, on attribute access, rather than at
package import. Raised at import time it fired for every consumer of the live
submodules too (``picomidi.sysex.parameter.address`` above all), telling them to
move to an unrelated module that has nothing they were asking for.
"""

import warnings
from typing import Any

__all__ = ["MidiSysExByte"]


def __getattr__(name: str) -> Any:
    if name == "MidiSysExByte":
        warnings.warn(
            "picomidi.sysex.MidiSysExByte is deprecated; "
            "use picomidi.messages.sysex.MidiSysExByte instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        from picomidi.messages.sysex import MidiSysExByte

        return MidiSysExByte
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
