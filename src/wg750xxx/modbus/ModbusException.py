"""Implementation of ModbusException."""

class ModbusException(Exception):
    """Base exception for the modbus package.

    This exception is the parent for all custom Modbus-related errors. Catch this to handle any Modbus-specific exception.
    """
