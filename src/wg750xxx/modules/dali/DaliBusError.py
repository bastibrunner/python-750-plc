"""Implementation of DaliBusError."""

from wg750xxx.modules.dali.DaliError import DaliError


class DaliBusError(DaliError):
    """Exception for DALI bus errors.

    Raised when a communication error occurs on the DALI bus.
    """
