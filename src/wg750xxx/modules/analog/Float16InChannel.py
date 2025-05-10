"""Implementation of Float16In."""

from typing import Any

from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError


class Float16In(WagoChannel):
    """Float16 Analog Input Channel for Wago 750 modules.

    This channel reads 16-bit floating point values from a Modbus input register.
    """

    platform: str = 'number'
    device_class: str = 'number'
    unit_of_measurement: str = ''
    icon: str = ''
    value_template: str = '{{ value | float }}'

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Float16In channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__('Float16 In', *args, **kwargs)

    def read(self) -> float:
        """Read the value of the channel from the Modbus input register.

        Returns:
            float: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        return float(self.modbus_channel.read())

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError('Can not write to input channel')
