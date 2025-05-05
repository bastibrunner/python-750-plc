"""Dali channel status.

This module defines the DaliChannelStatus class for querying status and diagnostic information from a DALI channel.
"""

# pylint: disable=unused-variable,too-many-public-methods

from .channel_base import DaliChannelBase


class DaliChannelStatus(DaliChannelBase):
    """DALI channel status interface.

    Provides methods for querying status, power supply, lamp failure, version, and other diagnostic information from a DALI channel.
    """

    # 144. Get status
    def get_status(self) -> int:
        """Get the status of the DALI channel.

        Returns:
            int: The status value.

        """
        return self._read_command(0b10010000)

    # 145. Get power supply
    def get_power_supply(self) -> int:
        """Get the power supply status of the DALI channel.

        Returns:
            int: The power supply status value.

        """
        return self._read_command(0b10010001)

    # 146. Get lamp failure
    def get_lamp_failure(self) -> int:
        """Get the lamp failure status of the DALI channel.

        Returns:
            int: The lamp failure status value.

        """
        return self._read_command(0b10010010)

    # 147. Get power supply lamp on
    def get_power_supply_lamp_on(self) -> int:
        """Get the power supply lamp-on status of the DALI channel.

        Returns:
            int: The lamp-on status value.

        """
        return self._read_command(0b10010011)

    # 148. Get limit error
    def get_limit_error(self) -> int:
        """Get the limit error status of the DALI channel.

        Returns:
            int: The limit error status value.

        """
        return self._read_command(0b10010100)

    # 149. Get reset status
    def get_reset_status(self) -> int:
        """Get the reset status of the DALI channel.

        Returns:
            int: The reset status value.

        """
        return self._read_command(0b10010101)

    # 150. Get short address missing
    def get_short_address_missing(self) -> int:
        """Get the short address missing status of the DALI channel.

        Returns:
            int: The short address missing status value.

        """
        return self._read_command(0b10010110)

    # 151. Get version number
    def get_version_number(self) -> int:
        """Get the version number of the DALI channel.

        Returns:
            int: The version number.

        """
        return self._read_command(0b10010111)

    def get_dtr_content(self) -> int:
        """Get the DTR (Data Transfer Register) content of the DALI channel.

        Returns:
            int: The DTR content value.

        """
        return self._read_command(0b10011000)

    # 153. Get device type
    def get_device_type(self) -> int:
        """Get the device type of the DALI channel.

        Returns:
            int: The device type value.

        """
        return self._read_command(0b10011001)

    # 154. Get physical min value
    def get_physical_min_value(self) -> int:
        """Get the physical minimum value of the DALI channel.

        Returns:
            int: The physical minimum value.

        """
        return self._read_command(0b10011010)

    # 155. Get power supply error
    def get_power_supply_error(self) -> int:
        """Get the power supply error status of the DALI channel.

        Returns:
            int: The power supply error status value.

        """
        return self._read_command(0b10011011)

    # 156-159. Reserved
