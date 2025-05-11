"""Implementation of DaliGenError."""

from wg750xxx.modules.dali.DaliError import DaliError


class DaliGenError(DaliError):
    """Exception for general DALI errors.

    Raised for general or unspecified DALI errors not covered by other exception types.
    """
