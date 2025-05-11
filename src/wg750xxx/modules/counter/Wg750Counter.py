"""Implementation of Wg750Counter."""

from typing import ClassVar

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.counter.Counter32BitChannel import Counter32BitChannel
from wg750xxx.modules.counter.CounterCommunicationRegister import (
    CounterCommunicationRegister,
)
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule
from wg750xxx.modules.WagoModuleError import WagoModuleError


class Wg750Counter(WagoModule):
    """Wago 750-404 4-Channel Counter Module.

    Represents a 4-channel counter module (750-404) for Wago systems, providing integration with Modbus and channel creation logic.

    Attributes:
        description (str): Human-readable description of the module.
        aliases (ClassVar[list[str]]): List of alternative identifiers for the module.
        display_name (ClassVar[str]): Display name for the module.
        spec (ModuleSpec): Module specification including IO type and Modbus channel configuration.

    """

    description: str = '750-404 4-Kanal Zähler'
    aliases: ClassVar[list[str]] = ['404', '404_001', '404_004']
    display_name: ClassVar[str] = '750-404'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(input=True, output=True), modbus_channels=ModbusChannelSpec(input=3, holding=3))

    def create_channels(self) -> None:
        """Create and append the 32-bit counter channel for this module.

        Raises:
            WagoModuleError: If the Modbus address is not set for the module.

        This method instantiates a Counter32Bit channel using the module's Modbus connection and address, and appends it to the module's channel list.

        """
        if self.modbus_address is None:
            raise WagoModuleError('Can not create channels, modbus address is not set')
        self.append_channel(Counter32BitChannel(CounterCommunicationRegister(self.modbus_connection, self.modbus_address)))
