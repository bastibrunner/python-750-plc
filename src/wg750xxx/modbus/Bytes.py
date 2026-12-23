"""Implementation of Bytes."""

from collections.abc import Iterator
from types import EllipsisType
from typing import Any, Literal, Self, overload

import numpy as np

from wg750xxx.modbus.Bits import Bits
from wg750xxx.modbus.RegisterProtocol import Endianness, RegisterProtocol


class Bytes(RegisterProtocol):
    """Represents a Modbus byte (8-bit) register of arbitrary length.

    Args:
        value (list[int] | Bytes | np.ndarray | int | None): Initial value for the byte register.
        size (int): Desired size of the register. Pads or truncates as needed.

    Attributes:
        width (int): Number of bytes in the register.

    """

    def __init__(self, value: list[int] | Self | np.ndarray[tuple[int, ...], np.dtype[np.uint8]] | int | None=None, size: int=0, bitorder: Endianness = 'big', byteorder: Endianness = 'big', wordorder: Endianness = 'big') -> None:
        """Initialize a Bytes register.

        Args:
            value (list[int] | Bytes | np.ndarray | int | None): Initial value for the byte register.
            size (int): Desired size of the register. Pads or truncates as needed.
            bitorder (Endianness): Bit order for conversion.
            byteorder (Endianness): Byte order for conversion.
            wordorder (Endianness): Word order for conversion.

        """
        self._bitorder: Endianness = bitorder
        self._byteorder: Endianness = byteorder
        self._wordorder: Endianness = wordorder
        self._bytes: np.ndarray[tuple[int, ...], np.dtype[np.uint8]]
        if value is None:
            self._bytes = np.array([], dtype=np.uint8)
        elif isinstance(value, np.ndarray):
            self._bytes = value
        elif isinstance(value, Bytes):
            self._bytes = value.value
        elif isinstance(value, int):
            self._bytes = self.from_int(value).value
        else:
            self._bytes = np.array(value, dtype=np.uint8)
        if size == 0:
            size = self._bytes.size
        if size > self._bytes.size:
            self._bytes = np.pad(self._bytes, (0, size - self._bytes.size), mode='constant', constant_values=0)
        elif size < self._bytes.size:
            self._bytes = self._bytes[:size]
        self.width: int = self._bytes.size

    @property
    def bitorder(self) -> Endianness:
        """The bit order of the register."""
        return self._bitorder

    @bitorder.setter
    def bitorder(self, v: Endianness) -> None:
        """Set the bit order of the register."""
        if v != self._bitorder:
            self._bits = np.flip(self._bytes.tolist())
            self._bitorder = v

    @property
    def byteorder(self) -> Endianness:
        """The byte order of the register."""
        return self._byteorder

    @byteorder.setter
    def byteorder(self, v: Endianness) -> None:
        """Set the byte order of the register."""
        raise ValueError('Byteorder is not supported for Bits.')

    @property
    def wordorder(self) -> Endianness:
        """The word order of the register."""
        return self._wordorder

    @wordorder.setter
    def wordorder(self, v: Endianness) -> None:
        """Set the word order of the register."""
        raise ValueError('Wordorder is not supported for Bits.')


    @staticmethod
    def from_int(value: int, byteorder: str='little') -> 'Bytes':
        """Convert an integer to a Bytes register.

        Args:
            value (int): Integer to convert.
            byteorder (str): Byte order for conversion.

        Returns:
            Bytes: Bytes register.

        """
        if value < 256:
            return Bytes(np.array([value], dtype=np.uint8))
        values = np.array([], dtype=np.uint8)
        if byteorder == 'big':
            while value > 0:
                values = np.insert(values, 0, value & 255)
                value >>= 8
        else:
            while value > 0:
                values = np.append(values, value & 255)
                value >>= 8
        return Bytes(values)

    def __len__(self) -> int:
        """Return the number of bytes in the register.

        Returns:
            int: Number of bytes.

        """
        return self._bytes.size

    @property
    def value(self) -> np.ndarray[tuple[int, ...], np.dtype[np.uint8]]:
        """Get the content of the byte register.

        Returns:
            np.ndarray: Array of uint8.

        """
        return self._bytes

    @value.setter
    def value(self, value: list[int] | np.ndarray[tuple[int, ...], np.dtype[np.uint8]] | Self | int | None) -> None:
        """Set the content of the byte register.

        Args:
            value (list[int] | np.ndarray | Bytes | int | None): Value to set.

        """
        if value is None:
            self._bytes = np.array([], dtype=np.uint8)
        elif isinstance(value, np.ndarray):
            self._bytes[...] = value
        elif isinstance(value, Bytes):
            self._bytes[...] = value.value
        elif isinstance(value, int):
            bytes_obj = self.from_int(value)
            self._bytes[...] = bytes_obj.value
        else:
            self._bytes[...] = np.array(value, dtype=np.uint8)

    def __str__(self) -> str:
        """Return a string representation of the byte register (hexadecimal).

        Returns:
            str: Hexadecimal string.

        """
        return self.to_hex()

    def __repr__(self) -> str:
        """Return a string representation of the byte register (numpy array).

        Returns:
            str: Numpy array string.

        """
        return f'{self._bytes}'

    def copy(self) -> Self:
        """Return a copy of the byte register.

        Returns:
            Self: A new Bytes instance with the same value.

        """
        return self.__class__(self._bytes.copy())

    def to_hex(self) -> str:
        """Return the byte register as a hexadecimal string.

        Returns:
            str: Hexadecimal string.

        """
        return ''.join([f'{b:02X}' for b in self._bytes])

    def to_bin(self) -> str:
        """Return the byte register as a binary string.

        Returns:
            str: Binary string.

        """
        return ''.join([f'{b:08b}' for b in self._bytes])

    def to_int(self, byteorder: Literal['little', 'big']='little') -> int:
        """Return the byte register as an integer.

        Args:
            byteorder (Literal["little", "big"]): Byte order for conversion.

        Returns:
            int: Integer value.

        """
        return int.from_bytes(bytes(self._bytes.tolist()), byteorder=byteorder)

    def to_bits(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Bits:
        """Return the byte register as a Bits register.

        Args:
            wordorder (Endianness): Word order for conversion.
            byteorder (Endianness): Byte order for conversion.
            bitorder (Endianness): Bit order for conversion.

        Returns:
            Bits: Bits register.

        """
        bit_list = [bool(byte >> i & 1) for byte in self._bytes for i in range(7, -1, -1)]
        return self._to_bits(bit_list)

    def to_bytes(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Return the byte register as a Bytes register (self or reordered).

        Args:
            wordorder (Endianness): Word order for conversion.
            byteorder (Endianness): Byte order for conversion.
            bitorder (Endianness): Bit order for conversion.

        Returns:
            Bytes: Bytes register.

        """

        if byteorder == 'big':
            return Bytes(np.flip(self._bytes))
        return self.copy()

    def to_words(
        self,
        wordorder: Literal['big', 'little'] = 'big',
        byteorder: Literal['big', 'little'] = 'big',
        bitorder: Literal['big', 'little'] = 'big'
    ) -> Any:
        """Return the byte register as a Words register."""
        word_list = [self._bytes[i] << 8 | self._bytes[i + 1] for i in range(0, len(self._bytes), 2)]
        return self._to_words(word_list)

    def __int__(self) -> int:
        """Return the integer representation of the byte register.

        Returns:
            int: Integer value.

        """
        return self.to_int()

    def float(self) -> float:
        """Return the byte register as a float.

        Returns:
            float: Float value.

        """
        return float(self.to_int())

    def to_string(self) -> str:
        """Return the byte register as a string (interpreted as characters).

        Returns:
            str: String representation.

        """
        return ''.join([f'{chr(b & 255)}{chr(b >> 8)}' for b in self._bytes if b != 0]).rstrip('\x00')

    @overload
    def __getitem__(self, index: int) -> bool:
        ...

    @overload
    def __getitem__(self, index: slice) -> Self:
        ...

    def __getitem__(self, index: int | slice) -> bool | Self:
        """Get the byte or slice at the specified index.

        Args:
            index (int | slice): Index or slice.

        Returns:
            bool | Self: Byte value or Bytes slice.

        """
        if isinstance(index, slice):
            return self.__class__(self._bytes[index])
        if isinstance(index, int):
            return self.__class__(np.array([self._bytes[index]], dtype=np.uint8))
        raise TypeError(f'Invalid index type: {type(index)}')

    def __setitem__(self, index: int | slice | EllipsisType, value: int | list[int] | Self) -> None:
        """Set the byte or slice at the specified index.

        Args:
            index (int | slice | EllipsisType): Index or slice.
            value (int | list[int] | Bytes): Value to set.

        """
        if isinstance(index, EllipsisType):
            if isinstance(value, Bytes):
                self._bytes[...] = value.value
            else:
                self._bytes[...] = np.array(value, dtype=np.uint8)
        elif isinstance(value, Bytes):
            self._bytes[index] = value.value
        else:
            self._bytes[index] = value

    def __eq__(self, other) -> bool:
        """Check if this register is equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if equal, False otherwise.

        """
        if not isinstance(other, Bytes):
            return False
        if self.width != other.width:
            return False
        return np.array_equal(self._bytes, other.value)

    def __ne__(self, other) -> bool:
        """Check if this register is not equal to another.

        Args:
            other: Object to compare.

        Returns:
            bool: True if not equal, False otherwise.

        """
        return not self.__eq__(other)

    def __iter__(self) -> Iterator[int]:
        """Return an iterator over the bytes.

        Returns:
            Iterator[int]: Iterator over bytes.

        """
        return iter(self._bytes)

    def __next__(self) -> int:
        """Return the next byte in the iterator."""
        return int(next(iter(self._bytes)))

