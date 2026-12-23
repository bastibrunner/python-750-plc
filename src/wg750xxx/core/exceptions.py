"""Exceptions of the core."""


class ModbusError(Exception):
    """Base class for all errors of the Modbus client."""


class ModbusConnectionError(ModbusError):
    """The controller is not reachable or did not answer.

    After a failed write it is unknown whether the controller applied it.
    """


class ModbusResponseError(ModbusError):
    """The controller rejected a request or sent an unusable answer."""


class DiscoveryError(ModbusError):
    """The modules of the controller are not supported or have changed."""


class DaliError(Exception):
    """The DALI module reported an error, for example a short circuit of the bus."""


class DaliTimeoutError(DaliError, TimeoutError):
    """The DALI module did not confirm a command. It may still be executed."""


class DaliNoAnswerError(DaliError):
    """No lamp has answered a query. For yes/no questions this means no."""
