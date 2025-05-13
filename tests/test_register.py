"""Test the Register class."""

import pytest

from src.wg750xxx.modbus2.register import Register
from src.wg750xxx.modbus2.types import Endianness


@pytest.fixture
def sample_buffer() -> memoryview:
    """Fixture providing a sample memoryview buffer with 4 words: 0x1234, 0xABCD, 0x0001, 0xFFFF."""
    return memoryview(bytes([0x12, 0x34, 0xAB, 0xCD, 0x00, 0x01, 0xFF, 0xFF]))


def test_len(sample_buffer: memoryview) -> None:
    """Test that Register length matches the number of 16-bit words in the buffer."""
    reg = Register(sample_buffer)
    assert len(reg) == 4


def test_slice(sample_buffer: memoryview) -> None:
    """Test slicing a Register returns a sub-register with correct values and length."""
    reg = Register(sample_buffer)
    sub = reg[1:3]
    assert len(sub) == 2
    assert sub.as_ints() == [0xABCD, 0x0001]


def test_stride_property(sample_buffer: memoryview) -> None:
    """Test setting and getting the stride property of Register."""
    reg = Register(sample_buffer)
    reg.stride = 8
    assert reg.stride == 8


def test_as_bytes_big_endian(sample_buffer: memoryview) -> None:
    """Test as_bytes() returns the correct byte list for big endian."""
    reg = Register(sample_buffer, endianness=Endianness.BIG)
    assert reg.as_bytes() == [0x12, 0x34, 0xAB, 0xCD, 0x00, 0x01, 0xFF, 0xFF]


def test_as_bytes_little_endian(sample_buffer: memoryview) -> None:
    """Test as_bytes() returns the correct byte list for little endian."""
    reg = Register(sample_buffer, endianness=Endianness.LITTLE)
    assert reg.as_bytes() == [0x34, 0x12, 0xCD, 0xAB, 0x01, 0x00, 0xFF, 0xFF]


def test_as_bits(sample_buffer: memoryview) -> None:
    """Test as_bits() returns a list of 64 boolean values representing the bits in the buffer."""
    reg = Register(sample_buffer)
    bits = reg.as_bits()
    assert isinstance(bits, list)
    assert all(isinstance(b, bool) for b in bits)
    assert len(bits) == 64


def test_as_ints(sample_buffer: memoryview) -> None:
    """Test as_ints() returns the correct list of 16-bit integers from the buffer."""
    reg = Register(sample_buffer)
    assert reg.as_ints() == [0x1234, 0xABCD, 0x0001, 0xFFFF]


def test_as_int(sample_buffer: memoryview) -> None:
    """Test as_int() returns the correct integer representation of the buffer."""
    reg = Register(sample_buffer)
    assert reg.as_int() == int.from_bytes(sample_buffer, "big")


def test_copy(sample_buffer: memoryview) -> None:
    """Test that copy() returns a new Register with the same byte content but a different object."""
    reg = Register(sample_buffer)
    reg2 = reg.copy()
    assert reg2.as_bytes() == reg.as_bytes()
    assert reg2 is not reg
