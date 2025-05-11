"""Implementation of AsyncModbusConnection."""

from pymodbus.client import AsyncModbusTcpClient

from wg750xxx.modbus.Bits import Bits
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusCommunicationError import ModbusCommunicationError
from wg750xxx.modbus.ModbusState import ModbusState
from wg750xxx.modbus.Words import Words
from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL


class AsyncModbusConnection:
    """Asynchronous Modbus connection for non-blocking operations.

    Args:
        modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
        bits_in_state (ModbusChannelSpec): Channel spec for state width.
        update_interval (int): Update interval in milliseconds.

    Attributes:
        modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
        bits_in_state (ModbusChannelSpec): Channel spec for state width.
        update_interval (int): Update interval in milliseconds.

    """

    def __init__(self, modbus_tcp_client: AsyncModbusTcpClient, bits_in_state: ModbusChannelSpec, update_interval: int=DEFAULT_SCAN_INTERVAL) -> None:
        """Initialize the AsyncModbusConnection.

        Args:
            modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
            bits_in_state (ModbusChannelSpec): Channel spec for state width.
            update_interval (int): Update interval in milliseconds.

        """
        self.modbus_tcp_client = modbus_tcp_client
        self.bits_in_state: ModbusChannelSpec = bits_in_state
        self.state: ModbusState = ModbusState(ModbusChannelSpec(coil=bits_in_state.get('coil', 0), discrete=bits_in_state.get('discrete', 0), input=bits_in_state.get('input', 0), holding=bits_in_state.get('holding', 0)))
        self.update_interval = update_interval

    async def reconnect(self) -> None:
        """Reconnect to the Modbus server asynchronously."""
        if hasattr(self.modbus_tcp_client, 'is_socket_open'):
            is_open = await self.modbus_tcp_client.is_socket_open()
        elif hasattr(self.modbus_tcp_client, 'is_connected'):
            is_open = await self.modbus_tcp_client.is_connected()
        else:
            is_open = False
        if not is_open:
            await self.modbus_tcp_client.connect()

    async def read_input_registers(self, address: int, width: int) -> Words:
        """Asynchronously read multiple input register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.

        Returns:
            Words: Register values.

        """
        result = await self.modbus_tcp_client.read_input_registers(address, count=width)
        if hasattr(result, 'registers'):
            return Words(result.registers)
        raise ModbusCommunicationError('Failed to read input registers')

    async def read_holding_registers(self, address: int, width: int) -> Words:
        """Asynchronously read multiple holding register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.

        Returns:
            Words: Register values.

        """
        result = await self.modbus_tcp_client.read_holding_registers(address, count=width)
        if hasattr(result, 'registers'):
            return Words(result.registers)
        raise ModbusCommunicationError('Failed to read holding registers')

    async def read_discrete_inputs(self, address: int, width: int) -> Bits:
        """Asynchronously read multiple discrete input values.

        Args:
            address (int): Start address.
            width (int): Number of inputs to read.

        Returns:
            Bits: Input values.

        """
        result = await self.modbus_tcp_client.read_discrete_inputs(address, count=width)
        if hasattr(result, 'bits'):
            return Bits(result.bits, size=width)
        raise ModbusCommunicationError('Failed to read discrete inputs')

    async def read_coils(self, address: int, width: int) -> Bits:
        """Asynchronously read multiple coil values.

        Args:
            address (int): Start address.
            width (int): Number of coils to read.

        Returns:
            Bits: Coil values.

        """
        result = await self.modbus_tcp_client.read_coils(address, count=width)
        if hasattr(result, 'bits'):
            return Bits(result.bits, size=width)
        raise ModbusCommunicationError('Failed to read coils')

    async def write_coil(self, address: int, value: bool) -> None:
        """Asynchronously write a single coil value.

        Args:
            address (int): Coil address.
            value (bool): Value to write.

        """
        result = await self.modbus_tcp_client.write_coil(address, value)
        if not result.isError():
            return
        raise ModbusCommunicationError('Failed to write coil')

    async def write_coils(self, address: int, bits: Bits) -> None:
        """Asynchronously write multiple coil values.

        Args:
            address (int): Start address.
            bits (Bits): Values to write.

        """
        result = await self.modbus_tcp_client.write_coils(address, bits.value.tolist())
        if not result.isError():
            return
        raise ModbusCommunicationError('Failed to write coils')

    async def write_register(self, address: int, value: int) -> None:
        """Asynchronously write a single holding register value.

        Args:
            address (int): Register address.
            value (int): Value to write.

        """
        result = await self.modbus_tcp_client.write_register(address, value)
        if not result.isError():
            return
        raise ModbusCommunicationError('Failed to write register')

    async def write_registers(self, address: int, registers: Words) -> None:
        """Asynchronously write multiple holding register values.

        Args:
            address (int): Start address.
            registers (Words): Values to write.

        """
        result = await self.modbus_tcp_client.write_registers(address, registers.value.tolist())
        if not result.isError():
            return
        raise ModbusCommunicationError('Failed to write registers')

    async def read_input_register(self, address: int) -> int:
        """Asynchronously read a single input register value.

        Args:
            address (int): Register address.

        Returns:
            int: Register value.

        """
        words = await self.read_input_registers(address, 1)
        return int(words[0])

    async def read_holding_register(self, address: int) -> int:
        """Asynchronously read a single holding register value.

        Args:
            address (int): Register address.

        Returns:
            int: Register value.

        """
        words = await self.read_holding_registers(address, 1)
        return int(words[0])

    async def read_discrete_input(self, address: int) -> bool:
        """Asynchronously read a single discrete input value.

        Args:
            address (int): Input address.

        Returns:
            bool: Input value.

        """
        return (await self.read_discrete_inputs(address, 1))[0]

    async def read_coil(self, address: int) -> bool:
        """Asynchronously read a single coil value.

        Args:
            address (int): Coil address.

        Returns:
            bool: Coil value.

        """
        return (await self.read_coils(address, 1))[0]
