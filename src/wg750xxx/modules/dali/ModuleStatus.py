"""Implementation of ModuleStatus."""

from wg750xxx.modules.dali.DaliInputMessage import DaliInputMessage
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.helpers import dali_response_to_channel_list
from wg750xxx.modules.dali.ModuleBase import ModuleBase


class ModuleStatus(ModuleBase):
    """DALI module status interface.

    Provides methods for querying status, lamp failure, power-on state, version, and network status from a DALI module.
    """

    def query_status_psu(self) -> list[int]:
        """Query the status of power supply units (PSU) on the DALI bus.

        Returns:
            list[int]: List of PSU status values.

        """
        channels = []
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=8), response=True)))
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=9), response=True)))
        return channels

    def query_lamp_failure(self) -> None:
        """Query lamp failure status for all DALI channels."""
        channels = []
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=10), response=True)))
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=11), response=True)))

    def query_lamp_power_on(self) -> list[int]:
        """Query which lamps are powered on.

        Returns:
            list[int]: List of lamp-on status values.

        """
        channels = []
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=12), response=True)))
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=13), response=True)))
        return channels

    def query_actual_level_device_56_to_59(self) -> None:
        """Query the actual level for devices 56 to 59."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=19), response=True)

    def query_actual_level_device_60_to_63(self) -> None:
        """Query the actual level for devices 60 to 63."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=20), response=True)

    def query_hard_and_software_version(self) -> DaliInputMessage | None:
        """Query the hardware and software version of the DALI module.

        Returns:
            DaliInputMessage | None: The version information, or None if not available.

        """
        return self.dali_communication_register.write(DaliOutputMessage(command_extension=23), response=True)

    def query_network_status(self) -> DaliInputMessage | None:
        """Query the network status of the DALI module.

        Returns:
            DaliInputMessage | None: The network status information, or None if not available.

        """
        return self.dali_communication_register.write(DaliOutputMessage(command_extension=54), response=True)
