"""Implementation of DigitalEvent."""

from enum import Enum


class DigitalEventChannelEvents(Enum):
    """Enumeration of digital events for event button channels.

    Events include double tap, long press, pressed, hold start, and hold end.
    """

    DOUBLE_TAP = 'double_tap'
    LONG_PRESS = 'long_press'
    PRESSED = 'pressed'
    HOLD_START = 'hold_start'
    HOLD_END = 'hold_end'
