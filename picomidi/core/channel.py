"""
MIDI Channel Handling

This module provides utilities for working with MIDI channels.
MIDI channels are 1-based in user-facing APIs but 0-based internally.
"""

from enum import IntEnum

#: Number of MIDI channels. Preferred over the deprecated ``Channel.TOTAL_CHANNELS``
#: enum member, which is an illegal channel value sitting in a channel enum.
TOTAL_CHANNELS: int = 16

#: Number of JD-Xi parts. Preferred over ``Channel.TOTAL_JDXI_CHANNELS``, which is
#: merely an alias of :attr:`Channel.CH5`.
TOTAL_JDXI_CHANNELS: int = 4

#: Deprecated alias of :data:`TOTAL_CHANNELS`.
Channels: int = TOTAL_CHANNELS


class Channel(IntEnum):
    """
    MIDI channels (0-based for internal use, matching MIDI protocol).

    Note: Display values are 1-based (CH1 = 1, CH2 = 2, etc.)
    but internal values are 0-based (CH1 = 0, CH2 = 1, etc.)
    """

    CH1 = 0
    CH2 = 1
    CH3 = 2
    CH4 = 3
    CH5 = 4
    CH6 = 5
    CH7 = 6
    CH8 = 7
    CH9 = 8
    CH10 = 9
    CH11 = 10
    CH12 = 11
    CH13 = 12
    CH14 = 13
    CH15 = 14
    CH16 = 15

    # Deprecated: these are counts, not channels, and do not belong in this enum.
    # ``TOTAL_JDXI_CHANNELS`` is an alias of ``CH5``; ``TOTAL_CHANNELS`` is a real
    # member holding 16, which is not a valid MIDI channel. Both are kept for
    # backward compatibility -- use the module-level constants of the same name.
    # ``all()`` and ``all_channels()`` deliberately exclude them.
    TOTAL_JDXI_CHANNELS = 4

    TOTAL_CHANNELS = 16

    @classmethod
    def from_value(cls, channel: int) -> "Channel":
        """
        Convert 1-based digital channel to 0-based Channel enum.

        :param channel: Display channel number (1-16)
        :return: Channel enum value
        :raises ValueError: If channel is not 1-16
        """
        if not 1 <= channel <= 16:
            raise ValueError(f"Channel must be 1-16, got {channel}")
        return cls(channel - 1)

    def to_display(self) -> int:
        """
        Convert to 1-based digital channel number.

        :return: Display channel number (1-16)
        """
        return self.display_value(self.value)

    @staticmethod
    def display_value(value: int) -> int:
        return value + 1

    @classmethod
    def all(cls) -> list["Channel"]:
        """
        Get the 16 real MIDI channels, CH1 to CH16.

        Note this is not ``list(cls)``: the enum also carries the deprecated
        ``TOTAL_CHANNELS`` count member, so ``list(cls)`` yields 17 entries whose
        last one is the illegal channel value 16.

        :return: The 16 channels in order
        """
        return [cls(value) for value in range(TOTAL_CHANNELS)]

    @classmethod
    def all_channels(cls) -> list[int]:
        """
        Get the 16 real MIDI channel numbers as plain ints, 0 to 15.

        :return: The 16 channel values in order
        """
        return [channel.value for channel in cls.all()]
