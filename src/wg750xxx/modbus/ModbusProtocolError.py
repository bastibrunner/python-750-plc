"""Implementation of ModbusProtocolError."""

from wg750xxx.modbus.ModbusException import ModbusException


class ModbusProtocolError(ModbusException):
    """Exception for protocol errors during Modbus operations.

    Raised when a Modbus message does not conform to the expected protocol format or rules.
    """
