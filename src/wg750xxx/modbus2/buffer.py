"""Buffer management for Modbus channels/registers."""

from .register import Register
from .types import ChannelType, Endianness


class ModbusBuffer:
    """Holds the local state of all Modbus channels/registers.

    Provides Register views for each channel type.
    """

    def __init__(self, size_map: dict[ChannelType, int], endianness: Endianness = Endianness.BIG) -> None:
        """Initialize the ModbusBuffer.

        Args:
            size_map: Mapping of channel type to register count.
            endianness: Endianness for register interpretation.

        """
        self._endianness = endianness
        self._buffers: dict[ChannelType, memoryview] = {}
        self._registers: dict[ChannelType, Register] = {}
        for channel, size in size_map.items():
            buf = bytearray(size * 2)  # 2 bytes per word
            self._buffers[channel] = memoryview(buf)
            self._registers[channel] = Register(self._buffers[channel], endianness=endianness)

    def get_register(self, channel: ChannelType) -> Register:
        """Get the Register view for a channel."""
        return self._registers[channel]

    def update(self, channel: ChannelType, data: bytes) -> None:
        """Update the buffer for a channel with new data."""
        buf = self._buffers[channel]
        if len(data) != len(buf):
            raise ValueError("Data size does not match buffer size")
        buf[:] = data

    def as_dict(self) -> dict[ChannelType, Register]:
        """Return a dictionary of all channel registers."""
        return self._registers

    def get_bytes(self, channel: ChannelType) -> bytes:
        """Return the raw bytes for a channel's buffer."""
        return bytes(self._buffers[channel])
