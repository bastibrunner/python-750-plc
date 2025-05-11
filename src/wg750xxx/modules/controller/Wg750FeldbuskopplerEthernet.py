"""Implementation of Wg750FeldbuskopplerEthernet."""

from typing import ClassVar

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule


class Wg750FeldbuskopplerEthernet(WagoModule):
    """Wago 750-352 Fieldbus Coupler Ethernet Module.

    Represents the 750-352 Ethernet fieldbus coupler for Wago systems. This module does not create any channels, as it serves as a communication gateway.

    Attributes:
        description (str): Human-readable description of the module.
        aliases (ClassVar[list[str]]): List of alternative identifiers for the module.
        display_name (ClassVar[str]): Display name for the module.
        spec (ModuleSpec): Module specification including IO type and Modbus channel configuration.

    """

    description: str = 'Feldbuskoppler Ethernet'
    aliases: ClassVar[list[str]] = ['352']
    display_name: ClassVar[str] = '750-352'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(digital=False, output=False), modbus_channels=ModbusChannelSpec())

    def create_channels(self) -> None:
        """No-op for this module; no channels are created.

        This method is required by the WagoModule interface but is intentionally left empty, as the 750-352 coupler does not have channels.
        """
