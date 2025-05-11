"""Implementation of Wg750DigitalOut."""

from typing import ClassVar

from wg750xxx.modules.digital.DigitalOutChannel import DigitalOutChannel
from wg750xxx.modules.WagoModule import WagoModule


class Wg750DigitalOut(WagoModule):
    """750-5xx Digitalausgangsmodul (digital output module).

    This class represents a Wago 750 digital output module. It provides the configuration and channel creation logic for the module.
    """

    description: str = '750-5xx Digitalausgangsmodul'
    aliases: ClassVar[list[str]] = ['DO']
    display_name: ClassVar[str] = '750-5xx'

    def create_channels(self) -> None:
        """Create a list of DigitalOut channels for each output channel.

        This method initializes and appends a DigitalOut channel for each coil defined in the module specification.
        """
        for i in range(self.spec.modbus_channels['coil']):
            self.append_channel(DigitalOutChannel(self.modbus_channels['coil'][i]))
