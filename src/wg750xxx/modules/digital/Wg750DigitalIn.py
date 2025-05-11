"""Implementation of Wg750DigitalIn."""

from typing import ClassVar

from wg750xxx.modules.digital.DigitalInChannel import DigitalInChannel
from wg750xxx.modules.WagoModule import WagoModule


class Wg750DigitalIn(WagoModule):
    """750-4xx Digitaleingangsmodul (digital input module).

    This class represents a Wago 750 digital input module. It provides the configuration and channel creation logic for the module.
    """

    description: str = '750-4xx Digitaleingangsmodul'
    aliases: ClassVar[list[str]] = ['DI', '400', '401', '405', '406', '410', '411', '412', '427', '438']
    display_name: ClassVar[str] = '750-4xx'

    def create_channels(self) -> None:
        """Create a list of DigitalIn channels for each input channel.

        This method initializes and appends a DigitalIn channel for each discrete input defined in the module specification.
        """
        for i in range(self.spec.modbus_channels['discrete']):
            self.append_channel(DigitalInChannel(self.modbus_channels['discrete'][i]))
