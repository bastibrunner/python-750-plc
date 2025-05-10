"""Implementation of WagoModuleError."""

class WagoModuleError(Exception):
    """Exception raised for errors related to Wago 750 modules.

    This is the base exception for all module-specific errors in the Wago 750 system. Raise this exception when a module encounters an unrecoverable error or invalid state.
    """
