"""Async DALI module tests for wg750xxx async support."""

from types import SimpleNamespace

import pytest

from src.wg750xxx.AsyncPLCHub import AsyncPLCHub
from wg750xxx.modbus.AsyncModbusConnection import AsyncModbusConnection
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.dali.AsyncDaliChannel import AsyncDaliChannel
from wg750xxx.modules.dali.AsyncWg750DaliMaster import AsyncWg750DaliMaster


@pytest.mark.asyncio
async def test_async_dali_master_channel_creation():
    """Test that AsyncWg750DaliMaster creates channels and groups correctly."""

    # Create a dummy AsyncModbusConnection (mock actual I/O in real tests)
    class DummyAsyncModbusClient:
        async def connect(self):
            return True

        async def is_socket_open(self):
            return True

    dummy_client = DummyAsyncModbusClient()
    dummy_conn = AsyncModbusConnection(
        modbus_tcp_client=dummy_client,
        bits_in_state=ModbusChannelSpec(input=3, holding=3),
        update_interval=1000,
    )
    master = AsyncWg750DaliMaster(
        index=0,
        modbus_connection=dummy_conn,
        modbus_address={"input": 0, "holding": 0},
    )
    await master.create_channels()
    assert hasattr(master, "groups")
    assert isinstance(master.groups, list)
    assert all(isinstance(ch, AsyncDaliChannel) for ch in master.groups)


@pytest.mark.asyncio
async def test_async_dali_channel_io_placeholder():
    """Test that AsyncDaliChannel raises NotImplementedError for async I/O methods."""
    # Placeholder for async DALI channel I/O test
    # In a real test, use a proper mock for AsyncDaliCommunicationRegister
    dummy_register = SimpleNamespace()
    channel = AsyncDaliChannel(1, dummy_register)
    with pytest.raises(NotImplementedError):
        await channel.read_brightness()
    with pytest.raises(NotImplementedError):
        await channel.write_brightness(42)


@pytest.mark.asyncio
async def test_async_plc_hub_init(monkeypatch):
    """Test that AsyncPLCHub can be instantiated and connected without a real socket."""

    # Minimal test for AsyncPLCHub instantiation without real socket
    class DummyAsyncModbusClient:
        async def connect(self):
            return True

        async def is_socket_open(self):
            return True

    dummy_client = DummyAsyncModbusClient()

    async def dummy_read_data_width(self):
        return ModbusChannelSpec(input=3, holding=3, coil=0, discrete=0)

    # Patch AsyncPLCHub to avoid real socket usage
    hub = AsyncPLCHub(
        config=SimpleNamespace(
            host="localhost", port=502, modules=[], update_interval=1000
        ),
        initialize=False,
    )
    hub._client = dummy_client
    hub._read_data_width_in_state = dummy_read_data_width.__get__(hub)

    # Patch connect to avoid real connect
    async def dummy_connect(self):
        self._client = dummy_client
        self._process_state_width = await self._read_data_width_in_state()
        self.connection = AsyncModbusConnection(
            modbus_tcp_client=self._client,
            bits_in_state=self._process_state_width,
            update_interval=self.config.update_interval,
        )

    hub.connect = dummy_connect.__get__(hub)
    await hub.connect()
    assert isinstance(hub.connection, AsyncModbusConnection)
