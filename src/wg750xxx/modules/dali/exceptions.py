"""Exceptions for the DALI module.

This module defines custom exceptions for DALI-related errors, including actor, frame, bus, and general errors.
"""


class DaliError(Exception):
    """Base exception for DALI-related errors.

    This exception is the parent for all custom DALI errors. Catch this to handle any DALI-specific exception.
    """


class DaliActorError(DaliError):
    """Exception for DALI actor errors.

    Raised when a DALI actor (e.g., ballast or driver) reports an error condition.
    """


class DaliFrameError(DaliError):
    """Exception for DALI frame errors.

    Raised when a DALI frame is malformed or does not conform to protocol expectations.
    """


class DaliBusError(DaliError):
    """Exception for DALI bus errors.

    Raised when a communication error occurs on the DALI bus.
    """


class DaliGenError(DaliError):
    """Exception for general DALI errors.

    Raised for general or unspecified DALI errors not covered by other exception types.
    """
