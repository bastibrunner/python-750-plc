"""Implementation of AsyncWg750DaliMaster."""

from logging import getLogger
from typing import Any, ClassVar, cast

from wg750xxx.modbus.AsyncModbusConnection import AsyncModbusConnection
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modules.dali.AsyncDaliChannel import AsyncDaliChannel
from wg750xxx.modules.dali.AsyncDaliCommunicationRegister import (
    AsyncDaliCommunicationRegister,
)
from wg750xxx.modules.dali.constants import DALI_BROADCAST_ADDRESS
from wg750xxx.modules.dali.DaliError import DaliError
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule
from wg750xxx.modules.WagoModuleError import WagoModuleError

_LOGGER = getLogger(__name__)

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

    description: str = '750-641 1-Kanal DALI Master'
    aliases: ClassVar[list[str]] = ['641']
    display_name: ClassVar[str] = 'Dali'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(input=True, output=True), modbus_channels=ModbusChannelSpec(input=3, holding=3))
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
        super().__init__(index, cast(ModbusConnection, modbus_connection), modbus_address=modbus_address, module_identifier=module_identifier, config=config, auto_create_channels=auto_create_channels, update_interval=update_interval, **kwargs)
        if self.modbus_address is None:
            raise WagoModuleError('Modbus address not set')
        self.dali_communication_register: AsyncDaliCommunicationRegister = AsyncDaliCommunicationRegister(modbus_connection, self.modbus_address)
        self._initialized = True
        self.groups: list[AsyncDaliChannel] = [AsyncDaliChannel(address, self.dali_communication_register) for address in range(64, 80)]
        self.all: AsyncDaliChannel = AsyncDaliChannel(DALI_BROADCAST_ADDRESS, self.dali_communication_register)

    async def create_channels(self) -> None:
        """Asynchronously create and append DALI channels for a fixed address range."""
        if not self._initialized:
            return
        for dali_address in range(64, 80):
            self.append_channel(AsyncDaliChannel(dali_address=dali_address, dali_communication_register=self.dali_communication_register))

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
            _LOGGER.warning('DALI master is requesting an unexpected read before write: %s', data)
            raise DaliError('DALI master is requesting an unexpected read.')
        if not hasattr(self, '_on_change_callback') or self._on_change_callback is None:
            return
        code = getattr(self._on_change_callback, '__code__', None)
        if code is None or not hasattr(code, 'co_argcount'):
            await self._on_change_callback(new_value, self)
        elif code.co_argcount == 1:
            await self._on_change_callback(new_value)
        elif code.co_argcount == 2:
            await self._on_change_callback(new_value, self)
        else:
            raise ValueError(f'Callback function has {code.co_argcount} arguments, expected 1 or 2')

