"""Dali module setup.

This module defines the ModuleSetup class for configuring and managing DALI module parameters, querying addresses, lamp status, and polling settings.
"""

# pylint: disable=unused-variable,too-many-public-methods
import logging

from .dali_communication import DaliInputMessage, DaliOutputMessage
from .misc import dali_response_to_channel_list
from .module_base import ModuleBase

log = logging.getLogger(__name__)


class ModuleSetup(ModuleBase):
    """DALI module setup/configuration interface.

    Provides methods for configuring DALI module parameters, querying short addresses, lamp status, and managing polling settings.
    """

    # Macro Commands

    # 6. Query short address present [0-31]
    # 7. Query short address present [32-63]
    def query_short_address_present(self) -> list[int]:
        """Query which short addresses are present on the DALI bus.

        Returns:
            list[int]: List of present short addresses (0-63).

        """
        channels = []
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x06), response=True
                ),
                offset=0,
            )
        )
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x07), response=True
                ),
                offset=32,
            )
        )
        return channels

    # 8. Abfrage Status Vorschaltgerät [0-31]
    # 9. Abfrage Status Vorschaltgerät [32-63]
    def query_status_psu(self) -> list[int]:
        """Query the status of power supply units (PSU) on the DALI bus.

        Returns:
            list[int]: List of PSU status values.

        """
        channels = []
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x08), response=True
                )
            )
        )
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x09), response=True
                )
            )
        )
        return channels

    # 10. Abfrage Lampenausfall [0-31]
    # 11. Abfrage Lampenausfall [32-63]
    def query_lamp_failure(self) -> None:
        """Query lamp failure status for all DALI channels."""
        channels = []
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x0A), response=True
                )
            )
        )
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x0B), response=True
                )
            )
        )

    # 12. Abfrage Lampenleistung Ein [0-31]
    # 13. Abfrage Lampenleistung Ein [32-63]
    def query_lamp_power_on(self) -> list[int]:
        """Query which lamps are powered on.

        Returns:
            list[int]: List of lamp-on status values.

        """
        channels = []
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x0C), response=True
                )
            )
        )
        channels.extend(
            dali_response_to_channel_list(
                self.dali_communication_register.write(
                    DaliOutputMessage(command_extension=0x0D), response=True
                )
            )
        )
        return channels

    # 14. Einstellung DALI/DSI-Modus und Polling
    def set_dali_dsi_mode_and_polling(self) -> None:
        """Set the DALI/DSI mode and enable polling."""
        self.dali_communication_register.write(
            DaliOutputMessage(command_extension=0x0E, parameter_1=0x01)
        )

    # 15. Reset
    def reset(self) -> None:
        """Reset the DALI module to default configuration."""
        self.dali_communication_register.write(
            DaliOutputMessage(command_extension=0x0F)
        )

    # 16. Save scene value
    def save_scene_value(self, scene_value: int) -> None:
        """Save a scene value to the DALI module.

        Args:
            scene_value (int): The scene value to save.

        """
        self.dali_communication_register.write(
            DaliOutputMessage(command_extension=0x10, parameter_1=scene_value + 0x40)
        )

    # 17. Automatisches Pollen deaktivieren
    def disable_automatic_polling(self) -> None:
        """Disable automatic polling on the DALI module."""
        self.dali_communication_register.write(
            DaliOutputMessage(
                command_extension=0x11, parameter_1=0xFF, parameter_2=0xFF
            )
        )

    # 17. Automatisches Pollen aktivieren
    def enable_automatic_polling(self) -> None:
        """Enable automatic polling on the DALI module."""
        self.dali_communication_register.write(
            DaliOutputMessage(
                command_extension=0x11, parameter_1=0xE8, parameter_2=0x03
            )
        )

    # 21. Abfragen der Level-Poll-Periode
    @property
    def level_poll_period(self) -> DaliInputMessage | None:
        """Get the level poll period for the DALI module.

        Returns:
            DaliInputMessage | None: The current poll period, or None if not set.

        """
        return self.dali_communication_register.write(
            DaliOutputMessage(command_extension=0x16), response=True
        )

    @level_poll_period.setter
    def level_poll_period(self, period: int) -> None:
        """Set the level poll period for the DALI module.

        Args:
            period (int): The poll period to set.

        """
        self.dali_communication_register.write(
            DaliOutputMessage(command_extension=0x15, parameter_1=period)
        )
