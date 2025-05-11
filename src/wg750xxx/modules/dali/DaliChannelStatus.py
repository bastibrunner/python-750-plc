"""Implementation of DaliChannelStatus."""

from wg750xxx.modules.dali.DaliChannelBase import DaliChannelBase


class DaliChannelStatus(DaliChannelBase):
    """DALI channel status interface.

    Provides methods for querying status, power supply, lamp failure, version, and other diagnostic information from a DALI channel.
    """

    def get_status(self) -> int:
        """Get the status of the DALI channel.

        Returns:
            int: The status value.

        """
        return self._read_command(144)

    def get_power_supply(self) -> int:
        """Get the power supply status of the DALI channel.

        Returns:
            int: The power supply status value.

        """
        return self._read_command(145)

    def get_lamp_failure(self) -> int:
        """Get the lamp failure status of the DALI channel.

        Returns:
            int: The lamp failure status value.

        """
        return self._read_command(146)

    def get_power_supply_lamp_on(self) -> int:
        """Get the power supply lamp-on status of the DALI channel.

        Returns:
            int: The lamp-on status value.

        """
        return self._read_command(147)

    def get_limit_error(self) -> int:
        """Get the limit error status of the DALI channel.

        Returns:
            int: The limit error status value.

        """
        return self._read_command(148)

    def get_reset_status(self) -> int:
        """Get the reset status of the DALI channel.

        Returns:
            int: The reset status value.

        """
        return self._read_command(149)

    def get_short_address_missing(self) -> int:
        """Get the short address missing status of the DALI channel.

        Returns:
            int: The short address missing status value.

        """
        return self._read_command(150)

    def get_version_number(self) -> int:
        """Get the version number of the DALI channel.

        Returns:
            int: The version number.

        """
        return self._read_command(151)

    def get_dtr_content(self) -> int:
        """Get the DTR (Data Transfer Register) content of the DALI channel.

        Returns:
            int: The DTR content value.

        """
        return self._read_command(152)

    def get_device_type(self) -> int:
        """Get the device type of the DALI channel.

        Returns:
            int: The device type value.

        """
        return self._read_command(153)

    def get_physical_min_value(self) -> int:
        """Get the physical minimum value of the DALI channel.

        Returns:
            int: The physical minimum value.

        """
        return self._read_command(154)

    def get_power_supply_error(self) -> int:
        """Get the power supply error status of the DALI channel.

        Returns:
            int: The power supply error status value.

        """
        return self._read_command(155)
