"""Type definitions for Modbus module (endianness, channel types)."""

from enum import Enum, auto


class Endianness(Enum):
    """Enum representing byte order for register interpretation."""

    LITTLE = 'little'
    BIG = 'big'

class ChannelType(Enum):
    """Enum representing the type of Modbus channel/register."""

    COIL = auto()
    DISCRETE_INPUT = auto()
    INPUT_REGISTER = auto()
    HOLDING_REGISTER = auto()
