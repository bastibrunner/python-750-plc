"""Implementation of Holding."""

import logging
from typing import ClassVar, Literal

from wg750xxx.modbus.ModbusChannel import ModbusChannel
from wg750xxx.modbus.Words import Words

log = logging.getLogger(__name__)
ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class Holding(ModbusChannel):
    """Class for representing a Modbus holding register."""

    channel_type: ClassVar[ModbusChannelType] = 'holding'

    def read(self, update: bool=False) -> int:
        """Read the state of the holding register."""
        log.debug('Reading holding register at address 0x%s', f'{self.address:04x}')
        return self.modbus_connection.read_holding_register(self.address, update)

    def read_lsb(self, update: bool=False) -> int:
        """Read the least significant byte of the input register."""
        log.debug('Reading LSB of holding register at address 0x%s', f'{self.address:04x}')
        return int(self.modbus_connection.read_holding_register(self.address, update)) & 255

    def read_msb(self, update: bool=False) -> int:
        """Read the most significant byte of the input register."""
        log.debug('Reading MSB of holding register at address 0x%s', f'{self.address:04x}')
        return (int(self.modbus_connection.read_holding_register(self.address, update)) & 65280) >> 8

    def write(self, value: int) -> None:
        """Write the state of the holding register."""
        log.debug('Writing holding register at address 0x%s Value: 0x%s(%s)', f'{self.address:04x}', f'{value:04x}', f'0b{value:016b}')
        self.modbus_connection.write_registers(self.address, Words([value]))

    def write_lsb(self, value: int) -> None:
        """Write the least significant byte of the holding register."""
        log.debug('Writing LSB of holding register at address 0x%s Value: 0x%s(%s)', f'{self.address:04x}', f'{value:02x}', f'0b{value:08b}')
        msb = int(self.read_msb(update=True))
        self.modbus_connection.write_registers(self.address, Words([msb << 8 | value]))

    def write_msb(self, value: int) -> None:
        """Write the most significant byte of the holding register."""
        lsb = int(self.read_lsb(update=True))
        log.debug('Writing MSB of holding register at address 0x%s Value: 0x%s(%s)', f'{self.address:04x}', f'{value:02x}', f'0b{value:08b}')
        self.modbus_connection.write_registers(self.address, Words([value << 8 | lsb]))
