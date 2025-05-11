"""Implementation of DaliActorError."""

from wg750xxx.modules.dali.DaliError import DaliError


class DaliActorError(DaliError):
    """Exception for DALI actor errors.

    Raised when a DALI actor (e.g., ballast or driver) reports an error condition.
    """
