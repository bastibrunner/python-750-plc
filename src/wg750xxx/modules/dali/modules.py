"""Dali module."""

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
    """750-641 1-Kanal DALI Master."""

    description: str = "750-641 1-Kanal DALI Master"
    aliases: ClassVar[list[str]] = ["641"]
    display_name: ClassVar[str] = "Dali"
    spec: ModuleSpec = ModuleSpec(
        io_type=IOType(input=True, output=True),
        modbus_channels=ModbusChannelSpec(input=3, holding=3),
    )
    _initialized: bool = False

    # @overrides(MySuperInterface)
    def __init__(self, *args, **kwargs) -> None:
        """Initialize the DALI master.

        Args:
            *args: The arguments to pass to the superclass.
            **kwargs: The keyword arguments to pass to the superclass.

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
        """Get a DALI channel by index."""
        if self.channels is None:
            return None
        return cast(DaliChannel, self.channels[key])

    def __len__(self) -> int:
        """Get the number of DALI channels."""
        if self.channels is None:
            return 0
        return len(self.channels)

    def create_channels(self) -> None:
        """Create the channels of the DALI master."""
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
        """Get the callback function that gets called when the channel value changes."""
        return self._on_change_callback

    @on_change_callback.setter
    def on_change_callback(
        self, callback: Callable[[Any, Any | None], None] | None
    ) -> None:
        """Set the callback function that gets called when the channel value changes."""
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
        """Notify the channel that its value has changed."""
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
    """Async version of Wg750DaliMaster using AsyncDaliCommunicationRegister."""

    description: str = "750-641 1-Kanal DALI Master"
    aliases: ClassVar[list[str]] = ["641"]
    display_name: ClassVar[str] = "Dali"
    spec: ModuleSpec = ModuleSpec(
        io_type=IOType(input=True, output=True),
        modbus_channels=ModbusChannelSpec(input=3, holding=3),
    )
    _initialized: bool = False

    def __init__(self, *args, modbus_connection: AsyncModbusConnection, **kwargs) -> None:
        """Initialize the AsyncWg750DaliMaster with the given Modbus connection and arguments."""
        super().__init__(*args, modbus_connection=modbus_connection, **kwargs)
        if self.modbus_address is None:
            raise WagoModuleError("Modbus address not set")
        self.dali_communication_register: AsyncDaliCommunicationRegister = (
            AsyncDaliCommunicationRegister(self.modbus_connection, self.modbus_address)
        )
        self._initialized = True
        # Note: async users must call async create_channels, setup, status, commands, etc.

    async def create_channels(self) -> None:
        """Asynchronously create the channels of the async DALI master."""
        if not self._initialized:
            return
        # module_setup = self.setup  # Assume async setup is provided or implement async version
        # For now, just create channels for a fixed range as in the sync version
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
        """Asynchronously notify the channel that its value has changed."""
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
