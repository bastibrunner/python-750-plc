"""Implementation of Register."""

from typing import Self

import numpy as np

from wg750xxx.modbus.Words import Words


class Register(Words):
    """Represents a Modbus register with an address, extending the Words class.

    Args:
        address (int): The Modbus address for the register.
        *args, **kwargs: Arguments passed to the Words constructor.

    Attributes:
        address (int): The Modbus address for the register.

    """

    def __init__(self, address: int, *args, **kwargs) -> None:
        """Initialize a Register instance.

        Args:
            address (int): The Modbus address for the register.
            *args: Additional positional arguments passed to the Words constructor.
            **kwargs: Additional keyword arguments passed to the Words constructor.

        """
        self.address: int = address
        super().__init__(*args, **kwargs)

    def __getitem__(self, index: slice | int) -> Self:
        """Get the word or slice at the specified index, returning a Register instance.

        Args:
            index (int | slice): Index or slice.

        Returns:
            Self: Register instance for the slice or word.

        """
        if isinstance(index, slice):
            address = self.address + index.start
            return self.__class__(address, self._words[index])
        if isinstance(index, int):
            address = self.address + index
            return self.__class__(address, np.array([self._words[index]], dtype=np.uint16))
        raise TypeError(f'Invalid index type: {type(index)}')

    def __str__(self) -> str:
        """Return a string representation of the register, including address and value.

        Returns:
            str: String representation.

        """
        if self.width > 0:
            return f'Address: 0x{self.address:04X}, Value: 0x{self.to_hex()}'
        return f'Address: 0x{self.address:04X}, Value: N/A'

    def __repr__(self) -> str:
        """Return a string representation of the register, including address and value.

        Returns:
            str: String representation.

        """
        return f'0x{self.address:04X}:{self.to_hex()}'

    def __eq__(self, other) -> bool:
        """Check if this register is equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if equal, False otherwise.

        """
        return self.address == other.address and self._words == other.value

    def __ne__(self, other) -> bool:
        """Check if this register is not equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if not equal, False otherwise.

        """
        return not self.__eq__(other)

    def __hash__(self) -> int:
        """Return the hash of the register.

        Returns:
            int: Hash value.

        """
        return hash(self.address) ^ hash(self._words)
