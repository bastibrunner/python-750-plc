"""Implementation of ModuleSpec."""

from dataclasses import dataclass

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modules.IOType import IOType


@dataclass
class ModuleSpec:
    """Module specification for a Wago module.

    Attributes:
        modbus_channels (ModbusChannelSpec): The Modbus channel specification for the module.
        io_type (IOType): The IO type of the module.
        module_type (str): The type of the module as a string.

    """

    modbus_channels: ModbusChannelSpec = ModbusChannelSpec()
    io_type: IOType = IOType()
    module_type: str = 'None'
