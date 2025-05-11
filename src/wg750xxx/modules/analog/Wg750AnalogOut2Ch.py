"""Implementation of Wg750AnalogOut2Ch."""

from typing import ClassVar

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.analog.Int16OutChannel import Int16OutChannel
from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.ModuleSpec import ModuleSpec
from wg750xxx.modules.WagoModule import WagoModule


class Wg750AnalogOut2Ch(WagoModule):
    """1-Kanal Analogausgangsmodul (1-channel analog output module).

    This class represents a Wago 750 analog output module with 2 output channels. It provides the configuration and channel creation logic for the module.
    """

    description: str = '1-Kanal Analogausgangsmodul'
    aliases: ClassVar[list[str]] = ['550', '552', '554', '556', '560', '562', '563', '585']
    display_name: ClassVar[str] = 'AO2'
    spec: ModuleSpec = ModuleSpec(io_type=IOType(output=True), modbus_channels=ModbusChannelSpec(holding=2))

    def create_channels(self) -> None:
        """Create a list of Int16Out channels for each output channel.

        This method initializes and appends an Int16Out channel for each holding register defined in the module specification.
        """
        for i in range(self.spec.modbus_channels['holding']):
            self.append_channel(Int16OutChannel(self.modbus_channels['holding'][i]))
