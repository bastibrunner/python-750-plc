"""Implementation of ModuleCommands."""

import logging

from wg750xxx.modules.dali.DaliCommunicationRegister import DaliCommunicationRegister
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage

log = logging.getLogger(__name__)

class ModuleCommands:
    """DALI module command interface.

    Provides methods for sending module-level DALI commands, such as device-type specific operations.
    """

    def __init__(self, dali_communication_register: DaliCommunicationRegister) -> None:
        """Initialize the DALI module command interface.

        Args:
            dali_communication_register (DaliCommunicationRegister): The DALI communication register.

        """
        log.debug('Initializing DaliCommands %s', id(self))
        self.dali_communication_register: DaliCommunicationRegister = dali_communication_register
        self.dali_communication_register.read()

    def send_device_type_specific_dali_commands(self) -> None:
        """Send device type specific DALI commands to the module."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=18))
