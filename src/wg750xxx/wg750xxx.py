"""A Wago 750 Hub.

Represents a Wago 750 controller and its connected modules.
"""

from collections.abc import Iterator
import logging
from typing import Any, overload

from pydantic import BaseModel
from pymodbus.client import AsyncModbusTcpClient, ModbusTcpClient

from wg750xxx.modules.dali.modules import AsyncWg750DaliMaster

from .modbus.registers import Register, test_constants
from .modbus.state import (
    AddressDict,
    AsyncModbusConnection,
    ModbusChannelSpec,
    ModbusConnection,
)
from .modules.identifier import ModuleIdentifier
from .modules.module import WagoModule
from .modules.spec import IOType
from .settings import HubConfig, ModuleConfig

log = logging.getLogger(__name__)


class ControllerInfo(BaseModel):
    """Controller information for a Wago 750 device.

    Attributes:
        REVISION (int): Hardware or firmware revision number.
        SERIES (int): Series identifier for the controller.
        ITEM (int): Item or model number of the controller.
        FW_VERS (str): Firmware version string.
        FW_TIMESTAMP (str): Firmware build timestamp.
        FW_INFO (str): Additional firmware information or notes.

    """

    REVISION: int
    SERIES: int
    ITEM: int
    FW_VERS: str
    FW_TIMESTAMP: str
    FW_INFO: str


class Modules:
    """Collection of WagoModule instances for a Wago 750 hub.

    Provides methods for managing, accessing, and querying modules attached to the hub.
    """

    def __init__(self) -> None:
        """Initialize the Modules collection."""
        self._modules: list[WagoModule] = []

    def append_module(self, module: WagoModule) -> None:
        """Append a module to the collection.

        Args:
            module (WagoModule): The module to append.

        """
        self._modules.append(module)

    def reset_modules(self) -> None:
        """Remove all modules from the collection, resetting it to empty."""
        self._modules = []

    def all(self) -> list[WagoModule]:
        """Get a list of all modules in the collection.

        Returns:
            list[WagoModule]: All modules currently in the collection.

        """
        return self._modules

    def get(self, select: IOType | str | None = None) -> list[WagoModule] | WagoModule:
        """Retrieve modules by IOType or string identifier.

        Args:
            select (IOType | str | None): IOType or string alias/module type to filter modules. If None, returns all modules.

        Returns:
            list[WagoModule] | WagoModule: Matching modules, or a single module if only one matches.

        """
        if isinstance(select, IOType):
            modules = [i for i in self._modules if i.spec.io_type == select]
        elif isinstance(select, str):
            modules = [
                i
                for i in self._modules
                if i.spec.module_type == select or select in i.aliases
            ]
        else:
            modules = self._modules
        if len(modules) == 1:
            return modules[0]
        return modules

    def __len__(self) -> int:
        """Get the number of modules in the collection.

        Returns:
            int: The number of modules.

        """
        return len(self._modules)

    @overload
    def __getitem__(self, index: int) -> WagoModule:
        ...

    @overload
    def __getitem__(self, index: slice) -> list[WagoModule]:
        ...

    @overload
    def __getitem__(self, index: str) -> list[WagoModule] | WagoModule:
        ...

    def __getitem__(self, index: slice | int | str) -> list[WagoModule] | WagoModule:
        """Retrieve modules by index, slice, or string alias.

        Args:
            index (int | slice | str): Integer index, slice, or string alias.

        Returns:
            list[WagoModule] | WagoModule: The requested module(s).

        Raises:
            KeyError: If no module is found for a string alias.
            TypeError: If the index is not an int, slice, or str.

        """
        if isinstance(index, slice):
            return self._modules[index]
        if isinstance(index, int):
            return self._modules[index]
        if isinstance(index, str):
            # If index is a string, try to find the module by alias
            modules = [
                m for m in self._modules if index in [*m.aliases, m.module_identifier]
            ]
            if not modules:
                raise KeyError(f"No module found with alias {index}")
            return modules[0] if len(modules) == 1 else modules
        raise TypeError("Index must be integer, slice, or string")

    def __iter__(self) -> Iterator[WagoModule]:
        """Iterate over the modules in the collection.

        Returns:
            Iterator[WagoModule]: An iterator over the modules.

        """
        return iter(self._modules)

    def __str__(self) -> str:
        """Get the string representation of the modules collection.

        Returns:
            str: String representation of the modules list.

        """
        return str(self._modules)


