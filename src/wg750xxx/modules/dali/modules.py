"""Dali module.

This module defines the Wg750DaliMaster and AsyncWg750DaliMaster classes for DALI master module integration, including synchronous and asynchronous operations, channel management, and callback handling.
"""

from collections.abc import Callable
from logging import getLogger
from typing import Any, ClassVar, cast

from wg750xxx.modbus.state import AsyncModbusConnection
from wg750xxx.modules.exceptions import WagoModuleError
from wg750xxx.modules.module import WagoModule
from wg750xxx.modules.spec import IOType, ModbusChannelSpec, ModuleSpec

from .channels import AsyncDaliChannel, DaliChannel
from .dali_communication import (
    AsyncDaliCommunicationRegister,
    DaliCommunicationRegister,
)
from .exceptions import DaliError
from .module_commands import ModuleCommands
from .module_setup import ModuleSetup
from .module_status import ModuleStatus

_LOGGER = getLogger(__name__)


class Wg750DaliMaster(WagoModule):
    """Represents the Wago 750-641 1-Kanal DALI Master module.

    This class provides methods for initializing the DALI master, creating DALI channels, handling value change notifications, and managing callbacks.

    Attributes:
        description (str): Description of the module.
        aliases (ClassVar[list[str]]): List of module aliases.
        display_name (ClassVar[str]): Display name for the module.
        spec (ModuleSpec): Module specification.
        dali_communication_register (DaliCommunicationRegister): Communication register for DALI bus access.
        setup (ModuleSetup): Setup interface for the module.
        status (ModuleStatus): Status interface for the module.
        commands (ModuleCommands): Command interface for the module.

    """

    description: str = "750-641 1-Kanal DALI Master"
    aliases: ClassVar[list[str]] = ["641"]
    display_name: ClassVar[str] = "Dali"
    spec: ModuleSpec = ModuleSpec(
        io_type=IOType(input=True, output=True),
        modbus_channels=ModbusChannelSpec(input=3, holding=3),
    )
    _initialized: bool = False

    def __init__(self, *args, **kwargs) -> None:
        """Initialize the DALI master module.

        Args:
            *args: Arguments to pass to the superclass.
            **kwargs: Keyword arguments to pass to the superclass.

        Raises:
            WagoModuleError: If the Modbus address is not set.

        """
        super().__init__(*args, **kwargs)
        if self.modbus_address is None:
            raise WagoModuleError("Modbus address not set")
        self.dali_communication_register: DaliCommunicationRegister = (
            DaliCommunicationRegister(self.modbus_connection, self.modbus_address)
        )
        # self.dali_communication_register.read()
        self._initialized = True
        if self.auto_create_channels:
            self.create_channels()
            self.groups: list[DaliChannel] = [
                DaliChannel(address, self.dali_communication_register)
                for address in range(0x40, 0x50)
            ]
            self.all: DaliChannel = DaliChannel(0x3F, self.dali_communication_register)

        self.setup: ModuleSetup = ModuleSetup(self.dali_communication_register)
        self.status: ModuleStatus = ModuleStatus(self.dali_communication_register)
        self.commands: ModuleCommands = ModuleCommands(self.dali_communication_register)

    def __getitem__(self, key: int | slice) -> DaliChannel | None:
        """Get a DALI channel by index or slice.

        Args:
            key (int | slice): The index or slice of the channel(s).

        Returns:
            DaliChannel | None: The requested DALI channel or None if not found.

        """
        if self.channels is None:
            return None
        return cast(DaliChannel, self.channels[key])

    def __len__(self) -> int:
        """Get the number of DALI channels managed by this module.

        Returns:
            int: The number of DALI channels.

        """
        if self.channels is None:
            return 0
        return len(self.channels)

    def create_channels(self) -> None:
        """Create and append DALI channels based on detected short addresses.

        This method queries the DALI bus for present short addresses and creates a DaliChannel for each detected address.
        """
        if not self._initialized:
            return
        module_setup = ModuleSetup(self.dali_communication_register)
        try:
            short_addresses = module_setup.query_short_address_present()
        except TimeoutError:
            _LOGGER.error(
                "Error setting up DALI channels: Timeout waiting for Dali Response"
            )
            return
        for dali_address in short_addresses:
            self.append_channel(
                DaliChannel(
                    dali_address=dali_address,
                    dali_communication_register=self.dali_communication_register,
                )
            )

    @property
    def on_change_callback(self) -> Callable[[Any, Any | None], None] | None:
        """Get the callback function that is called when a channel value changes.

        Returns:
            Callable[[Any, Any | None], None] | None: The registered callback function or None.

        """
        return self._on_change_callback

    @on_change_callback.setter
    def on_change_callback(
        self, callback: Callable[[Any, Any | None], None] | None
    ) -> None:
        """Set the callback function that is called when a channel value changes.

        Args:
            callback (Callable[[Any, Any | None], None] | None): The callback function to register, or None to unregister.

        """
        self._on_change_callback = callback

        # If we have a modbus channel and a valid callback, register with ModbusConnection
        if len(self.modbus_channels["input"]) > 0 and callback is not None:
            if hasattr(self.modbus_connection, "register_channel_callback"):
                for channel in self.modbus_channels["input"]:
                    self.modbus_connection.register_channel_callback(channel, self)
        elif len(self.modbus_channels["input"]) > 0 and callback is None:
            # Unregister if callback is set to None
            if hasattr(self.modbus_connection, "unregister_channel_callback"):
                for channel in self.modbus_channels["input"]:
                    self.modbus_connection.unregister_channel_callback(channel, self)

    def notify_value_change(self, new_value: Any) -> None:
        """Notify the module that a channel value has changed.

        Args:
            new_value (Any): The new value to notify about.

        Raises:
            DaliError: If the DALI master requests an unexpected read.
            ValueError: If the callback function signature is invalid.

        """
        self.dali_communication_register.read_status_byte()
        self.dali_communication_register.read_control_byte()

        if (
            self.dali_communication_register.read_request()
        ):  # TODO: This is to find out why the DALI master is requesting a read.
            data = self.dali_communication_register.read()
            _LOGGER.warning(
                "DALI master is requesting an unexpected read before write: %s", data
            )
            raise DaliError("DALI master is requesting an unexpected read.")

        if not hasattr(self, "_on_change_callback") or self._on_change_callback is None:
            return

        code = getattr(self._on_change_callback, "__code__", None)
        if code is None or not hasattr(code, "co_argcount"):
            self._on_change_callback(new_value, self)
        elif code.co_argcount == 1:
            self._on_change_callback(new_value)  # type: ignore[call-arg]
        elif code.co_argcount == 2:
            self._on_change_callback(new_value, self)
        else:
            raise ValueError(
                f"Callback function has {code.co_argcount} arguments, expected 1 or 2"
            )


