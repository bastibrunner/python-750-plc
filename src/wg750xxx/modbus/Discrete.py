"""Implementation of Discrete."""

import logging
from typing import ClassVar, Literal

from wg750xxx.modbus.ModbusChannel import ModbusChannel

log = logging.getLogger(__name__)
ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class Discrete(ModbusChannel):
    """Class for representing a Modbus discrete input."""

    channel_type: ClassVar[ModbusChannelType] = 'discrete'

    def read(self, update: bool=False) -> bool:
        """Read the state of the discrete input."""
        log.debug('Reading discrete input at address 0x%s', f'{self.address:04x}')
        return self.modbus_connection.read_discrete_input(self.address, update)

    def write(self, value: bool) -> None:
        """Write the state of the discrete input."""
        raise ValueError('Can not write to discrete channel')
