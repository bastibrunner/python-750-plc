"""Implementation of Words."""

from collections.abc import Iterator
from types import EllipsisType
from typing import Any, Literal, Self

import numpy as np

from .RegisterProtocol import Endianness, RegisterProtocol


class Words(RegisterProtocol):
    """Represents a Modbus word (16-bit) register of arbitrary length.

    Args:
        value (list[int] | np.ndarray | Words | int | None): Initial value for the word register.
        size (int): Desired size of the register. Pads or truncates as needed.

    Attributes:
        width (int): Number of words in the register.

    """

    def __init__(self, value: list[int] | np.ndarray[tuple[int, ...], np.dtype[np.uint16]] | Self | int | None=None, size: int=0, bitorder: Endianness='big', byteorder: Endianness='big', wordorder: Endianness='big') -> None:
        """Initialize a Words register.

        Args:
            value (list[int] | np.ndarray | Words | int | None): Initial value for the word register.
            size (int): Desired size of the register. Pads or truncates as needed.
            bitorder (Endianness): Bit order for conversion.
            byteorder (Endianness): Byte order for conversion.
            wordorder (Endianness): Word order for conversion.

        """
        self._bitorder: Endianness = bitorder
        self._byteorder: Endianness = byteorder
        self._wordorder: Endianness = wordorder
        if value is None:
            self._words = np.array([], dtype=np.uint16)
        elif isinstance(value, np.ndarray):
            self._words = value
        elif isinstance(value, Words):
            self._words = value.value
        elif isinstance(value, int):
            self._words = self.from_int(value)
        else:
            self._words = np.array(value, dtype=np.uint16)
        if size == 0:
            size = self._words.size
        if size > len(self._words):
            self._words = np.pad(self._words, (0, size - len(self._words)), mode='constant', constant_values=0)
        elif size < len(self._words):
            self._words = self._words[:size]
        self.width: int = len(self._words)

    @property
    def bitorder(self) -> Endianness:
        """The bit order of the register."""
        return self._bitorder

    @bitorder.setter
    def bitorder(self, v: Endianness) -> None:
        """Set the bit order of the register."""
        raise ValueError('Setting bitorder is not supported for Words.')

    @property
    def byteorder(self) -> Endianness:
        """The byte order of the register."""
        raise ValueError('Byteorder is not supported for Bits.')

    @byteorder.setter
    def byteorder(self, v: Endianness) -> None:
        """Set the byte order of the register."""
        raise ValueError('Setting byteorder is not supported for Words.')

    @property
    def wordorder(self) -> Endianness:
        """The word order of the register."""
        return self._wordorder

    @wordorder.setter
    def wordorder(self, v: Endianness) -> None:
        """Set the word order of the register."""
        if v != self._wordorder:
            self._words = np.flip(self._words)
            self._wordorder = v

    @staticmethod
    def from_int(value: int, byteorder: str='big') -> np.ndarray[tuple[int, ...], np.dtype[np.uint16]]:
        """Convert an integer to a Words register.

        Args:
            value (int): Integer to convert.
            byteorder (str): Byte order for conversion.

        Returns:
            np.ndarray: Array of uint16.

        """
        if value < 65536:
            return np.array([value], dtype=np.uint16)
        values = np.array([], dtype=np.uint16)
        if byteorder == 'big':
            while value > 0:
                values = np.insert(values, 0, value & 65535)
                value >>= 16
        else:
            while value > 0:
                values = np.append(values, value & 65535)
                value >>= 16
        return values

    def copy(self) -> Self:
        """Return a copy of the word register.

        Returns:
            Self: A new Words instance with the same value.

        """
        return self.__class__(self._words.copy())

    def __str__(self) -> str:
        """Return a string representation of the word register (hexadecimal).

        Returns:
            str: Hexadecimal string.

        """
        return self.to_hex()

    def __repr__(self) -> str:
        """Return a string representation of the word register (numpy array).

        Returns:
            str: Numpy array string.

        """
        return f'{self._words}'

    @property
    def value(self) -> np.ndarray[tuple[int, ...], np.dtype[np.uint16]]:
        """Get the content of the word register.

        Returns:
            np.ndarray: Array of uint16.

        """
        return self._words

    @value.setter
    def value(self, value: list[int] | np.ndarray[tuple[int, ...], np.dtype[np.uint16]] | Self | int | None) -> None:
        """Set the content of the word register.

        Args:
            value (list[int] | np.ndarray | Words | int | None): Value to set.

        """
        if value is None:
            self._words = np.array([], dtype=np.uint16)
        elif isinstance(value, np.ndarray):
            self._words[...] = value
        elif isinstance(value, Words):
            self._words[...] = value.value
        elif isinstance(value, int):
            self._words[...] = self.from_int(value)
        else:
            self._words[...] = np.array(value, dtype=np.uint16)

    def to_hex(self) -> str:
        """Return the word register as a hexadecimal string.

        Returns:
            str: Hexadecimal string.

        """
        return ''.join([f'{w:04X}' for w in self._words])

    def to_bin(self) -> str:
        """Return the word register as a binary string.

        Returns:
            str: Binary string.

        """
        return ''.join([f'{b:016b}' for b in self._words])

    def to_int(self, byteorder: Literal['little', 'big']='big') -> int:
        """Return the word register as an integer.

        Args:
            byteorder (Literal["little", "big"]): Byte order for conversion.

        Returns:
            int: Integer value.

        """
        return self.to_bytes(byteorder=byteorder).to_int(byteorder='little')

    def to_bits(self, wordorder: Endianness = 'big', byteorder: str='little', bitorder: Endianness = 'big') -> Any:
        """Return the word register as a Bits register.

        Args:
            wordorder (Endianness): Word order for conversion.
            byteorder (str): Byte order for conversion.
            bitorder (Endianness): Bit order for conversion.

        Returns:
            Bits: Bits register.

        """
        bit_list: list[bool] = []
        for word in self._words:
            bit_list.extend(bool(word >> i & 1) for i in range(15, -1, -1))
        return self._to_bits(bit_list)

    def to_bytes(self, wordorder: Endianness = 'big', byteorder: str='little', bitorder: Endianness = 'big') -> Any:
        """Convert the word register to a Bytes register.

        Args:
            byteorder (str): Byte order for conversion.
            bitorder (Endianness): Bit order for conversion.
            wordorder (Endianness): Word order for conversion.

        Returns:
            Bytes: Bytes register.

        """
        byte_list: list[int] = []
        if byteorder == 'big':
            words = np.flip(self._words)
        else:
            words = self._words
        for word in words:
            high_byte = word >> 8 & 255
            low_byte = word & 255
            if byteorder == 'big':
                byte_list.append(low_byte)
                byte_list.append(high_byte)
            else:
                byte_list.append(high_byte)
                byte_list.append(low_byte)
        return self._to_bytes(byte_list)

    def to_words(self, wordorder: Endianness = 'big', byteorder: Endianness ='little', bitorder: Endianness = 'big') -> Any:
        """Return the word register as a Words register (self or reordered).

        Args:
            wordorder (Endianness): Word order for conversion.
            byteorder (Endianness): Byte order for conversion.
            bitorder (Endianness): Bit order for conversion.

        Returns:
            Any: Words register.

        """
        if wordorder == 'big':
            return self._to_words(np.flip(self._words).tolist())
        return self.copy()

    def __int__(self) -> int:
        """Return the integer representation of the word register.

        Returns:
            int: Integer value.

        """
        return self.to_int()

    def to_string(self) -> str:
        """Return the word register as a string (interpreted as characters).

        Returns:
            str: String representation.

        """
        return ''.join([f'{chr(b & 255)}{chr(b >> 8)}' for b in self._words if b != 0]).rstrip('\x00')

    def __getitem__(self, index: slice | int) -> Self:
        """Get the word or slice at the specified index.

        Args:
            index (int | slice): Index or slice.

        Returns:
            Self: Words instance for the slice or word.

        """
        if isinstance(index, slice):
            return self.__class__(self._words[index])
        if isinstance(index, int):
            return self.__class__(np.array([self._words[index]], dtype=np.uint16))
        raise TypeError(f'Invalid index type: {type(index)}')

    def __setitem__(self, index: int | slice | EllipsisType, value: int | list[int] | Self) -> None:
        """Set the word or slice at the specified index.

        Args:
            index (int | slice | EllipsisType): Index or slice.
            value (int | list[int] | Words): Value to set.

        """
        if isinstance(index, EllipsisType):
            if isinstance(value, Words):
                self._words[...] = value.value
            else:
                self._words[...] = np.array(value, dtype=np.uint16)
        elif isinstance(value, Words):
            self._words[index] = value.value
        else:
            self._words[index] = value

    def __len__(self) -> int:
        """Return the number of words in the register.

        Returns:
            int: Number of words.

        """
        return len(self._words)

    def __iter__(self) -> Iterator[int]:
        """Return an iterator over the words.

        Returns:
            Iterator[int]: Iterator over words.

        """
        return iter(self._words)

    def __next__(self) -> int:
        """Return the next word in the iterator."""
        return int(next(iter(self._words)))

    def __missing__(self, index: int) -> int:
        """Get the word at a specific index."""
        return self._words[index]

    def __contains__(self, item) -> bool:
        """Check if the word register contains a specific item.

        Args:
            item: Item to check.

        Returns:
            bool: True if contained, False otherwise.

        """
        if isinstance(item, Words):
            return np.array_equal(item.value, self.value)
        return False

    def __eq__(self, other) -> bool:
        """Check if this register is equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if equal, False otherwise.

        """
        if not isinstance(other, Words):
            return False
        if self.width != other.width:
            return False
        return np.array_equal(self._words, other.value)

    def __ne__(self, other) -> bool:
        """Check if this register is not equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if not equal, False otherwise.

        """
        return not self.__eq__(other)

    def __hash__(self) -> int:
        """Return the hash of the word register.

        Returns:
            int: Hash value.

        """
        return hash(self._words)
