"""Test the ModbusBuffer class."""

import pytest

from src.wg750xxx.modbus2.buffer import ModbusBuffer
from src.wg750xxx.modbus2.types import ChannelType, Endianness


def test_buffer_register_creation() -> None:
    """Test creation of ModbusBuffer registers with different channel types and sizes."""
    size_map = {ChannelType.HOLDING_REGISTER: 4, ChannelType.COIL: 2}
    buf = ModbusBuffer(size_map, endianness=Endianness.BIG)
    reg = buf.get_register(ChannelType.HOLDING_REGISTER)
    assert len(reg) == 4
    reg2 = buf.get_register(ChannelType.COIL)
    assert len(reg2) == 2


def test_buffer_update_and_view() -> None:
    """Test updating buffer data and viewing it as bytes."""
    size_map = {ChannelType.HOLDING_REGISTER: 2}
    buf = ModbusBuffer(size_map)
    data = bytes([0x01, 0x02, 0x03, 0x04])
    buf.update(ChannelType.HOLDING_REGISTER, data)
    reg = buf.get_register(ChannelType.HOLDING_REGISTER)
    assert reg.as_bytes() == [0x01, 0x02, 0x03, 0x04]


def test_buffer_update_wrong_size() -> None:
    """Test that updating buffer with wrong data size raises ValueError."""
    size_map = {ChannelType.HOLDING_REGISTER: 2}
    buf = ModbusBuffer(size_map)
    with pytest.raises(ValueError):
        buf.update(ChannelType.HOLDING_REGISTER, bytes([0x01, 0x02, 0x03]))


def test_as_dict() -> None:
    """Test that as_dict returns all channel types present in the buffer."""
    size_map = {ChannelType.HOLDING_REGISTER: 1, ChannelType.COIL: 1}
    buf = ModbusBuffer(size_map)
    d = buf.as_dict()
    assert ChannelType.HOLDING_REGISTER in d
    assert ChannelType.COIL in d
