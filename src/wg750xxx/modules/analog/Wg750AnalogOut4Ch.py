"""Implementation of Wg750AnalogOut4Ch."""

from typing import ClassVar

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.analog.Int16OutChannel import Int16OutChannel
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule


class Wg750AnalogOut4Ch(WagoModule):
    """4-Kanal Analogausgangsmodul (4-channel analog output module).

    This class represents a Wago 750 analog output module with 4 output channels. It provides the configuration and channel creation logic for the module.
    """

    description: str = '4-Kanal Analogausgangsmodul'
    aliases: ClassVar[list[str]] = ['553', '555', '557', '559']
    display_name: ClassVar[str] = 'AO4'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(output=True), modbus_channels=ModbusChannelSpec(holding=4))

    def create_channels(self) -> None:
        """Create a list of Int16Out channels for each output channel.

        This method initializes and appends an Int16Out channel for each holding register defined in the module specification.
        """
        for i in range(self.spec.modbus_channels['holding']):
            self.append_channel(Int16OutChannel(self.modbus_channels['holding'][i]))
