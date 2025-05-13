"""Main entry point for Modbus communication (async)."""

import asyncio
import time
from typing import Any, Optional

from pymodbus.client import AsyncModbusTcpClient

from .buffer import ModbusBuffer
from .callbacks import CallbackRegistry
from .types import ChannelType, Endianness


class ModbusConnection:
    """Main entry point for Modbus communication.

    Manages the pymodbus async client, polling, buffer, and read/write logic.
    """

    def __init__(self, host: str, port: int, size_map: dict[ChannelType, int], poll_interval: float = 1.0, endianness: Endianness = Endianness.BIG) -> None:
        """Initialize the ModbusConnection.

        Args:
            host: Modbus device host.
            port: Modbus device port.
            size_map: Mapping of channel type to register count.
            poll_interval: Polling interval in seconds.
            endianness: Endianness for register interpretation.

        """
        self._host = host
        self._port = port
        self._poll_interval = poll_interval
        self._buffer = ModbusBuffer(size_map, endianness=endianness)
        self._client = AsyncModbusTcpClient(host, port=port)
        self._callbacks = CallbackRegistry()
        self._running = False
        self._last_update: dict[ChannelType, float] = dict.fromkeys(size_map, 0.0)

    async def connect(self) -> None:
        """Connect to the Modbus device."""
        await self._client.connect()

    async def start_polling(self) -> None:
        """Start continuous polling of the Modbus device to update the buffer."""
        self._running = True
        while self._running:
            await self._poll_all()
            await asyncio.sleep(self._poll_interval)

    async def _poll_all(self) -> None:
        """Poll all channels and update the buffer."""
        for channel in self._buffer.as_dict():
            await self._poll_channel(channel)

    async def _poll_channel(self, channel: ChannelType) -> None:
        reg = self._buffer.get_register(channel)
        client = self._client
        # Example: only for holding registers
        if channel == ChannelType.HOLDING_REGISTER:
            result = await client.read_holding_registers(address=0, count=len(reg))
            if hasattr(result, 'registers') and result.registers:
                data = b''.join(r.to_bytes(2, reg.endianness.value) for r in result.registers)
                old_data = self._buffer.get_bytes(channel)
                self._buffer.update(channel, data)
                if data != old_data:
                    self._callbacks.notify(channel, data, old_data)
        # Add other channel types as needed

    async def read(self, channel: ChannelType, max_age: Optional[float] = None) -> Any:
        """Read the register for a channel, optionally checking staleness."""
        if max_age is not None:
            now = time.time()
            last = self._last_update.get(channel, 0)
            if now - last > max_age:
                await self._poll_channel(channel)
                self._last_update[channel] = now
        return self._buffer.get_register(channel)

    async def write(self, channel: ChannelType, values: list[int]) -> None:
        """Write values to a channel."""
        client = self._client
        if channel == ChannelType.HOLDING_REGISTER:
            await client.write_registers(0, values)
        # Add other channel types as needed

    def register_callback(self, channel: ChannelType, callback) -> None:
        """Register a callback for changes to a channel."""
        self._callbacks.register(channel, callback)

    async def close(self) -> None:
        """Close the Modbus connection."""
        self._running = False
        self._client.close()
