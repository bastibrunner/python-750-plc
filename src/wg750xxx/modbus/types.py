"""Module for handling Modbus communication and channel types for WAGO 750 series I/O modules."""
from typing import Literal

ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']
ModbusBits = list[bool]
AddressDict = dict[ModbusChannelType, int]
ModbusChannelState = int | bool
