"""Implementation of DaliFrameError."""

from .dali.DaliError import DaliError


class DaliFrameError(DaliError):
    """Exception for DALI frame errors.

    Raised when a DALI frame is malformed or does not conform to protocol expectations.
    """
