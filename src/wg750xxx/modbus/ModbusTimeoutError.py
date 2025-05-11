"""Implementation of ModbusTimeoutError."""

from wg750xxx.modbus.ModbusException import ModbusException


class ModbusTimeoutError(ModbusException):
    """Exception for timeout errors during Modbus operations.

    Raised when a Modbus operation exceeds the allowed time limit.
    """
