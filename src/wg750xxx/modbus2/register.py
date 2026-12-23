"""Register abstraction for Modbus channels (memoryview-backed)."""

from typing import Optional, Union

from .types import Endianness


class Register:
    """Represents a Modbus register or a view into a register buffer.

    Provides memoryview-backed, stride-aware, endianness-aware access and conversion.
    """

    def __init__(self, buffer: memoryview, offset: int = 0, length: Optional[int] = None, *, stride: int = 16, endianness: Endianness = Endianness.BIG) -> None:
        """Initialize the Register view."""
        self._buffer = buffer
        self._offset = offset
        self._length = length if length is not None else len(buffer) // 2
        self._stride = stride
        self.endianness = endianness

    def __len__(self) -> int:
        """Return the number of words in this register view."""
        return self._length

    def __getitem__(self, idx: Union[int, slice]) -> 'Register':
        """Return a new Register instance as a view into the buffer for the given index or slice.

        Args:
            idx: Index or slice (in words).

        Returns:
            Register: A new Register view.

        """
        if isinstance(idx, slice):
            start, stop, step = idx.indices(self._length)
            offset = self._offset + start
            length = stop - start
            return Register(self._buffer, offset, length, stride=self._stride, endianness=self.endianness)
        return Register(self._buffer, self._offset + idx, 1, stride=self._stride, endianness=self.endianness)

    @property
    def stride(self) -> int:
        """Return the stride (in bits) for this register view."""
        return self._stride

    @stride.setter
    def stride(self, value: int) -> None:
        """Set the stride (in bits) for this register view."""
        self._stride = value

    def as_bytes(self) -> list[int]:
        """Return the register content as a list of bytes.

        Each word (2 bytes) is split into two bytes, respecting endianness.
        """
        result: list[int] = []
        for i in range(self._length):
            word_bytes = self._buffer[(self._offset + i) * 2 : (self._offset + i + 1) * 2]
            if self.endianness == Endianness.BIG:
                result.extend(word_bytes)
            else:
                result.extend(reversed(word_bytes))
        return list(result)

    def as_bits(self) -> list[bool]:
        """Return the register content as a list of bits (bools), respecting endianness and stride."""
        bits = []
        for i in range(self._length):
            word_bytes = self._buffer[(self._offset + i) * 2 : (self._offset + i + 1) * 2]
            word = int.from_bytes(word_bytes, self.endianness.value)
            bits.extend([bool((word >> (15 - bit)) & 1) if self.endianness == Endianness.BIG else bool((word >> bit) & 1) for bit in range(16)])
        # Apply stride
        if self._stride != 16:
            bits = bits[::self._stride]
        return bits

    def as_ints(self) -> list[int]:
        """Return the register content as a list of integers (one per word), respecting endianness."""
        ints = []
        for i in range(self._length):
            word_bytes = self._buffer[(self._offset + i) * 2 : (self._offset + i + 1) * 2]
            ints.append(int.from_bytes(word_bytes, self.endianness.value))
        return ints

    def as_int(self) -> int:
        """Interpret the entire register as a single integer, respecting endianness."""
        data = self._buffer[self._offset * 2 : (self._offset + self._length) * 2]
        return int.from_bytes(data, self.endianness.value)

    def copy(self) -> 'Register':
        """Return a true copy of this register (not a view)."""
        return Register(memoryview(bytes(self._buffer[self._offset * 2 : (self._offset + self._length) * 2])), 0, self._length, stride=self._stride, endianness=self.endianness)
