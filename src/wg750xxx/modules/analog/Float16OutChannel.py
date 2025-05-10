"""Implementation of Float16Out."""

from typing import Any

from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError


class Float16OutChannel(WagoChannel):
    """Float16 Analog Output Channel for Wago 750 modules.

    This channel writes 16-bit floating point values to a Modbus holding register.
    """

    platform: str = 'number'
    device_class: str = 'number'
    unit_of_measurement: str = ''
    icon: str = ''
    value_template: str = '{{ value | float }}'

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Float16Out channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__('Float16 Out', *args, **kwargs)

    def write(self, value: float) -> None:
        """Write a value to the output channel.

        Args:
            value (float): The value to write to the Modbus channel.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        self.modbus_channel.write(value)

    def read(self) -> float:
        """Read the value of the channel from the Modbus holding register.

        Returns:
            float: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        return float(self.modbus_channel.read())