class AsyncWg750DaliMaster(WagoModule):
    """Asynchronous version of Wg750DaliMaster using AsyncDaliCommunicationRegister.

    This class provides coroutine methods for creating channels and handling value change notifications asynchronously.

    Attributes:
        description (str): Description of the module.
        aliases (ClassVar[list[str]]): List of module aliases.
        display_name (ClassVar[str]): Display name for the module.
        spec (ModuleSpec): Module specification.
        dali_communication_register (AsyncDaliCommunicationRegister): Async communication register for DALI bus access.

    """

    description: str = "750-641 1-Kanal DALI Master"
    aliases: ClassVar[list[str]] = ["641"]
    display_name: ClassVar[str] = "Dali"
    spec: ModuleSpec = ModuleSpec(
        io_type=IOType(input=True, output=True),
        modbus_channels=ModbusChannelSpec(input=3, holding=3),
    )
    _initialized: bool = False

    def __init__(self, index: int, modbus_connection: AsyncModbusConnection, modbus_address=None, module_identifier=None, config=None, auto_create_channels=True, update_interval=None, **kwargs) -> None:
        """Initialize the AsyncWg750DaliMaster with the given Modbus connection and arguments.

        Args:
            index (int): The index of the module.
            modbus_connection (AsyncModbusConnection): The asynchronous Modbus connection.
            modbus_address (Optional[int]): The Modbus address of the module.
            module_identifier (Optional[str]): The identifier of the module.
            config (Optional[dict]): The configuration of the module.
            auto_create_channels (bool): Whether to automatically create channels.
            update_interval (Optional[float]): The update interval of the module.
            **kwargs: Additional keyword arguments.

        Raises:
            WagoModuleError: If the Modbus address is not set.

        """
        from typing import cast

        from wg750xxx.modbus.state import ModbusConnection
        super().__init__(index, cast(ModbusConnection, modbus_connection), modbus_address=modbus_address, module_identifier=module_identifier, config=config, auto_create_channels=auto_create_channels, update_interval=update_interval, **kwargs)
        if self.modbus_address is None:
            raise WagoModuleError("Modbus address not set")
        self.dali_communication_register: AsyncDaliCommunicationRegister = (
            AsyncDaliCommunicationRegister(modbus_connection, self.modbus_address)
        )
        self._initialized = True
        # Note: async users must call async create_channels, setup, status, commands, etc.

    async def async_create_channels(self) -> None:
        """Asynchronously create and append DALI channels for a fixed address range."""
        if not self._initialized:
            return
        for dali_address in range(0x40, 0x50):
            self.append_channel(
                AsyncDaliChannel(
                    dali_address=dali_address,
                    dali_communication_register=self.dali_communication_register,
                )
            )
        self.groups: list[AsyncDaliChannel] = [
            AsyncDaliChannel(address, self.dali_communication_register)
            for address in range(0x40, 0x50)
        ]
        self.all: AsyncDaliChannel = AsyncDaliChannel(0x3F, self.dali_communication_register)

    async def notify_value_change(self, new_value: Any) -> None:
        """Asynchronously notify the module that a channel value has changed.

        Args:
            new_value (Any): The new value to notify about.

        Raises:
            DaliError: If the DALI master requests an unexpected read.
            ValueError: If the callback function signature is invalid.

        """
        await self.dali_communication_register.read_status_byte()
        await self.dali_communication_register.read_control_byte()
        if await self.dali_communication_register.read_request():
            data = await self.dali_communication_register.read()
            _LOGGER.warning(
                "DALI master is requesting an unexpected read before write: %s", data
            )
            raise DaliError("DALI master is requesting an unexpected read.")
        if not hasattr(self, "_on_change_callback") or self._on_change_callback is None:
            return
        code = getattr(self._on_change_callback, "__code__", None)
        if code is None or not hasattr(code, "co_argcount"):
            await self._on_change_callback(new_value, self)
        elif code.co_argcount == 1:
            await self._on_change_callback(new_value)  # type: ignore[call-arg]
        elif code.co_argcount == 2:
            await self._on_change_callback(new_value, self)
        else:
            raise ValueError(
                f"Callback function has {code.co_argcount} arguments, expected 1 or 2"
            )

    def create_channels(self) -> None:
        """Raise NotImplementedError for synchronous create_channels in async master."""
        raise NotImplementedError("Use async_create_channels() for AsyncWg750DaliMaster.")
