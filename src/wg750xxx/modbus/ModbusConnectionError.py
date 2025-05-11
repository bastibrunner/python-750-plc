"""Implementation of ModbusConnectionError."""

from wg750xxx.modbus.ModbusException import ModbusException


class ModbusConnectionError(ModbusException):
    """Exception for errors related to the Modbus connection.

    Raised when a connection to the Modbus server cannot be established or is lost.
    """
