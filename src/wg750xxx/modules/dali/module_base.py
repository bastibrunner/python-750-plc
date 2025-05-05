"""Dali module base.

This module defines the ModuleBase class for common DALI module operations, including initialization and communication register management.
"""

# pylint: disable=unused-variable,too-many-public-methods
import logging

from .dali_communication import DaliCommunicationRegister

log = logging.getLogger(__name__)


class ModuleBase:
    """Base class for DALI module operations.

    Provides initialization and communication register management for DALI module subclasses.
    """

    def __init__(self, dali_communication_register: DaliCommunicationRegister) -> None:
        """Initialize the DALI module base.

        Args:
            dali_communication_register (DaliCommunicationRegister): The DALI communication register.

        """
        log.debug("Initializing DaliCommands %s", id(self))
        self.dali_communication_register: DaliCommunicationRegister = (
            dali_communication_register
        )
        self.dali_communication_register.read()
