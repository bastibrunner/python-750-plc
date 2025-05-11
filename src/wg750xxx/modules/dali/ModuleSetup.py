"""Implementation of ModuleSetup."""

from wg750xxx.modules.dali.DaliInputMessage import DaliInputMessage
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.helpers import dali_response_to_channel_list
from wg750xxx.modules.dali.ModuleBase import ModuleBase


class ModuleSetup(ModuleBase):
    """DALI module setup/configuration interface.

    Provides methods for configuring DALI module parameters, querying short addresses, lamp status, and managing polling settings.
    """

    def query_short_address_present(self) -> list[int]:
        """Query which short addresses are present on the DALI bus.

        Returns:
            list[int]: List of present short addresses (0-63).

        """
        channels = []
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=6), response=True), offset=0))
        channels.extend(dali_response_to_channel_list(self.dali_communication_register.write(DaliOutputMessage(command_extension=7), response=True), offset=32))
        return channels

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

    def set_dali_dsi_mode_and_polling(self) -> None:
        """Set the DALI/DSI mode and enable polling."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=14, parameter_1=1))

    def reset(self) -> None:
        """Reset the DALI module to default configuration."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=15))

    def save_scene_value(self, scene_value: int) -> None:
        """Save a scene value to the DALI module.

        Args:
            scene_value (int): The scene value to save.

        """
        self.dali_communication_register.write(DaliOutputMessage(command_extension=16, parameter_1=scene_value + 64))

    def disable_automatic_polling(self) -> None:
        """Disable automatic polling on the DALI module."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=17, parameter_1=255, parameter_2=255))

    def enable_automatic_polling(self) -> None:
        """Enable automatic polling on the DALI module."""
        self.dali_communication_register.write(DaliOutputMessage(command_extension=17, parameter_1=232, parameter_2=3))

    @property
    def level_poll_period(self) -> DaliInputMessage | None:
        """Get the level poll period for the DALI module.

        Returns:
            DaliInputMessage | None: The current poll period, or None if not set.

        """
        return self.dali_communication_register.write(DaliOutputMessage(command_extension=22), response=True)

    @level_poll_period.setter
    def level_poll_period(self, period: int) -> None:
        """Set the level poll period for the DALI module.

        Args:
            period (int): The poll period to set.

        """
        self.dali_communication_register.write(DaliOutputMessage(command_extension=21, parameter_1=period))
