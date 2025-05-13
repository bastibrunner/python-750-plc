"""Test the ModbusConnection class."""

from collections.abc import Generator
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.wg750xxx.modbus2.connection import ModbusConnection
from src.wg750xxx.modbus2.types import ChannelType

pytestmark = pytest.mark.asyncio


@pytest.fixture
def size_map() -> dict[ChannelType, int]:
    """Fixture providing a mapping from ChannelType to register size."""
    return {ChannelType.HOLDING_REGISTER: 2}


@pytest.fixture
def mock_client() -> Generator[Any, None, None]:
    """Fixture that patches AsyncModbusTcpClient and provides a mock client."""
    # Patch AsyncModbusTcpClient
    with patch("src.wg750xxx.modbus2.connection.AsyncModbusTcpClient") as mock:
        instance = mock.return_value

        async def async_true() -> bool:
            return True

        async def async_read_holding_registers(*args, **kwargs):
            return MagicMock(registers=[0x1234, 0x5678])

        async def async_write_registers(*args, **kwargs):
            return MagicMock()

        instance.connect.side_effect = async_true
        instance.read_holding_registers.side_effect = async_read_holding_registers
        instance.write_registers.side_effect = async_write_registers
        yield mock


@pytest.fixture
def connection(mock_client: Any, size_map: dict[ChannelType, int]) -> ModbusConnection:
    """Fixture that provides a ModbusConnection instance with mocked client and size map."""
    return ModbusConnection("localhost", 502, size_map)


async def test_connect(connection: ModbusConnection) -> None:
    """Test that connect() does not raise an exception."""
    await connection.connect()
    # Should not raise


async def test_poll_channel_updates_buffer(connection: ModbusConnection) -> None:
    """Test that polling a channel updates the register buffer correctly."""
    await connection.connect()
    await connection._poll_channel(ChannelType.HOLDING_REGISTER)
    reg = connection._buffer.get_register(ChannelType.HOLDING_REGISTER)
    assert reg.as_ints() == [0x1234, 0x5678]


async def test_read_with_stale_buffer(connection: ModbusConnection) -> None:
    """Test that reading with a stale buffer refreshes the register values."""
    await connection.connect()
    # Simulate old update
    connection._last_update[ChannelType.HOLDING_REGISTER] = 0
    await connection.read(ChannelType.HOLDING_REGISTER, max_age=0.01)
    reg = connection._buffer.get_register(ChannelType.HOLDING_REGISTER)
    assert reg.as_ints() == [0x1234, 0x5678]


async def test_write(connection: ModbusConnection) -> None:
    """Test that write() calls write_registers on the client with correct arguments."""
    await connection.connect()
    await connection.write(ChannelType.HOLDING_REGISTER, [0x1111, 0x2222])
    # Should call write_registers on the client
    client = connection._client
    client.write_registers.assert_called_with(0, [0x1111, 0x2222])


async def test_callback_notification(connection: ModbusConnection) -> None:
    """Test that registered callbacks are called when the channel is polled and updated."""
    await connection.connect()
    called: list[tuple[Any, Any]] = []

    def cb(new: Any, old: Any) -> None:
        called.append((new, old))

    connection.register_callback(ChannelType.HOLDING_REGISTER, cb)
    await connection._poll_channel(ChannelType.HOLDING_REGISTER)
    assert called
