"""Implementation of AsyncPLCHub."""

import asyncio
from typing import Any

from pymodbus.client import AsyncModbusTcpClient

from wg750xxx.HubConfig import HubConfig
from wg750xxx.modbus.AsyncModbusConnection import AsyncModbusConnection
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modules.dali.AsyncWg750DaliMaster import AsyncWg750DaliMaster
from wg750xxx.modules.ModuleConfig import ModuleConfig


class AsyncPLCHub:
    """Asynchronous version of the Wago 750 Modbus TCP server hub.

    Provides async methods for connecting to a Wago 750 controller, managing modules, and running discovery in an asynchronous context.

    Args:
        config (HubConfig): Configuration for the hub, including host, port, and module list.
        initialize (bool): Whether to initialize the hub immediately upon creation.

    Attributes:
        modules (list[Any]): List of connected async module instances.
        connection (AsyncModbusConnection | None): The async Modbus connection instance.
        is_initialized (bool): Whether the hub has been initialized.
        _next_address (AddressDict): The next address to be used for a new module.

    Properties:
        config (HubConfig): The current configuration of the hub.
        is_connected (bool): Whether the hub is connected to the Modbus server.

    """

    _first_address: AddressDict = {'coil': 0, 'discrete': 0, 'input': 0, 'holding': 0}

    def __init__(self, config: HubConfig, initialize: bool=True) -> None:
        """Initialize the AsyncPLCHub with the given configuration. Optionally run initialization.

        Args:
            config (HubConfig): The hub configuration.
            initialize (bool): If True, initialize the hub immediately (in the background).

        """
        self._init_config: list[ModuleConfig] = config.modules
        self.config = config
        self.modules: list[Any] = []
        self._process_state_width: ModbusChannelSpec = ModbusChannelSpec(input=0, holding=0, discrete=0, coil=0)
        self._client: AsyncModbusTcpClient | None = None
        self.connection: AsyncModbusConnection | None = None
        self.is_initialized: bool = False
        self._next_address: AddressDict = self._first_address.copy()
        if initialize:
            self._init_task = asyncio.create_task(self.initialize())

    async def connect(self) -> None:
        """Asynchronously connect to the Modbus TCP client and initialize the async Modbus connection.

        Raises:
            Exception: If connection fails.

        """
        self._client = AsyncModbusTcpClient(self._modbus_host, port=self._modbus_port, timeout=5)
        await self._client.connect()
        self._process_state_width = await self._read_data_width_in_state()
        self.connection = AsyncModbusConnection(modbus_tcp_client=self._client, bits_in_state=self._process_state_width, update_interval=self.config.update_interval)

    @property
    def is_connected(self) -> bool:
        """Return True if the async Modbus client is connected.

        Returns:
            bool: True if connected, False otherwise.

        """
        return self._client is not None and self._client.connected

    async def initialize(self, discovery: bool=True) -> None:
        """Asynchronously initialize the hub, optionally running module discovery.

        Args:
            discovery (bool): If True, run module discovery after initialization.

        """
        if self.is_initialized:
            return
        await self.reset_modules()
        if not self.is_connected:
            await self.connect()
        if discovery:
            await self.run_discovery()
        self.is_initialized = True

    async def reset_modules(self) -> None:
        """Asynchronously reset the modules and process state width."""
        self._process_state_width = ModbusChannelSpec(input=0, holding=0, discrete=0, coil=0)
        self.modules = []
        self._next_address = self._first_address.copy()

    async def run_discovery(self) -> None:
        """Asynchronously run module discovery and add discovered modules.

        Raises:
            ValueError: If the async Modbus connection is not initialized.

        """
        if self.connection is None:
            raise ValueError('Connection is not initialized')
        dali_module = AsyncWg750DaliMaster(index=0, modbus_connection=self.connection, modbus_address=AddressDict(self._next_address))
        await dali_module.create_channels()
        self.modules.append(dali_module)

    def __str__(self) -> str:
        """Return a string representation of the async PLC hub.

        Returns:
            str: String representation of the hub's configuration.

        """
        return str(self.config)

    @property
    def config(self) -> HubConfig:
        """Return the current hub configuration.

        Returns:
            HubConfig: The current hub configuration.

        """
        return self._config

    @config.setter
    def config(self, config: HubConfig) -> None:
        """Set the hub configuration and update internal state.

        Args:
            config (HubConfig): The new configuration to apply.

        """
        self._config = config
        self._modbus_host = config.host
        self._modbus_port = config.port
        self._init_config = config.modules

    async def _read_data_width_in_state(self) -> ModbusChannelSpec:
        """Asynchronously read the data width in state from the controller.

        Returns:
            ModbusChannelSpec: The process state width for holding, input, coil, and discrete channels.

        Raises:
            NotImplementedError: If the method is not yet implemented.

        """
        raise NotImplementedError('Async register reading not yet implemented for _read_data_width_in_state.')
