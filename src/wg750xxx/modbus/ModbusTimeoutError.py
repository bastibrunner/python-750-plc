"""Implementation of ModbusTimeoutError."""

from .ModbusException import ModbusException


class ModbusTimeoutError(ModbusException):
    """Exception for timeout errors during Modbus operations.

    Raised when a Modbus operation exceeds the allowed time limit.
    """
