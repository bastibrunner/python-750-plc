# pylint: disable=unused-variable,too-many-public-methods
"""Dali channel.

This module defines DaliChannel and AsyncDaliChannel for DALI lighting control, including synchronous and asynchronous operations.
"""

from typing import Any, Optional

from wg750xxx.const import DEFAULT_SCAN_INTERVAL
from wg750xxx.modules.channel import ChannelConfig, WagoChannel
from wg750xxx.modules.dali.channel_setup import DaliChannelSetup

from .channel_commands import DaliChannelCommands
from .channel_status import DaliChannelStatus
from .dali_communication import (
    AsyncDaliCommunicationRegister,
    DaliCommunicationRegister,
)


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

    platform: str = "light"
    device_class: str = "brightness"
    unit_of_measurement: str = "%"
    icon: str = "mdi:brightness"
    value_template: str = "{{ value | int}}"

    def __init__(
        self,
        dali_address: int,
        dali_communication_register: DaliCommunicationRegister,
        **kwargs: Any,
    ) -> None:
        """Initialize a DaliChannel instance.

        Args:
            dali_address (int): The DALI short address for this channel (0-63).
            dali_communication_register (DaliCommunicationRegister): The communication register for DALI bus access.
            **kwargs: Additional keyword arguments for WagoChannel.

        """
        self.dali_address = dali_address
        self.channel_type = "Dali"
        super().__init__(
            dali_address=dali_address,
            dali_communication_register=dali_communication_register,
            channel_type=self.channel_type,
            **kwargs,
        )
        self.status: DaliChannelStatus = DaliChannelStatus(
            self.dali_address, self.dali_communication_register
        )
        self.setup: DaliChannelSetup = DaliChannelSetup(
            self.dali_address, self.dali_communication_register
        )
        self.commands: DaliChannelCommands = DaliChannelCommands(
            self.dali_address, self.dali_communication_register
        )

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

    def read(self, update: bool = False) -> int:
        """Read the brightness value of the DALI channel.

        Args:
            update (bool, optional): Ignored for DALI channels; always reads from the bus. Defaults to False.

        Returns:
            int: The current brightness value.

        """
        if update:
            pass  # Update has no effect on Dali since we always read the value from the bus
        return self.brightness

    def write(self, value: int, update: bool = False) -> None:
        """Write a brightness value to the DALI channel.

        Args:
            value (int): The brightness value to set (0-254).
            update (bool, optional): Ignored for DALI channels. Defaults to False.

        """
        if update:
            pass  # Update has no effect on Dali since we always write the value directly to the bus
        self.brightness = value

    def __str__(self) -> str:
        """Return a human-readable string representation of the DaliChannel.

        Returns:
            str: String in the format 'Dali <address>'.

        """
        return f"{self.channel_type} {self.dali_address}"

    def __repr__(self) -> str:
        """Return a detailed string representation of the DaliChannel instance.

        Returns:
            str: String with class name, id, and address.

        """
        return f"{self.__class__} object with id {hex(id(self))} ({self.channel_type} {self.dali_address})"


class AsyncDaliChannel(DaliChannel):
    """Asynchronous version of DaliChannel using AsyncDaliCommunicationRegister.

    This class provides coroutine methods for reading and writing brightness asynchronously.

    Args:
        dali_address (int): The DALI short address for this channel (0-63).
        dali_communication_register (AsyncDaliCommunicationRegister): The async communication register for DALI bus access.
        update_interval (Optional[int]): Optional polling interval in seconds.

    """

    def __init__(self, dali_address: int, dali_communication_register: AsyncDaliCommunicationRegister, update_interval: Optional[int] = None) -> None:
        """Initialize the AsyncDaliChannel with DALI address, communication register, and optional update interval.

        Args:
            dali_address (int): The DALI short address for this channel (0-63).
            dali_communication_register (AsyncDaliCommunicationRegister): The async communication register for DALI bus access.
            update_interval (Optional[int]): Optional polling interval in seconds.

        """
        super().__init__(
            dali_address=dali_address,
            dali_communication_register=dali_communication_register,
        )
        self.dali_address = dali_address
        self.dali_communication_register: AsyncDaliCommunicationRegister = dali_communication_register  # type: ignore[assignment]
        self.channel_type = "Dali"
        self.update_interval = update_interval or DEFAULT_SCAN_INTERVAL
        self._config = ChannelConfig(
            type=self.channel_type,
            platform=self.platform,
            device_class=self.device_class,
            unit_of_measurement=self.unit_of_measurement,
            icon=self.icon,
            value_template=self.value_template,
            update_interval=self.update_interval,
        )
        # Add any other async-specific initialization if needed

    async def read_brightness(self) -> int:
        """Asynchronously read the brightness value from the DALI channel.

        Returns:
            int: The current brightness value.

        Raises:
            NotImplementedError: If the method is not implemented.

        """
        # Example async method for reading brightness
        # Replace with actual async DALI/Modbus logic as needed
        # await self.dali_communication_register.read() or similar
        raise NotImplementedError("Implement async DALI read logic here.")

    async def write_brightness(self, value: int) -> None:
        """Asynchronously write the brightness value to the DALI channel.

        Args:
            value (int): The brightness value to set (0-254).

        Raises:
            NotImplementedError: If the method is not implemented.

        """
        # Example async method for writing brightness
        # await self.dali_communication_register.write(...)
        raise NotImplementedError("Implement async DALI write logic here.")
