"""Implementation of Wg750AnalogIn2Ch."""

from typing import ClassVar

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.analog.Int16InChannel import Int16InChannel
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule


class Wg750AnalogIn2Ch(WagoModule):
    """2-Kanal Analogeingangsmodul (2-channel analog input module).

    This class represents a Wago 750 analog input module with 2 input channels. It provides the configuration and channel creation logic for the module.
    """

    description: str = '2-Kanal Analogeingangsmodul'
    aliases: ClassVar[list[str]] = ['452', '454', '456', '461', '462', '465', '466', '467', '469', '472', '474', '475', '476', '477', '478', '479', '480', '481', '483', '485', '492']
    display_name: ClassVar[str] = 'AI2'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(input=True), modbus_channels=ModbusChannelSpec(input=2))

    def create_channels(self) -> None:
        """Create a list of Int16In channels for each input channel.

        This method initializes and appends an Int16In channel for each input register defined in the module specification.
        """
        for i in range(self.spec.modbus_channels['input']):
            self.append_channel(Int16InChannel(self.modbus_channels['input'][i]))
