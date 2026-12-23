"""Implementation of DaliChannelCommands."""

from wg750xxx.modules.dali.DaliChannelBase import DaliChannelBase
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.helpers import check_value_range


class DaliChannelCommands(DaliChannelBase):
    """DALI channel command interface.

    Provides methods for sending standard and WAGO-specific DALI commands to a channel, including brightness control and scene management.
    """

    def power_off(self) -> None:
        """Power off the DALI channel."""
        self._send_command(0)

    def increase_brightness(self) -> None:
        """Increase the brightness of the DALI channel."""
        self._send_command(1)

    def decrease_brightness(self) -> None:
        """Decrease the brightness of the DALI channel."""
        self._send_command(2)

    def increase_brightness_step(self) -> None:
        """Increase the brightness of the DALI channel by one step."""
        self._send_command(3)

    def decrease_brightness_step(self) -> None:
        """Decrease the brightness of the DALI channel by one step."""
        self._send_command(4)

    def decrease_brightness_and_power_off(self) -> None:
        """Decrease brightness and power off the DALI channel."""
        self._send_command(7)

    def power_on_and_increase_brightness(self) -> None:
        """Power on the DALI channel and increase brightness."""
        self._send_command(8)

    def go_to_scene(self, scene: int) -> None:
        """Go to a specific DALI scene.

        Args:
            scene (int): The scene number (0-15).

        Raises:
            ValueError: If the scene number is out of range.

        """
        check_value_range(scene, 0, 15, 'scene')
        self._send_command(16 + scene)

    def get_current_value(self) -> int:
        """Get the current value from the DALI channel.

        Returns:
            int: The current value.

        """
        return self._read_command(160)

    def set_brightness(self, brightness: int) -> None:
        """Set the brightness of the DALI channel.

        Args:
            brightness (int): The brightness value (0-254).

        Raises:
            ValueError: If the brightness value is out of range.

        """
        check_value_range(brightness, 0, 254, 'brightness')
        self.dali_communication_register.write(DaliOutputMessage(dali_address=self.dali_address, brightness=brightness))
