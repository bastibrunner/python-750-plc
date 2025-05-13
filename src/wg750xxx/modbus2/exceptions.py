"""Custom exceptions for Modbus module."""

class ModbusError(Exception):
    """Base exception for all Modbus-related errors."""



class ModbusConnectionError(ModbusError):
    """Raised when there is a connection error with the Modbus device."""



class ModbusTimeoutError(ModbusError):
    """Raised when a Modbus operation times out."""



class ModbusBufferError(ModbusError):
    """Raised when there is an error with the Modbus buffer or data access."""



class ModbusCallbackError(ModbusError):
    """Raised when a callback or observer operation fails."""


