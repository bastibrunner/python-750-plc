"""Implementation of DaliOutputMessage."""

from wg750xxx.modbus.Words import Words
from wg750xxx.modules.dali.ControlByte import ControlByte
from wg750xxx.modules.dali.DaliInputMessage import DaliInputMessage


class DaliOutputMessage:
    """Represents a DALI output message to be sent to the DALI bus.

    Supports construction of command, parameter, and brightness messages, and conversion to Modbus register format.

    Args:
        dali_address (int): The DALI address.
        command_code (int | None): The command code.
        parameter_2 (int | None): Optional parameter 2.
        parameter_1 (int | None): Optional parameter 1.
        command_extension (int | None): Optional command extension.
        brightness (int | None): Optional brightness value.

    Raises:
        ValueError: If no valid command or brightness is provided, or if parameters are inconsistent.

    """

    def __init__(self, dali_address: int=0, command_code: int | None=None, parameter_2: int | None=None, parameter_1: int | None=None, command_extension: int | None=None, brightness: int | None=None) -> None:
        """Initialize the DALI output message.

        Args:
            dali_address (int): The DALI address.
            command_code (int | None): The command code.
            parameter_2 (int | None): Optional parameter 2.
            parameter_1 (int | None): Optional parameter 1.
            command_extension (int | None): Optional command extension.
            brightness (int | None): Optional brightness value.

        Raises:
            ValueError: If no valid command or brightness is provided, or if parameters are inconsistent.

        """
        if command_code is None and command_extension is None and (brightness is None):
            raise ValueError('One of command_code or command_extension or brightness must be provided')
        if command_extension is None and (parameter_1 is not None or parameter_2 is not None):
            raise ValueError('command_extension must be provided if parameter_1 or parameter_2 is provided')
        self.d0: int = command_code or brightness or 0
        self.d1: int = (dali_address << 1) + (brightness is None)
        self.d2: int = parameter_2 or 0
        self.d3: int = parameter_1 or 0
        self.d4: int = command_extension or 0
        self.control_byte: ControlByte = ControlByte()

    def __eq__(self, other: object) -> bool:
        """Check if the DALI output message is equal to another object.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if the messages are equal, False otherwise.

        """
        if isinstance(other, DaliInputMessage):
            return self.__dict__ == other.__dict__
        return False

    def __repr__(self) -> str:
        """Return a string representation of the DALI output message.

        Returns:
            str: The string representation.

        """
        return f'{self.__class__.__name__} object at {hex(id(self))}: {self.__dict__}'

    def __str__(self) -> str:
        """Return a string representation of the DALI output message.

        Returns:
            str: The string representation.

        """
        return f'{self.__dict__}'

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register for this output message.

        Returns:
            Words: The register representation of the DALI output message.

        """
        return Words([self.d0 << 8 | self.control_byte.value, self.d2 << 8 | self.d1, self.d4 << 8 | self.d3])
