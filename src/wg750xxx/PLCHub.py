"""Implementation of PLCHub."""

import logging

from pymodbus.client import ModbusTcpClient

from wg750xxx.ControllerInfo import ControllerInfo
from wg750xxx.HubConfig import HubConfig
from wg750xxx.modbus.constants import Register, test_constants
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modules.ModuleConfig import ModuleConfig
from wg750xxx.modules.ModuleIdentifier import ModuleIdentifier
from wg750xxx.modules.WagoModule import WagoModule
from wg750xxx.ModulesList import ModulesList

log = logging.getLogger(__name__)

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

    _first_address: AddressDict = {'coil': 0, 'discrete': 0, 'input': 0, 'holding': 0}

    def __init__(self, config: HubConfig, initialize: bool=True) -> None:
        """Initialize the PLCHub with the given configuration.

        Args:
            config (HubConfig): The hub configuration.
            initialize (bool): If True, initialize the hub immediately.

        """
        self._init_config: list[ModuleConfig] = config.modules
        self.config = config
        self.modules: ModulesList = ModulesList()
        self._discovery_register_values: list[int] = []
        self._discovered_modules: list[int] = []
        self._process_state_width: ModbusChannelSpec = ModbusChannelSpec(input=0, holding=0, discrete=0, coil=0)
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
        self._client = ModbusTcpClient(self._modbus_host, port=self._modbus_port, timeout=5)
        self._client.connect()
        self._process_state_width = self._read_data_width_in_state()
        self.connection = ModbusConnection(modbus_tcp_client=self._client, bits_in_state=self._process_state_width, update_interval=self.config.update_interval)
        self.connection.update_state()

    @property
    def is_connected(self) -> bool:
        """Check if the hub is connected to the Modbus TCP server.

        Returns:
            bool: True if connected, False otherwise.

        """
        return self._client is not None and self._client.connected

    def initialize(self, discovery: bool=True) -> None:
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
            raise ValueError('Connection is not initialized')
        self.modules.append_module(WagoModule.module_factory(index=0, module_identifier=ModuleIdentifier(36865), modbus_address=AddressDict(self._next_address), modbus_connection=self.connection, config=None))
        self._next_address = self.modules[0].get_next_address()
        self.modules.append_module(WagoModule.module_factory(index=1, module_identifier=ModuleIdentifier(33794), modbus_address=AddressDict(self._next_address), modbus_connection=self.connection, config=None))
        self._next_address = self.modules[1].get_next_address()
        self.modules.append_module(WagoModule.module_factory(index=2, module_identifier=ModuleIdentifier(459), modbus_address=AddressDict(self._next_address), modbus_connection=self.connection, config=None))
        self._next_address = self.modules[2].get_next_address()
        self.modules.append_module(WagoModule.module_factory(index=3, module_identifier=ModuleIdentifier(559), modbus_address=AddressDict(self._next_address), modbus_connection=self.connection, config=None))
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
        response = self._read_register(8193, width=1)
        return str(response)

    def _read_register(self, address: int, width: int=1) -> Register:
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
            raise ValueError('Client not initialized')
        response = self._client.read_input_registers(address, count=width)
        return Register(address, response.registers)

    def _read_and_check_test_constants(self) -> None:
        """Read and verify test constants from the controller for validation.

        Raises:
            AssertionError: If a test constant does not match the expected value.

        """
        for item in test_constants:
            register = self._read_register(item.address)
            log.debug('register: %s', str(register))
            assert item == register, f'Error: {item} != {register}'

    def _get_connected_modules_from_controller(self, reset: bool=True) -> list[int]:
        """Read the list of connected modules from the controller.

        Args:
            reset (bool): If True, reset the modules collection before reading.

        Returns:
            list[int]: List of module identifiers read from the controller.

        Raises:
            ValueError: If the Modbus client is not initialized.

        """
        if self._client is None:
            raise ValueError('Client not initialized')
        if reset:
            self.modules.reset_modules()
        register_values: list[int] = []
        for i in range(3):
            response = self._client.read_input_registers(8240 + i, count=64).registers
            register_values = register_values + response
        return register_values

    def _autocreate_modules(self) -> None:
        """Automatically create module instances from the discovered register values.

        Raises:
            ValueError: If the Modbus connection is not initialized.

        """
        if self.connection is None:
            raise ValueError('Connection is not initialized')
        self.modules.reset_modules()
        for value in self._discovery_register_values:
            if value != 0:
                index = len(self.modules)
                module_settings = self._init_config[index] if index < len(self._init_config) else None
                module = WagoModule.module_factory(index=index, module_identifier=ModuleIdentifier(value), modbus_address=AddressDict(self._next_address), modbus_connection=self.connection, config=module_settings)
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
        self._process_state_width = ModbusChannelSpec(input=0, holding=0, discrete=0, coil=0)
        self.modules.reset_modules()
        self._next_address = self._first_address.copy()

    def _read_data_width_in_state(self) -> ModbusChannelSpec:
        """Read the process state width from the controller.

        Returns:
            ModbusChannelSpec: The process state width for holding, input, coil, and discrete channels.

        """
        return ModbusChannelSpec(holding=self._read_register(4130).to_int(), input=self._read_register(4131).to_int(), coil=self._read_register(4132).to_int(), discrete=self._read_register(4133).to_int())

    def _validate_module_discovery(self) -> None:
        """Validate that the discovered modules match the expected process state width.

        Raises:
            AssertionError: If the discovered modules do not match the expected state width.

        """
        self._process_state_width = self._read_data_width_in_state()
        assert sum(i.spec.modbus_channels.discrete for i in self.modules if i.spec.io_type.digital and i.spec.io_type.input) == self._process_state_width['discrete'], f'Discovery failed: Discrete channels count does not match process state width {self._process_state_width['discrete']}'
        assert sum(i.spec.modbus_channels.coil for i in self.modules if i.spec.io_type.digital and i.spec.io_type.output) == self._process_state_width['coil'], f'Discovery failed: Coil channels count does not match process state width {self._process_state_width['coil']}'
        assert sum(i.spec.modbus_channels.input for i in self.modules if not i.spec.io_type.digital and i.spec.io_type.input) * 16 == self._process_state_width['input'], f'Discovery failed: Input channels count does not match process state width {self._process_state_width['input']}'
        assert sum(i.spec.modbus_channels.holding for i in self.modules if not i.spec.io_type.digital and i.spec.io_type.output) * 16 == self._process_state_width['holding'], f'Discovery failed: Holding channels count does not match process state width {self._process_state_width['holding']}'

    def _read_module_diagnostic(self) -> None:
        """Read and log diagnostic information from the controller."""
        log.debug('module diagnostic: %s', self._read_register(4176, 3))

    def _read_controller_info(self) -> ControllerInfo:
        """Read and return controller information from the device.

        Returns:
            ControllerInfo: The controller information object.

        """
        revision = self._read_register(8208).to_int()
        series = self._read_register(8209).to_int()
        item = self._read_register(8210).to_int()
        fw_vers = f'{self._read_register(8211).to_int()}.{self._read_register(8212).to_int()}'
        fw_timestamp = f'{self._read_register(8226, 8).to_string()} {self._read_register(8225, 8).to_string()}'
        fw_info = self._read_register(8227, 32).to_string()
        return ControllerInfo(REVISION=revision, SERIES=series, ITEM=item, FW_VERS=fw_vers, FW_TIMESTAMP=fw_timestamp, FW_INFO=fw_info)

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
        return HubConfig(host=self._modbus_host, port=self._modbus_port, modules=[module.config for module in self.modules])

    @config.setter
    def config(self, config: HubConfig) -> None:
        """Set the configuration of the hub.

        Args:
            config (HubConfig): The new configuration to apply.

        Raises:
            TypeError: If the provided config is not a HubConfig instance.

        """
        if not isinstance(config, HubConfig):
            raise TypeError('Config must be a HubConfig')
        self._modbus_host = config.host
        self._modbus_port = config.port
        if self._init_config == config.modules:
            return
        self._init_config = config.modules
        if self.is_initialized:
            self.run_discovery()
