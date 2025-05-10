"""Implementation of DaliBusError."""

from .dali.DaliError import DaliError


class DaliBusError(DaliError):
    """Exception for DALI bus errors.

    Raised when a communication error occurs on the DALI bus.
    """
