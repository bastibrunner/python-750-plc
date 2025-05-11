"""Implementation of Coil."""

import logging
from typing import ClassVar, Literal

from wg750xxx.modbus.ModbusChannel import ModbusChannel

log = logging.getLogger(__name__)
ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class Coil(ModbusChannel):
    """Class for representing a Modbus coil."""

    channel_type: ClassVar[ModbusChannelType] = 'coil'

    def read(self, update: bool=False) -> bool:
        """Read the state of the coil."""
        log.debug('Reading coil at address 0x%s', f'{self.address:04x}')
        return self.modbus_connection.read_coil(self.address, update)

    def write(self, value: bool) -> None:
        """Write the state of the coil."""
        log.debug('Writing coil at address 0x%s Value: %s', f'{self.address:04x}', value)
        self.modbus_connection.write_coil(self.address, value)
