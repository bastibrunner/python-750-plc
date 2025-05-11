"""Implementation of AsyncDaliChannel."""

from typing import Optional

from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL
from wg750xxx.modules.dali.AsyncDaliCommunicationRegister import (
    AsyncDaliCommunicationRegister,
)
from wg750xxx.modules.dali.DaliChannel import DaliChannel


class AsyncDaliChannel(DaliChannel):
    """Asynchronous version of DaliChannel using AsyncDaliCommunicationRegister.

    This class provides coroutine methods for reading and writing brightness asynchronously.

    Args:
        dali_address (int): The DALI short address for this channel (0-63).
        dali_communication_register (AsyncDaliCommunicationRegister): The async communication register for DALI bus access.
        update_interval (Optional[int]): Optional polling interval in seconds.

    """

    def __init__(self, dali_address: int, dali_communication_register: AsyncDaliCommunicationRegister, update_interval: Optional[int]=None) -> None:
        """Initialize the AsyncDaliChannel with DALI address, communication register, and optional update interval.

        Args:
            dali_address (int): The DALI short address for this channel (0-63).
            dali_communication_register (AsyncDaliCommunicationRegister): The async communication register for DALI bus access.
            update_interval (Optional[int]): Optional polling interval in seconds.

        """
        super().__init__(dali_address=dali_address, dali_communication_register=dali_communication_register)
        self.dali_address = dali_address
        self.dali_communication_register: AsyncDaliCommunicationRegister = dali_communication_register
        self.channel_type = 'Dali'
        self.update_interval = update_interval or DEFAULT_SCAN_INTERVAL
        self._config = ChannelConfig(type=self.channel_type, platform=self.platform, device_class=self.device_class, unit_of_measurement=self.unit_of_measurement, icon=self.icon, value_template=self.value_template, update_interval=self.update_interval)

    async def read_brightness(self) -> int:
        """Asynchronously read the brightness value from the DALI channel.

        Returns:
            int: The current brightness value.

        Raises:
            NotImplementedError: If the method is not implemented.

        """
        raise NotImplementedError('Implement async DALI read logic here.')

    async def write_brightness(self, value: int) -> None:
        """Asynchronously write the brightness value to the DALI channel.

        Args:
            value (int): The brightness value to set (0-254).

        Raises:
            NotImplementedError: If the method is not implemented.

        """
        raise NotImplementedError('Implement async DALI write logic here.')
