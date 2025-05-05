"""Dali channel commands.

This module defines the DaliChannelCommands class for sending DALI commands to a channel, including brightness, scene, and WAGO-specific operations.
"""

# pylint: disable=unused-variable,too-many-public-methods

from .channel_base import DaliChannelBase
from .dali_communication import DaliOutputMessage
from .misc import check_value_range


class DaliChannelCommands(DaliChannelBase):
    """DALI channel command interface.

    Provides methods for sending standard and WAGO-specific DALI commands to a channel, including brightness control and scene management.
    """

    # Dali Commands DIN IEC 60929

    # 0. Power off
    def power_off(self) -> None:
        """Power off the DALI channel."""
        self._send_command(0b00000000)

    # 1. Increase brightness
    def increase_brightness(self) -> None:
        """Increase the brightness of the DALI channel."""
        self._send_command(0b00000001)

    # 2. Decrease brightness
    def decrease_brightness(self) -> None:
        """Decrease the brightness of the DALI channel."""
        self._send_command(0b00000010)

    # 3. Increase brightness one step
    def increase_brightness_step(self) -> None:
        """Increase the brightness of the DALI channel by one step."""
        self._send_command(0b00000011)

    # 4. Decrease brightness step
    def decrease_brightness_step(self) -> None:
        """Decrease the brightness of the DALI channel by one step."""
        self._send_command(0b00000100)

    # 7. Decrease brightness and power off
    def decrease_brightness_and_power_off(self) -> None:
        """Decrease brightness and power off the DALI channel."""
        self._send_command(0b00000111)

    # 8. Power on and increase brightness
    def power_on_and_increase_brightness(self) -> None:
        """Power on the DALI channel and increase brightness."""
        self._send_command(0b00001000)

    # 16-31. Go to scene
    def go_to_scene(self, scene: int) -> None:
        """Go to a specific DALI scene.

        Args:
            scene (int): The scene number (1-16).

        Raises:
            ValueError: If the scene number is out of range.

        """
        check_value_range(scene, 1, 16, "scene")
        self._send_command(0b00010000 + scene)

    # 160. Get current value
    def get_current_value(self) -> int:
        """Get the current value from the DALI channel.

        Returns:
            int: The current value.

        """
        return self._read_command(0b10100000)

    # 999. WAGO specific: Direct brightness control
    def set_brightness(self, brightness: int) -> None:
        """Set the brightness of the DALI channel.

        Args:
            brightness (int): The brightness value (0-254).

        Raises:
            ValueError: If the brightness value is out of range.

        """
        check_value_range(brightness, 0, 254, "brightness")
        self.dali_communication_register.write(
            DaliOutputMessage(dali_address=self.dali_address, brightness=brightness)
        )

    # Macro Commands
