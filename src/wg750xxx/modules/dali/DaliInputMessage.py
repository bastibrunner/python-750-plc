"""Implementation of DaliInputMessage."""

from wg750xxx.modbus.Words import Words
from wg750xxx.modules.dali.StatusByte import StatusByte


class DaliInputMessage:
    """Represents a DALI input message received from the DALI bus.

    Provides access to DALI response, address, message bytes, and status byte, and supports conversion to and from Modbus register format.

    Args:
        register (Words): The Modbus register data representing the DALI message.

    Attributes:
        dali_response (int): The DALI response value.
        dali_address (int): The DALI address.
        message_3 (int): Message byte 3.
        message_2 (int): Message byte 2.
        message_1 (int): Message byte 1.
        status_byte (StatusByte): The DALI status byte.
        register (Words): The Modbus register representation.

    """

    def __init__(self, register: Words) -> None:
        """Initialize the DALI input message.

        Args:
            register (Words): The Modbus register data representing the DALI message.

        """
        self.dali_response: int = 0
        self.dali_address: int = 0
        self.message_3: int = 0
        self.message_2: int = 0
        self.message_1: int = 0
        self.status_byte: StatusByte = StatusByte()
        self.register: Words = register

    def __eq__(self, other: object) -> bool:
        """Check if the DALI message is equal to another object.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if the messages are equal, False otherwise.

        """
        if isinstance(other, DaliInputMessage):
            return self.__dict__ == other.__dict__
        return False

    def __repr__(self) -> str:
        """Return a string representation of the DALI input message.

        Returns:
            str: The string representation.

        """
        return f'{self.__class__.__name__} object at {hex(id(self))}: {self.__dict__}'

    def __str__(self) -> str:
        """Return a string representation of the DALI input message.

        Returns:
            str: The string representation.

        """
        return f'{self.__dict__}'

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register.

        Returns:
            Words: The register representation of the DALI message.

        """
        return Words([self.dali_response << 8 | self.status_byte.value, self.dali_address | self.message_3 << 8, self.message_2 | self.message_1 << 8])

    @register.setter
    def register(self, words: Words) -> None:
        """Set the DALI message from a 6-byte register value.

        Args:
            words (Words): The register value to set.

        """
        self.status_byte.value = words.value[0] & 255
        self.dali_response = words.value[0] >> 8
        self.dali_address = words.value[1] & 255
        self.message_3 = words.value[1] >> 8
        self.message_2 = words.value[2] & 255
        self.message_1 = words.value[2] >> 8
