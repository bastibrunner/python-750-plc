"""Exceptions for the modbus package."""


class ModbusException(Exception):
    """Base exception for the modbus package.

    This exception is the parent for all custom Modbus-related errors. Catch this to handle any Modbus-specific exception.
    """


class ModbusConnectionError(ModbusException):
    """Exception for errors related to the Modbus connection.

    Raised when a connection to the Modbus server cannot be established or is lost.
    """


class ModbusTimeoutError(ModbusException):
    """Exception for timeout errors during Modbus operations.

    Raised when a Modbus operation exceeds the allowed time limit.
    """


class ModbusCommunicationError(ModbusException):
    """Exception for communication errors during Modbus operations.

    Raised when there is a failure in data transmission or reception over Modbus.
    """


class ModbusProtocolError(ModbusException):
    """Exception for protocol errors during Modbus operations.

    Raised when a Modbus message does not conform to the expected protocol format or rules.
    """
