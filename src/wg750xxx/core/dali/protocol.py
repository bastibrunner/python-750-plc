"""Commands of the DALI master 750-641 and their encoding.

Process image in both directions (high byte, low byte): word 0: D0, control or status byte;
word 1: D2, D1; word 2: D4, D3. The numbers are those of the manual, version 1.2.0.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Self

LAMPS = 64
GROUPS = 16
SCENES = 16
MAX_LEVEL = 254
# Means "no change" as brightness, "not part of the scene" or "unknown"
MASK = 255


@dataclass(frozen=True)
class Address:
    """Address byte without the selection bit."""

    byte: int

    @classmethod
    def lamp(cls, number: int) -> Self:
        """Address a single lamp."""
        _check_range('Lamp', number, LAMPS)
        return cls(number << 1)

    @classmethod
    def group(cls, number: int) -> Self:
        """Address all lamps of a group."""
        _check_range('Group', number, GROUPS)
        return cls(0x80 | number << 1)

    @property
    def is_lamp(self) -> bool:
        """Whether this is the address of a single lamp."""
        return self.byte < 0x80


BROADCAST = Address(0xFE)


class Command(IntEnum):
    """Standard commands. Those for scenes and groups are the first of 16."""

    OFF = 0
    UP = 1
    DOWN = 2
    STEP_UP = 3
    STEP_DOWN = 4
    RECALL_MAX_LEVEL = 5
    RECALL_MIN_LEVEL = 6
    STEP_DOWN_AND_OFF = 7
    ON_AND_STEP_UP = 8
    GO_TO_SCENE = 16
    # Configuration, only accepted if sent twice within 100 ms. DTR is the data transfer
    # register, whose content is stored.
    RESET = 32
    STORE_ACTUAL_LEVEL_IN_DTR = 33
    STORE_DTR_AS_MAX_LEVEL = 42
    STORE_DTR_AS_MIN_LEVEL = 43
    STORE_DTR_AS_SYSTEM_FAILURE_LEVEL = 44
    STORE_DTR_AS_POWER_ON_LEVEL = 45
    STORE_DTR_AS_FADE_TIME = 46
    STORE_DTR_AS_FADE_RATE = 47
    STORE_DTR_AS_SCENE = 64
    REMOVE_FROM_SCENE = 80
    ADD_TO_GROUP = 96
    REMOVE_FROM_GROUP = 112
    STORE_DTR_AS_SHORT_ADDRESS = 128
    # Queries
    QUERY_STATUS = 144
    QUERY_BALLAST = 145
    QUERY_LAMP_FAILURE = 146
    QUERY_LAMP_POWER_ON = 147
    QUERY_LIMIT_ERROR = 148
    QUERY_RESET_STATE = 149
    QUERY_MISSING_SHORT_ADDRESS = 150
    QUERY_VERSION = 151
    QUERY_DTR = 152
    QUERY_DEVICE_TYPE = 153
    QUERY_PHYSICAL_MIN_LEVEL = 154
    QUERY_POWER_FAILURE = 155
    QUERY_ACTUAL_LEVEL = 160
    QUERY_MAX_LEVEL = 161
    QUERY_MIN_LEVEL = 162
    QUERY_POWER_ON_LEVEL = 163
    QUERY_SYSTEM_FAILURE_LEVEL = 164
    QUERY_FADE = 165
    QUERY_SCENE_LEVEL = 176
    QUERY_GROUPS_0_7 = 192
    QUERY_GROUPS_8_15 = 193
    QUERY_RANDOM_ADDRESS_HIGH = 194
    QUERY_RANDOM_ADDRESS_MIDDLE = 195
    QUERY_RANDOM_ADDRESS_LOW = 196


class Macro(IntEnum):
    """Extended commands, which the module executes on its own."""

    STORE = 0x01
    ASSIGN_ADDRESSES = 0x02
    DELETE_ADDRESS = 0x03
    REPLACE_ADDRESS = 0x04
    BLINK = 0x05
    QUERY_PRESENT_0_31 = 0x06
    QUERY_PRESENT_32_63 = 0x07
    QUERY_BALLAST_FAILURE_0_31 = 0x08
    QUERY_BALLAST_FAILURE_32_63 = 0x09
    QUERY_LAMP_FAILURE_0_31 = 0x0A
    QUERY_LAMP_FAILURE_32_63 = 0x0B
    QUERY_LAMP_ON_0_31 = 0x0C
    QUERY_LAMP_ON_32_63 = 0x0D
    SET_MODE = 0x0E
    RESET = 0x0F
    STORE_ACTUAL_LEVEL_AS_SCENE = 0x10
    SET_POLLING_PERIOD = 0x11
    DEVICE_TYPE_COMMAND = 0x12
    QUERY_LEVEL_56_59 = 0x13
    QUERY_LEVEL_60_63 = 0x14
    SET_LEVEL_POLLING = 0x15
    QUERY_LEVEL_POLLING = 0x16
    QUERY_VERSION = 0x17
    FAST_POLL = 0x24


# Commands with a number from 0 to 15 added to the code
_NUMBERED = {
    Command.GO_TO_SCENE,
    Command.STORE_DTR_AS_SCENE,
    Command.REMOVE_FROM_SCENE,
    Command.ADD_TO_GROUP,
    Command.REMOVE_FROM_GROUP,
    Command.QUERY_SCENE_LEVEL,
}
# Commands that set the brightness regardless of the brightness before; not GO_TO_SCENE,
# because lamps outside the scene keep theirs
_ABSOLUTE = {Command.OFF, Command.RECALL_MAX_LEVEL, Command.RECALL_MIN_LEVEL}
_MACROS_WITH_ANSWER = {
    Macro.REPLACE_ADDRESS,
    Macro.QUERY_PRESENT_0_31,
    Macro.QUERY_PRESENT_32_63,
    Macro.QUERY_BALLAST_FAILURE_0_31,
    Macro.QUERY_BALLAST_FAILURE_32_63,
    Macro.QUERY_LAMP_FAILURE_0_31,
    Macro.QUERY_LAMP_FAILURE_32_63,
    Macro.QUERY_LAMP_ON_0_31,
    Macro.QUERY_LAMP_ON_32_63,
    Macro.QUERY_LEVEL_56_59,
    Macro.QUERY_LEVEL_60_63,
    Macro.QUERY_LEVEL_POLLING,
    Macro.QUERY_VERSION,
}


@dataclass(frozen=True)
class Request:
    """Something to be sent to the module; created by level(), command() and macro()."""

    data: tuple[int, int, int, int, int]
    # Seconds until the module must have confirmed the execution
    timeout: float = 1.0
    has_answer: bool = False
    twice: bool = False
    # Lamps whose brightness is set regardless of the brightness before
    sets_level_of: Address | None = None

    def words(self, control: int) -> list[int]:
        """Return the output words."""
        d0, d1, d2, d3, d4 = self.data
        return [d0 << 8 | control, d2 << 8 | d1, d4 << 8 | d3]

    @property
    def is_macro(self) -> bool:
        """Whether the module executes the request on its own."""
        return self.data[4] != 0

    def is_answered_by(self, answer: 'Answer') -> bool:
        """Whether a message is the answer of a lamp, which contains the address."""
        return self.has_answer and not self.is_macro and answer.address == self.data[1]


@dataclass(frozen=True)
class Answer:
    """Message from the module."""

    value: int
    address: int
    messages: tuple[int, int, int]

    @classmethod
    def from_words(cls, words: Sequence[int]) -> Self:
        """Interpret the input words."""
        return cls(words[0] >> 8, words[1] & 0xFF, (words[1] >> 8, words[2] & 0xFF, words[2] >> 8))

    @property
    def values(self) -> tuple[int, int, int, int]:
        """All four data bytes, as used by the macros."""
        return (self.value, *self.messages)

    @property
    def bits(self) -> list[int]:
        """Numbers of the bits set in all four bytes, for the queries of 32 lamps."""
        return [8 * index + bit for index, value in enumerate(self.values) for bit in range(8) if value >> bit & 1]


def level(address: Address, value: int) -> Request:
    """Set the brightness."""
    _check_range('Level', value, MAX_LEVEL + 1)
    return Request((value, address.byte, 0, 0, 0), sets_level_of=address)


def command(address: Address, code: Command, number: int | None = None) -> Request:
    """Create a standard command; number is the scene or group, if the command needs one."""
    if (number is not None) != (code in _NUMBERED):
        raise ValueError(f'{code.name} {'needs' if number is None else 'does not take'} a number')
    _check_range('Number', number or 0, 16)
    return Request(
        (code + (number or 0), address.byte | 1, 0, 0, 0),
        has_answer=code >= Command.QUERY_STATUS,
        twice=Command.RESET <= code <= Command.STORE_DTR_AS_SHORT_ADDRESS,
        sets_level_of=address if code in _ABSOLUTE else None,
    )


def macro(code: Macro, address: Address | None = None, *, parameter_1: int = 0, parameter_2: int = 0, timeout: float = 5.0) -> Request:
    """Create an extended command. Nothing else can be sent until the module has finished it."""
    _check_range('Parameter 1', parameter_1, 256)
    _check_range('Parameter 2', parameter_2, 256)
    address_byte = 0 if address is None else address.byte | 1
    return Request((0, address_byte, parameter_2, parameter_1, code), timeout=timeout, has_answer=code in _MACROS_WITH_ANSWER)


def _check_range(name: str, value: int, limit: int) -> None:
    """Raise a ValueError unless 0 <= value < limit."""
    if not 0 <= value < limit:
        raise ValueError(f'{name} must be between 0 and {limit - 1}, got {value}')
