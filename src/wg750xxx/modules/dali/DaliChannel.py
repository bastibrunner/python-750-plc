"""Implementation of DaliChannel."""

from typing import Any

from wg750xxx.modules.dali.DaliChannelCommands import DaliChannelCommands
from wg750xxx.modules.dali.DaliChannelSetup import DaliChannelSetup
from wg750xxx.modules.dali.DaliChannelStatus import DaliChannelStatus
from wg750xxx.modules.dali.DaliCommunicationRegister import DaliCommunicationRegister
from wg750xxx.modules.WagoChannel import WagoChannel


class DaliChannel(DaliChannelCommands, WagoChannel):
    """Represents a DALI channel with full control and status functionality.

    This class provides methods to read and write brightness, access DALI-specific status and setup, and interact with the DALI bus via a communication register.

    Args:
        dali_address (int): The DALI short address for this channel (0-63).
        dali_communication_register (DaliCommunicationRegister): The communication register for DALI bus access.
        **kwargs: Additional keyword arguments for WagoChannel.

    Attributes:
        dali_address (int): The DALI address of the channel.
        channel_type (str): The type of the channel ("Dali").
        status (DaliChannelStatus): Status interface for the channel.
        setup (DaliChannelSetup): Setup/configuration interface for the channel.
        commands (DaliChannelCommands): Command interface for the channel.

    """

    platform: str = 'light'
    device_class: str = 'brightness'
    unit_of_measurement: str = '%'
    icon: str = 'mdi:brightness'
    value_template: str = '{{ value | int}}'

    def __init__(self, dali_address: int, dali_communication_register: DaliCommunicationRegister, **kwargs: Any) -> None:
        """Initialize a DaliChannel instance.

        Args:
            dali_address (int): The DALI short address for this channel (0-63).
            dali_communication_register (DaliCommunicationRegister): The communication register for DALI bus access.
            **kwargs: Additional keyword arguments for WagoChannel.

        """
        self.dali_address = dali_address
        self.channel_type = 'Dali'
        super().__init__(dali_address=dali_address, dali_communication_register=dali_communication_register, channel_type=self.channel_type, **kwargs)
        self.status: DaliChannelStatus = DaliChannelStatus(self.dali_address, self.dali_communication_register)
        self.setup: DaliChannelSetup = DaliChannelSetup(self.dali_address, self.dali_communication_register)
        self.commands: DaliChannelCommands = DaliChannelCommands(self.dali_address, self.dali_communication_register)

    @property
    def brightness(self) -> int:
        """Get the current brightness value from the DALI channel.

        Returns:
            int: The current brightness value (0-254).

        """
        return self.commands.get_current_value()

    @brightness.setter
    def brightness(self, value: int) -> None:
        """Set the brightness value for the DALI channel.

        Args:
            value (int): The brightness value to set (0-254).

        """
        self.commands.set_brightness(value)

    def read(self, update: bool=False) -> int:
        """Read the brightness value of the DALI channel.

        Args:
            update (bool, optional): Ignored for DALI channels; always reads from the bus. Defaults to False.

        Returns:
            int: The current brightness value.

        """
        if update:
            pass
        return self.brightness

    def write(self, value: int, update: bool=False) -> None:
        """Write a brightness value to the DALI channel.

        Args:
            value (int): The brightness value to set (0-254).
            update (bool, optional): Ignored for DALI channels. Defaults to False.

        """
        if update:
            pass
        self.brightness = value

    def __str__(self) -> str:
        """Return a human-readable string representation of the DaliChannel.

        Returns:
            str: String in the format 'Dali <address>'.

        """
        return f'{self.channel_type} {self.dali_address}'

    def __repr__(self) -> str:
        """Return a detailed string representation of the DaliChannel instance.

        Returns:
            str: String with class name, id, and address.

        """
        return f'{self.__class__} object with id {hex(id(self))} ({self.channel_type} {self.dali_address})'
