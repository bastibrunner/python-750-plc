"""Implementation of ModbusCommunicationError."""

from .ModbusException import ModbusException


class ModbusCommunicationError(ModbusException):
    """Exception for communication errors during Modbus operations.

    Raised when there is a failure in data transmission or reception over Modbus.
    """
