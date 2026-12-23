"""Implementation of DaliChannelSetup."""

from wg750xxx.modules.dali.DaliChannelBase import DaliChannelBase
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.helpers import check_value_range, iterate_bits


class DaliChannelSetup(DaliChannelBase):
    """DALI channel setup/configuration interface.

    Provides methods for configuring DALI channel parameters, managing scenes and groups, and performing address operations.
    """

    def get_current_max_value(self) -> int:
        """Get the current maximum value for the DALI channel.

        Returns:
            int: The current maximum value.

        """
        self._send_command(5)
        return self.dali_communication_register.read().dali_response

    def get_current_min_value(self) -> None:
        """Get the current minimum value for the DALI channel."""
        self._send_command(6)

    def reset(self) -> None:
        """Reset the DALI channel to default configuration."""
        self._send_config_command(32)

    def save_current_value_to_dtr(self) -> None:
        """Save the current value to the DTR (Data Transfer Register)."""
        self._send_config_command(33)

    def save_dtr_to_max_value(self) -> None:
        """Save the DTR value as the maximum value for the DALI channel."""
        self._send_config_command(42)

    def save_dtr_to_min_value(self) -> None:
        """Save the DTR value as the minimum value for the DALI channel."""
        self._send_config_command(43)

    def save_dtr_to_system_error_value(self) -> None:
        """Save the DTR value as the system error value for the DALI channel."""
        self._send_config_command(44)

    def save_dtr_to_power_on_value(self) -> None:
        """Save the DTR value as the power-on value for the DALI channel."""
        self._send_config_command(45)

    def save_dtr_to_step_time(self) -> None:
        """Save the DTR value as the step time for the DALI channel."""
        self._send_config_command(46)

    def save_dtr_to_step_speed(self) -> None:
        """Save the DTR value as the step speed for the DALI channel."""
        self._send_config_command(47)

    def save_dtr_to_scene(self, scene: int) -> None:
        """Save the DTR value to a specific scene.

        Args:
            scene (int): The scene number (0-15).

        Raises:
            ValueError: If the scene number is out of range.

        """
        check_value_range(scene, 0, 15, 'scene')
        self._send_config_command(64 + scene)

    def remove_from_scene(self, scene: int) -> None:
        """Remove the DALI channel from a specific scene.

        Args:
            scene (int): The scene number (0-15).

        Raises:
            ValueError: If the scene number is out of range.

        """
        check_value_range(scene, 0, 15, 'scene')
        self._send_config_command(80 + scene)

    def add_to_group(self, group: int) -> None:
        """Add the DALI channel to a specific group.

        Args:
            group (int): The group number (0-15).

        Raises:
            ValueError: If the group number is out of range.

        """
        check_value_range(group, 0, 15, 'group')
        self._send_config_command(96 + group)

    def remove_from_group(self, group: int) -> None:
        """Remove the DALI channel from a specific group.

        Args:
            group (int): The group number (0-15).

        Raises:
            ValueError: If the group number is out of range.

        """
        check_value_range(group, 0, 15, 'group')
        self._send_config_command(112 + group)

    def save_dtr_as_short_address(self) -> None:
        """Save the DTR value as the short address for the DALI channel."""
        self._send_config_command(128)

    def get_current_value(self) -> int:
        """Get the current value from the DALI channel.

        Returns:
            int: The current value.

        """
        return self._read_command(160)

    def get_max_value(self) -> int:
        """Get the maximum value from the DALI channel.

        Returns:
            int: The maximum value.

        """
        return self._read_command(161)

    def get_min_value(self) -> int:
        """Get the minimum value from the DALI channel.

        Returns:
            int: The minimum value.

        """
        return self._read_command(162)

    def get_power_on_value(self) -> int:
        """Get the power-on value from the DALI channel.

        Returns:
            int: The power-on value.

        """
        return self._read_command(163)

    def get_system_error_value(self) -> int:
        """Get the system error value from the DALI channel.

        Returns:
            int: The system error value.

        """
        return self._read_command(164)

    def get_step_time_and_speed(self) -> int:
        """Get the step time and speed from the DALI channel.

        Returns:
            int: The step time and speed value.

        """
        return self._read_command(165)

    def get_scene_value(self, scene: int) -> int:
        """Get the value for a specific scene from the DALI channel.

        Args:
            scene (int): The scene number (0-15).

        Returns:
            int: The scene value.

        Raises:
            ValueError: If the scene number is out of range.

        """
        check_value_range(scene, 0, 15, 'scene')
        return self._read_command(176 + scene)

    def get_groups(self) -> list[int]:
        """Get the list of groups the DALI channel belongs to.

        Returns:
            list[int]: The list of group numbers.

        """
        groups = [i for bit, i in iterate_bits(self._read_command(192)) if bit]
        groups.extend([8 + i for bit, i in iterate_bits(self._read_command(193)) if bit])
        return groups

    def get_direct_address(self) -> int:
        """Get the direct address from the DALI channel.

        Returns:
            int: The direct address value.

        """
        high_byte = self._read_command(194)
        middle_byte = self._read_command(195)
        low_byte = self._read_command(196)
        return high_byte << 16 | middle_byte << 8 | low_byte

    def get_application_specific_extension_commands(self, extension_command: int) -> int:
        """Get application-specific extension commands from the DALI channel.

        Args:
            extension_command (int): The extension command code (0-63).

        Returns:
            int: The result of the extension command.

        Raises:
            ValueError: If the extension command is out of range.

        """
        check_value_range(extension_command, 0, 63, 'extension_command')
        return self._read_command(192 + extension_command)

    def set_brightness(self, brightness: int) -> None:
        """Set the brightness of the DALI channel.

        Args:
            brightness (int): The brightness value (0-254).

        Raises:
            ValueError: If the brightness value is out of range.

        """
        check_value_range(brightness, 0, 254, 'brightness')
        self.dali_communication_register.write(DaliOutputMessage(dali_address=self.dali_address, brightness=brightness))

    def save_scene_parameter(self) -> None:
        """Save the current scene parameter for the DALI channel."""
        self._send_extended_command(1)

    def reassignment_short_address(self) -> None:
        """Reassign the short address for the DALI channel."""
        self._send_extended_command(2)

    def delete_short_address(self) -> None:
        """Delete the short address for the DALI channel."""
        self._send_extended_command(3)

    def replace_short_address(self) -> None:
        """Replace the short address for the DALI channel."""
        self._send_extended_command(4)

    def blink_show_address(self, seconds: int) -> None:
        """Blink the DALI channel address for a specified number of seconds.

        Args:
            seconds (int): The number of seconds to blink.

        Raises:
            ValueError: If the seconds value is out of range.

        """
        check_value_range(seconds, 0, 255, 'seconds')
        timeout = seconds + 1
        self._send_extended_command(5, parameter_1=seconds, timeout=timeout)
