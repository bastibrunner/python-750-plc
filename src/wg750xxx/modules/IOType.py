"""Implementation of IOType."""

from typing import NamedTuple


class IOType(NamedTuple):
    """IO type specification for a module channel.

    Attributes:
        digital (bool): True if the channel is digital.
        input (bool): True if the channel is an input.
        output (bool): True if the channel is an output.

    """

    digital: bool = False
    input: bool = False
    output: bool = False

    def __str__(self) -> str:
        """Get the string representation of the IO type.

        Returns:
            str: A string describing the IO type (e.g., 'DigitalInput', 'DigitalOutput').

        """
        d = 'Digital' if self.digital else ''
        i = 'Input' if self.input else ''
        o = 'Output' if self.output else ''
        return f'{d}{i}{o}'

    def __eq__(self, other: object) -> bool:
        """Check if the IO type is equal to another IOType instance.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if the IO types are equal, False otherwise.

        """
        if not isinstance(other, IOType):
            return False
        return self.digital == other.digital and self.input == other.input and (self.output == other.output)
