"""Module for representing a DALI control byte.

This module defines the ControlByte class for manipulating and interpreting DALI control bytes, including bitwise accessors for protocol flags.
"""

from wg750xxx.modbus.registers import Words


class ControlByte:
    """Class for representing a DALI control byte.

    Provides bitwise access to DALI protocol control flags (TR, RA, IR) and conversion to Modbus register format.
    """

    def __init__(self) -> None:
        """Initialize the control byte."""
        self._value: int = 0

    @property
    def value(self) -> int:
        """Get the integer value of the control byte.

        Returns:
            int: The current value of the control byte.

        """
        return self._value

    @value.setter
    def value(self, value: int) -> None:
        """Set the integer value of the control byte.

        Args:
            value (int): The new value to set.

        """
        self._value = value

    @property
    def transmit_request(self) -> bool:
        """Get the Transmit Request (TR) flag.

        Returns:
            bool: True if transmit request is set, False otherwise.

        """
        return bool(self._value & 0b00000001)

    @transmit_request.setter
    def transmit_request(self, value: bool) -> None:
        """Set the Transmit Request (TR) flag.

        Args:
            value (bool): The new value for the TR flag.

        """
        self._value = (self._value & ~0b00000001) | (value << 0)

    @property
    def receive_accept(self) -> bool:
        """Get the Receive Accept (RA) flag.

        Returns:
            bool: True if receive accept is set, False otherwise.

        """
        return bool(self._value & 0b00000010)

    @receive_accept.setter
    def receive_accept(self, value: bool) -> None:
        """Set the Receive Accept (RA) flag.

        Args:
            value (bool): The new value for the RA flag.

        """
        self._value = (self._value & ~0b00000010) | (value << 1)

    @property
    def init_request(self) -> bool:
        """Get the Init Request (IR) flag.

        Returns:
            bool: True if init request is set, False otherwise.

        """
        return bool(self._value & 0b00000100)

    @init_request.setter
    def init_request(self, value: bool) -> None:
        """Set the Init Request (IR) flag.

        Args:
            value (bool): The new value for the IR flag.

        """
        self._value = (self._value & ~0b00000100) | (value << 2)

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register for Modbus communication.

        Returns:
            Words: The register representation of the control byte.

        """
        return Words([self.value, 0, 0])

    def __str__(self) -> str:
        """Get a string representation of the control byte as a binary string.

        Returns:
            str: The binary string representation.

        """
        return f"{self._value:08b}"

    def __repr__(self) -> str:
        """Get a detailed string representation of the control byte.

        Returns:
            str: The binary string representation.

        """
        return f"{self._value:08b}"