class PLCHub:
    """The main class for the Wago 750 Modbus TCP server.

    Manages the connection to a Wago 750 controller, module discovery, and access to connected modules.

    Args:
        config (HubConfig): Configuration for the hub, including host, port, and module list.
        initialize (bool): Whether to initialize the hub immediately upon creation.

    Attributes:
        modules (Modules): Collection of connected modules.
        connection (ModbusConnection | None): The Modbus connection instance.
        is_initialized (bool): Whether the hub has been initialized.
        is_module_discovery_done (bool): Whether module discovery has completed.
        info (ControllerInfo): Information about the controller (populated after initialization).

    Properties:
        config (HubConfig): The current configuration of the hub.
        is_connected (bool): Whether the hub is connected to the Modbus server.

    """

    _first_address: AddressDict = {"coil": 0, "discrete": 0, "input": 0, "holding": 0}

    def __init__(self, config: HubConfig, initialize: bool = True) -> None:
        """Initialize the PLCHub with the given configuration.

        Args:
            config (HubConfig): The hub configuration.
            initialize (bool): If True, initialize the hub immediately.

        """
        self._init_config: list[ModuleConfig] = config.modules
        self.config = config
        self.modules: Modules = Modules()
        self._discovery_register_values: list[int] = []
        self._discovered_modules: list[int] = []
        self._process_state_width: ModbusChannelSpec = ModbusChannelSpec(
            input=0, holding=0, discrete=0, coil=0
        )
        self._client: ModbusTcpClient | None = None
        self.connection: ModbusConnection | None = None
        self.is_initialized: bool = False
        self.is_module_discovery_done: bool = False
        self._next_address: AddressDict = self._first_address.copy()
        if initialize:
            self.initialize()

    def connect(self) -> None:
        """Connect to the Modbus TCP server and initialize the Modbus connection.

        Raises:
            Exception: If connection fails.

        """
        self._client = ModbusTcpClient(
            self._modbus_host, port=self._modbus_port, timeout=5
        )
        self._client.connect()
        self._process_state_width = self._read_data_width_in_state()
        self.connection = ModbusConnection(
            modbus_tcp_client=self._client,
            bits_in_state=self._process_state_width,
            update_interval=self.config.update_interval,
        )
        self.connection.update_state()

    @property
    def is_connected(self) -> bool:
        """Check if the hub is connected to the Modbus TCP server.

        Returns:
            bool: True if connected, False otherwise.

        """
        return self._client is not None and self._client.connected

    def initialize(self, discovery: bool = True) -> None:
        """Initialize the hub, optionally running module discovery.

        Args:
            discovery (bool): If True, run module discovery after initialization.

        """
        if self.is_initialized:
            return
        self.reset_modules()
        if not self.is_connected:
            self.connect()
        if self.connection is not None:
            self.connection.update_state()

        self.info: ControllerInfo = self._read_controller_info()
        if discovery:
            self.run_discovery()
        self.is_initialized = True
        log.debug(self.info)
        log.debug(self.modules)

    def _setup_basic_test_modules(self) -> None:
        """Set up basic test modules for development or testing when discovery is disabled.

        Raises:
            ValueError: If the Modbus connection is not initialized.

        """
        if self.connection is None:
            raise ValueError("Connection is not initialized")
        # Add a digital input module (DI with 8 channels - 36865)
        self.modules.append_module(
            WagoModule.module_factory(
                index=0,
                module_identifier=ModuleIdentifier(36865),  # DI with 8 channels
                modbus_address=AddressDict(self._next_address),
                modbus_connection=self.connection,
                config=None,
            )
        )
        self._next_address = self.modules[0].get_next_address()

        # Add a digital output module (DO with 8 channels - 33794)
        self.modules.append_module(
            WagoModule.module_factory(
                index=1,
                module_identifier=ModuleIdentifier(33794),  # DO with 4 channels
                modbus_address=AddressDict(self._next_address),
                modbus_connection=self.connection,
                config=None,
            )
        )
        self._next_address = self.modules[1].get_next_address()

        # Add an analog input module (459 - 4 channels)
        self.modules.append_module(
            WagoModule.module_factory(
                index=2,
                module_identifier=ModuleIdentifier(459),  # Analog input
                modbus_address=AddressDict(self._next_address),
                modbus_connection=self.connection,
                config=None,
            )
        )
        self._next_address = self.modules[2].get_next_address()

        # Add an analog output module (559 - 4 channels)
        self.modules.append_module(
            WagoModule.module_factory(
                index=3,
                module_identifier=ModuleIdentifier(559),  # Analog output
                modbus_address=AddressDict(self._next_address),
                modbus_connection=self.connection,
                config=None,
            )
        )
        self._next_address = self.modules[3].get_next_address()

    def run_discovery(self) -> bool:
        """Run the module discovery process to detect connected modules.

        Returns:
            bool: True if the discovery process was successful, False otherwise.

        """
        discovery_register_values = self._get_connected_modules_from_controller()

        if discovery_register_values != self._discovery_register_values:
            self._discovery_register_values = discovery_register_values
            self.is_module_discovery_done = False
            self._autocreate_modules()
            self._validate_module_discovery()
            self.is_module_discovery_done = True
            return True
        return False

    def _read_description(self) -> str:
        """Read the controller description from the device.

        Returns:
            str: The controller description string.

        """
        response = self._read_register(0x2001, width=1)
        return str(response)

    def _read_register(self, address: int, width: int = 1) -> Register:
        """Read a Modbus register from the controller.

        Args:
            address (int): The register address.
            width (int): The number of registers to read.

        Returns:
            Register: The register object containing the read values.

        Raises:
            ValueError: If the Modbus client is not initialized.

        """
        if self._client is None:
            raise ValueError("Client not initialized")
        response = self._client.read_input_registers(address, count=width)
        return Register(address, response.registers)

    def _read_and_check_test_constants(self) -> None:
        """Read and verify test constants from the controller for validation.

        Raises:
            AssertionError: If a test constant does not match the expected value.

        """
        for item in test_constants:
            register = self._read_register(item.address)
            log.debug("register: %s", str(register))
            assert item == register, f"Error: {item} != {register}"

    def _get_connected_modules_from_controller(self, reset: bool = True) -> list[int]:
        """Read the list of connected modules from the controller.

        Args:
            reset (bool): If True, reset the modules collection before reading.

        Returns:
            list[int]: List of module identifiers read from the controller.

        Raises:
            ValueError: If the Modbus client is not initialized.

        """
        if self._client is None:
            raise ValueError("Client not initialized")
        if reset:
            self.modules.reset_modules()
        register_values: list[int] = []
        for i in range(3):
            response = self._client.read_input_registers(0x2030 + i, count=64).registers
            register_values = register_values + response
        return register_values

    def _autocreate_modules(self) -> None:
        """Automatically create module instances from the discovered register values.

        Raises:
            ValueError: If the Modbus connection is not initialized.

        """
        if self.connection is None:
            raise ValueError("Connection is not initialized")
        self.modules.reset_modules()
        for value in self._discovery_register_values:
            if value != 0:
                index = len(self.modules)
                module_settings = (
                    self._init_config[index] if index < len(self._init_config) else None
                )
                module = WagoModule.module_factory(
                    index=index,
                    module_identifier=ModuleIdentifier(value),
                    modbus_address=AddressDict(self._next_address),
                    modbus_connection=self.connection,
                    config=module_settings,
                )
                self.modules.append_module(module)
                next_address = module.get_next_address()
                if isinstance(next_address, dict):
                    self._next_address.update(next_address)

    def append_module(self, module: WagoModule) -> None:
        """Append a module to the hub's module collection.

        Args:
            module (WagoModule): The module to append.

        """
        self.modules.append_module(module)

    def reset_modules(self) -> None:
        """Reset the module collection and process state width."""
        self._process_state_width = ModbusChannelSpec(
            input=0, holding=0, discrete=0, coil=0
        )
        self.modules.reset_modules()
        self._next_address = self._first_address.copy()

    def _read_data_width_in_state(self) -> ModbusChannelSpec:
        """Read the process state width from the controller.

        Returns:
            ModbusChannelSpec: The process state width for holding, input, coil, and discrete channels.

        """
        # Read the width from the controller
        return ModbusChannelSpec(
            holding=self._read_register(0x1022).value_to_int(),
            input=self._read_register(0x1023).value_to_int(),
            coil=self._read_register(0x1024).value_to_int(),
            discrete=self._read_register(0x1025).value_to_int(),
        )

    def _validate_module_discovery(self) -> None:
        """Validate that the discovered modules match the expected process state width.

        Raises:
            AssertionError: If the discovered modules do not match the expected state width.

        """
        # If any of the widths is 0, try to calculate it from the modules
        # Calculate width from modules
        self._process_state_width = self._read_data_width_in_state()
        assert (
            sum(
                i.spec.modbus_channels.discrete
                for i in self.modules
                if i.spec.io_type.digital and i.spec.io_type.input
            )
            == self._process_state_width["discrete"]
        ), (
            f"Discovery failed: Discrete channels count does not match process state width {self._process_state_width['discrete']}"
        )

        assert (
            sum(
                i.spec.modbus_channels.coil
                for i in self.modules
                if i.spec.io_type.digital and i.spec.io_type.output
            )
            == self._process_state_width["coil"]
        ), (
            f"Discovery failed: Coil channels count does not match process state width {self._process_state_width['coil']}"
        )

        assert (
            sum(
                i.spec.modbus_channels.input
                for i in self.modules
                if not i.spec.io_type.digital and i.spec.io_type.input
            )
            * 16
            == self._process_state_width["input"]
        ), (
            f"Discovery failed: Input channels count does not match process state width {self._process_state_width['input']}"
        )

        assert (
            sum(
                i.spec.modbus_channels.holding
                for i in self.modules
                if not i.spec.io_type.digital and i.spec.io_type.output
            )
            * 16
            == self._process_state_width["holding"]
        ), (
            f"Discovery failed: Holding channels count does not match process state width {self._process_state_width['holding']}"
        )

    def _read_module_diagnostic(self) -> None:
        """Read and log diagnostic information from the controller."""
        log.debug("module diagnostic: %s", self._read_register(0x1050, 3))

    def _read_controller_info(self) -> ControllerInfo:
        """Read and return controller information from the device.

        Returns:
            ControllerInfo: The controller information object.

        """
        revision = self._read_register(0x2010).value_to_int()
        series = self._read_register(0x2011).value_to_int()
        item = self._read_register(0x2012).value_to_int()
        fw_vers = (
            f"{self._read_register(0x2013).value_to_int()}."
            f"{self._read_register(0x2014).value_to_int()}"
        )
        fw_timestamp = (
            f"{self._read_register(0x2022, 8).value_to_string()} "
            f"{self._read_register(0x2021, 8).value_to_string()}"
        )
        fw_info = self._read_register(0x2023, 32).value_to_string()

        return ControllerInfo(
            REVISION=revision,
            SERIES=series,
            ITEM=item,
            FW_VERS=fw_vers,
            FW_TIMESTAMP=fw_timestamp,
            FW_INFO=fw_info,
        )

    def close(self) -> None:
        """Close the connection to the Modbus TCP server."""
        if self._client and self._client.connected:
            self._client.close()

    def __str__(self) -> str:
        """Return a string representation of the hub configuration.

        Returns:
            str: String representation of the hub's configuration.

        """
        return str(self.config)

    @property
    def config(self) -> HubConfig:
        """Get the current configuration of the hub.

        Returns:
            HubConfig: The current hub configuration.

        """
        return HubConfig(
            host=self._modbus_host,
            port=self._modbus_port,
            modules=[module.config for module in self.modules],
        )

    @config.setter
    def config(self, config: HubConfig) -> None:
        """Set the configuration of the hub.

        Args:
            config (HubConfig): The new configuration to apply.

        Raises:
            TypeError: If the provided config is not a HubConfig instance.

        """
        if not isinstance(config, HubConfig):
            raise TypeError("Config must be a HubConfig")
        self._modbus_host = config.host
        self._modbus_port = config.port

        if self._init_config == config.modules:
            return

        # If the running config has changed, re-run the discovery process
        self._init_config = config.modules
        if self.is_initialized:
            self.run_discovery()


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

    _first_address: AddressDict = {"coil": 0, "discrete": 0, "input": 0, "holding": 0}

    def __init__(self, config: HubConfig, initialize: bool = True) -> None:
        """Initialize the AsyncPLCHub with the given configuration. Optionally run initialization.

        Args:
            config (HubConfig): The hub configuration.
            initialize (bool): If True, initialize the hub immediately (in the background).

        """
        self._init_config: list[ModuleConfig] = config.modules
        self.config = config
        self.modules: list[Any] = []  # Should be list of async modules
        self._process_state_width: ModbusChannelSpec = ModbusChannelSpec(
            input=0, holding=0, discrete=0, coil=0
        )
        self._client: AsyncModbusTcpClient | None = None
        self.connection: AsyncModbusConnection | None = None
        self.is_initialized: bool = False
        self._next_address: AddressDict = self._first_address.copy()
        if initialize:
            import asyncio
            self._init_task = asyncio.create_task(self.initialize())

    async def connect(self) -> None:
        """Asynchronously connect to the Modbus TCP client and initialize the async Modbus connection.

        Raises:
            Exception: If connection fails.

        """
        self._client = AsyncModbusTcpClient(
            self._modbus_host, port=self._modbus_port, timeout=5
        )
        await self._client.connect()
        self._process_state_width = await self._read_data_width_in_state()
        self.connection = AsyncModbusConnection(
            modbus_tcp_client=self._client,
            bits_in_state=self._process_state_width,
            update_interval=self.config.update_interval,
        )
        # No update_state, as async version does not cache state

    @property
    def is_connected(self) -> bool:
        """Return True if the async Modbus client is connected.

        Returns:
            bool: True if connected, False otherwise.

        """
        return self._client is not None and self._client.connected

    async def initialize(self, discovery: bool = True) -> None:
        """Asynchronously initialize the hub, optionally running module discovery.

        Args:
            discovery (bool): If True, run module discovery after initialization.

        """
        if self.is_initialized:
            return
        await self.reset_modules()
        if not self.is_connected:
            await self.connect()
        # No update_state for async
        # self.info = await self._read_controller_info()  # If needed, implement async
        if discovery:
            await self.run_discovery()
        self.is_initialized = True

    async def reset_modules(self) -> None:
        """Asynchronously reset the modules and process state width."""
        self._process_state_width = ModbusChannelSpec(
            input=0, holding=0, discrete=0, coil=0
        )
        self.modules = []
        self._next_address = self._first_address.copy()

    async def run_discovery(self) -> None:
        """Asynchronously run module discovery and add discovered modules.

        Raises:
            ValueError: If the async Modbus connection is not initialized.

        """
        # Example: add an async DALI master module
        if self.connection is None:
            raise ValueError("Connection is not initialized")
        dali_module = AsyncWg750DaliMaster(
            index=0,  # or another appropriate index value
            modbus_connection=self.connection,
            modbus_address=AddressDict(self._next_address),
        )
        await dali_module.async_create_channels()
        self.modules.append(dali_module)
        # Update _next_address if needed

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
        # TODO: Implement actual async register reading logic
        # For now, raise NotImplementedError or return a placeholder
        raise NotImplementedError("Async register reading not yet implemented for _read_data_width_in_state.")
