"""DALI Status Byte.

This module defines the StatusByte class for interpreting and manipulating DALI status bytes, including error flag accessors and Modbus register conversion.
"""

from wg750xxx.modbus.registers import Words

from .exceptions import (
    DaliActorError,
    DaliBusError,
    DaliError,
    DaliFrameError,
    DaliGenError,
)


class StatusByte:
    """Class for representing a DALI status byte.

    Provides bitwise access to DALI protocol status flags and error detection, with conversion to and from Modbus register format.
    """

    def __init__(self) -> None:
        """Initialize the status byte."""
        self._value: int = 0

    @property
    def value(self) -> int:
        """Get the integer value of the status byte.

        Returns:
            int: The current value of the status byte.

        """
        return self._value

    @value.setter
    def value(self, value: int) -> None:
        """Set the integer value of the status byte.

        Args:
            value (int): The new value to set.

        """
        self._value = value

    @property
    def transmit_accept(self) -> bool:
        """Get the Transmit Accept (TA) flag.

        Returns:
            bool: True if transmit accept is set, False otherwise.

        """
        return bool(self._value & 0b00000001)

    @transmit_accept.setter
    def transmit_accept(self, value: bool) -> None:
        """Set the Transmit Accept (TA) flag.

        Args:
            value (bool): The new value for the TA flag.

        """
        self._value = (self._value & ~0b00000001) | (value << 0)

    @property
    def receive_request(self) -> bool:
        """Get the Receive Request (RR) flag.

        Returns:
            bool: True if receive request is set, False otherwise.

        """
        return bool(self._value & 0b00000010)

    @receive_request.setter
    def receive_request(self, value: bool) -> None:
        """Set the Receive Request (RR) flag.

        Args:
            value (bool): The new value for the RR flag.

        """
        self._value = (self._value & ~0b00000010) | (value << 1)

    @property
    def init_accept(self) -> bool:
        """Get the Init Accept (IA) flag.

        Returns:
            bool: True if init accept is set, False otherwise.

        """
        return bool(self._value & 0b00000100)

    @init_accept.setter
    def init_accept(self, value: bool) -> None:
        """Set the Init Accept (IA) flag.

        Args:
            value (bool): The new value for the IA flag.

        """
        self._value = (self._value & ~0b00000100) | (value << 2)

    @property
    def actor_error(self) -> bool:
        """Get the Actor Error (AE) flag.

        Returns:
            bool: True if actor error is set, False otherwise.

        Raises:
            DaliActorError: If the actor error flag is set.

        """
        error = bool(self._value & 0b00001000)
        if error:
            raise DaliActorError
        return error

    @actor_error.setter
    def actor_error(self, value: bool) -> None:
        """Set the Actor Error (AE) flag.

        Args:
            value (bool): The new value for the AE flag.

        """
        self._value = (self._value & ~0b00001000) | (value << 3)

    @property
    def frame_error(self) -> bool:
        """Get the Frame Error (FE) flag.

        Returns:
            bool: True if frame error is set, False otherwise.

        Raises:
            DaliFrameError: If the frame error flag is set.

        """
        error = bool(self._value & 0b00010000)
        if error:
            raise DaliFrameError
        return error

    @frame_error.setter
    def frame_error(self, value: bool) -> None:
        """Set the Frame Error (FE) flag.

        Args:
            value (bool): The new value for the FE flag.

        """
        self._value = (self._value & ~0b00010000) | (value << 4)

    @property
    def bus_error(self) -> bool:
        """Get the Bus Error (BE) flag.

        Returns:
            bool: True if bus error is set, False otherwise.

        Raises:
            DaliBusError: If the bus error flag is set.

        """
        error = bool(self._value & 0b00100000)
        if error:
            raise DaliBusError
        return error

    @bus_error.setter
    def bus_error(self, value: bool) -> None:
        """Set the Bus Error (BE) flag.

        Args:
            value (bool): The new value for the BE flag.

        """
        self._value = (self._value & ~0b00100000) | (value << 5)

    @property
    def gen_error(self) -> bool:
        """Get the General Error (GE) flag.

        Returns:
            bool: True if general error is set, False otherwise.

        Raises:
            DaliGenError: If the general error flag is set.

        """
        error = bool(self._value & 0b01000000)
        if error:
            raise DaliGenError
        return error

    @gen_error.setter
    def gen_error(self, value: bool) -> None:
        """Set the General Error (GE) flag.

        Args:
            value (bool): The new value for the GE flag.

        """
        self._value = (self._value & ~0b01000000) | (value << 6)

    @property
    def error(self) -> bool:
        """Check if any error flag (actor, frame, bus, general) is set.

        Returns:
            bool: True if any error flag is set, False otherwise.

        """
        return self.actor_error or self.frame_error or self.bus_error or self.gen_error

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register for Modbus communication.

        Returns:
            Words: The register representation of the status byte.

        """
        return Words([self.value, 0, 0])

    @register.setter
    def register(self, value: Words) -> None:
        """Set the status byte from a 6-byte register.

        Args:
            value (Words): The register value to set.

        Raises:
            DaliError: If any error flag is set after assignment.

        """
        self._value = value.value[0] & 0xFF
        if self.error:
            raise DaliError

    def __str__(self) -> str:
        """Get a string representation of the status byte as a binary string.

        Returns:
            str: The binary string representation.

        """
        return f"{self._value:08b}"

    def __repr__(self) -> str:
        """Get a detailed string representation of the status byte.

        Returns:
            str: The binary string representation.

        """
        return f"{self._value:08b}"
