"""Implementation of Bits."""

from collections.abc import Iterator
from types import EllipsisType
from typing import Any, Self, overload

import numpy as np

from wg750xxx.modbus.RegisterProtocol import Endianness, RegisterProtocol
from wg750xxx.modbus.Words import Words


class Bits(RegisterProtocol):
    """Represents a Modbus bit register of arbitrary length.

    Args:
        bits (list[bool] | bool | Bits | int | np.ndarray | None): Initial value for the bit register.
        size (int): Desired size of the register. Pads or truncates as needed.

    Attributes:
        width (int): Number of bits in the register.

    """

    def __init__(self, bits: list[bool] | bool | Self | int | np.ndarray[tuple[int, ...], np.dtype[np.bool_]] | None=None, size: int=0, bitorder: Endianness = 'big', byteorder: Endianness = 'big', wordorder: Endianness = 'big') -> None:
        """Initialize a Bits register.

        Args:
            bits (list[bool] | bool | Bits | int | np.ndarray | None): Initial value for the bit register.
            size (int): Desired size of the register. Pads or truncates as needed.
            bitorder (Endianness): Bit order for conversion.
            byteorder (Endianness): Byte order for conversion.
            wordorder (Endianness): Word order for conversion.

        """
        self._bitorder: Endianness = bitorder
        self._byteorder: Endianness = byteorder
        self._wordorder: Endianness = wordorder

        if bits is None:
            self._bits = np.array([], dtype=bool)
        elif isinstance(bits, np.ndarray):
            self._bits = bits
        elif isinstance(bits, Bits):
            self._bits = bits.value
        elif isinstance(bits, int):
            self._bits = self._from_int(bits).value
        else:
            self._bits = np.array(bits, dtype=bool)
        if size == 0:
            size = self._bits.size
        if size > len(self._bits):
            self._bits = np.pad(self._bits, (0, size - len(self._bits)), mode='constant', constant_values=False)
        elif size < len(self._bits):
            self._bits = self._bits[:size]
        self.width: int = len(self._bits)

    def copy(self) -> Self:
        """Return a copy of the bit register.

        Returns:
            Self: A new Bits instance with the same value.

        """
        return self.__class__(self._bits.copy())

    def __str__(self) -> str:
        """Return a string representation of the bit register.

        Returns:
            str: String of bits.

        """
        return ''.join([f'{b}' for b in self._bits])

    def __repr__(self) -> str:
        """Return a string representation of the bit register (numpy array).

        Returns:
            str: Numpy array string.

        """
        return f'{self._bits}'

    def __int__(self) -> int:
        """Return the integer representation of the bit register.

        Returns:
            int: Integer value.

        """
        return self.to_int()

    def _from_int(self, value: int) -> Self:
        """Convert an integer to a Bits register of the same width.

        Args:
            value (int): Integer to convert.

        Returns:
            Self: Bits instance.

        """
        return self.__class__(np.array([int(b) for b in bin(value)[2:].zfill(len(self._bits))], dtype=bool))

    @property
    def value(self) -> np.ndarray[tuple[int, ...], np.dtype[np.bool_]]:
        """Get the content of the bit register.

        Returns:
            np.ndarray: Array of bools.

        """
        return self._bits

    @value.setter
    def value(self, bits: list[bool] | bool | Self | int | np.ndarray[tuple[int, ...], np.dtype[np.bool_]] | None) -> None:
        """Set the content of the bit register.

        Args:
            bits (list[bool] | bool | Bits | int | np.ndarray | None): Value to set.

        """
        if bits is None:
            self._bits = np.array([], dtype=bool)
        elif isinstance(bits, bool):
            self._bits = np.array([bits], dtype=bool)
        elif isinstance(bits, int):
            self._bits = self._from_int(bits).value
        elif isinstance(bits, np.ndarray):
            self._bits = bits
        elif isinstance(bits, Bits):
            self._bits = bits.value
        else:
            self._bits = np.array(bits, dtype=bool)

    @property
    def bitorder(self) -> Endianness:
        """The bit order of the register."""
        return self._bitorder

    @bitorder.setter
    def bitorder(self, v: Endianness) -> None:
        """Set the bit order of the register."""
        if v != self._bitorder:
            self._bits = np.flip(self._bits)
            self._bitorder = v

    @property
    def byteorder(self) -> Endianness:
        """The byte order of the register."""
        return self._byteorder

    @byteorder.setter
    def byteorder(self, v: Endianness) -> None:
        """Set the byte order of the register."""
        raise ValueError('Setting byteorder is not supported for Bits.')

    @property
    def wordorder(self) -> Endianness:
        """The word order of the register."""
        return self._wordorder

    @wordorder.setter
    def wordorder(self, v: Endianness) -> None:
        """Set the word order of the register."""
        raise ValueError('Setting wordorder is not supported for Bits.')

    def to_hex(self) -> str:
        """Return the bit register as a hexadecimal string.

        Returns:
            str: Hexadecimal string.

        """
        return ''.join([f'{b:04X}' for b in self._bits])

    def to_bin(self) -> str:
        """Return the bit register as a binary string.

        Returns:
            str: Binary string.

        """
        return ''.join([f'{b:016b}' for b in self._bits])

    def to_int(self, bitorder: Endianness = 'big') -> int:
        """Return the bit register as an integer.

        Args:
            bitorder (Literal["big", "little"]): Bit order for conversion.

        Returns:
            int: Integer value.

        """
        return self.to_bytes(bitorder=bitorder).to_int()

    def to_bits(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Return the bit register as a Bits register (self)."""
        if wordorder != self._wordorder or byteorder != self._byteorder:
            raise ValueError('Setting wordorder or byteorder is not supported for Bits.')
        if bitorder != self._bitorder:
            return self._to_bits(np.flip(self._bits).tolist())
        return self

    def to_bytes(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Return the bit register as a Bytes register.

        Args:
            wordorder (Literal["big", "little"]): Word order for conversion.
            byteorder (Literal["big", "little"]): Byte order for conversion.
            bitorder (Literal["big", "little"]): Bit order for conversion.

        Returns:
            Bytes: Bytes register.

        """
        if wordorder != self._wordorder:
            raise ValueError('Setting wordorder is not supported for Bits.')
        padding = (8 - len(self._bits) % 8) % 8
        padded_bits = np.pad(self._bits, (0, padding), mode='constant', constant_values=0)
        bytes_list = []
        for i in range(0, len(padded_bits), 8):
            byte = padded_bits[i:i + 8]
            bytes_list.append(sum((b << i for i, b in enumerate(byte))))
        if byteorder == 'big':
            bytes_list.reverse()
        return self._to_bytes(bytes_list)

    def to_words(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Return the bit register as a Words register.

        Args:
            wordorder (Literal["big", "little"]): Word order for conversion.
            byteorder (Literal["big", "little"]): Byte order for conversion.
            bitorder (Literal["big", "little"]): Bit order for conversion.

        Returns:
            Words: Words register.

        """
        if wordorder != self._wordorder:
            raise ValueError('Setting wordorder is not supported for Bits.')
        padding = (16 - len(self._bits) % 16) % 16
        padded_bits = np.pad(self._bits, (0, padding), mode='constant', constant_values=0)
        words_list = []
        for i in range(0, len(padded_bits), 16):
            word = padded_bits[i:i + 16]
            words_list.append(sum((b << i for i, b in enumerate(word))))
        if wordorder == 'big':
            words_list.reverse()
        return self._to_words(words_list)

    def to_string(self) -> str:
        """Return the bit register as a string (interpreted as characters).

        Returns:
            str: String representation.

        """
        return ''.join([f'{chr(b & 255)}{chr(b >> 8)}' for b in self._bits if b != 0]).rstrip('\x00')

    @overload
    def __getitem__(self, index: int) -> bool:
        ...

    @overload
    def __getitem__(self, index: slice) -> Self:
        ...

    def __getitem__(self, index: int | slice) -> bool | Self:
        """Get the bit or slice at the specified index.

        Args:
            index (int | slice): Index or slice.

        Returns:
            bool | Self: Bit value or Bits slice.

        """
        if isinstance(index, slice):
            return self.__class__(self._bits[index])
        return self._bits[index]

    def __setitem__(self, index: int | slice | EllipsisType, value: bool | list[bool] | Self) -> None:
        """Set the bit or slice at the specified index.

        Args:
            index (int | slice | EllipsisType): Index or slice.
            value (bool | list[bool] | Bits): Value to set.

        """
        if isinstance(index, EllipsisType):
            if isinstance(value, Bits):
                self._bits[...] = value.value
            else:
                self._bits[...] = np.array(value, dtype=bool)
        elif isinstance(value, Bits):
            self._bits[index] = value.value
        else:
            self._bits[index] = value

    def __len__(self) -> int:
        """Return the number of bits in the register.

        Returns:
            int: Number of bits.

        """
        return len(self._bits)

    def __iter__(self) -> Iterator[np.bool_]:
        """Return an iterator over the bits.

        Returns:
            Iterator[np.bool_]: Iterator over bits.

        """
        return iter(self._bits)

    def __next__(self):
        """Return the next bit in the iterator."""
        return next(self._bits)

    def __missing__(self, index: int):
        """Return the bit at the specified index (for missing keys)."""
        return self._bits[index]

    def __contains__(self, item) -> bool:
        """Check if the register contains the specified item.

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
        return np.array_equal(self._bits, other.value)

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
        return hash(self._bits)
