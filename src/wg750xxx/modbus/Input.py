"""Implementation of Input."""

import logging
from typing import ClassVar, Literal

from wg750xxx.modbus.ModbusChannel import ModbusChannel

log = logging.getLogger(__name__)
ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class Input(ModbusChannel):
    """Class for representing a Modbus input register."""

    channel_type: ClassVar[ModbusChannelType] = 'input'

    def read(self, update: bool=False) -> int:
        """Read the state of the input register."""
        log.debug('Reading input register at address 0x%s', f'{self.address:04x}')
        return self.modbus_connection.read_input_register(self.address, update)

    def write(self, value: int) -> None:
        """Write a value to the input register."""
        log.debug('Writing input register at address 0x%s Value: 0x%s(%s)', f'{self.address:04x}', f'{value:04x}', f'0b{value:016b}')
        raise ValueError('Can not write to input channel')

    def read_lsb(self, update: bool=False) -> int:
        """Read the least significant byte of the input register."""
        log.debug('Reading LSB of input register at address 0x%s', f'{self.address:04x}')
        return int(self.modbus_connection.read_input_register(self.address, update)) & 255

    def read_msb(self, update: bool=False) -> int:
        """Read the most significant byte of the input register."""
        log.debug('Reading MSB of input register at address 0x%s', f'{self.address:04x}')
        return (int(self.modbus_connection.read_input_register(self.address, update)) & 65280) >> 8
