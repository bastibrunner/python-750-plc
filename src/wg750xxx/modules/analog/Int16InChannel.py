"""Implementation of Int16In."""

from typing import Any

from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError


class Int16InChannel(WagoChannel):
    """16-Bit Analog Input Channel for Wago 750 modules.

    This channel reads signed 16-bit integer values from a Modbus input register.
    """

    platform: str = 'number'
    device_class: str = 'number'
    unit_of_measurement: str = ''
    icon: str = ''
    value_template: str = '{{ value | int }}'

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int16In channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__('Int16 In', *args, **kwargs)

    def read(self) -> int | None:
        """Read the value of the channel from the Modbus input register.

        Returns:
            int | None: The current value, or None if the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            return None
        return self.modbus_channel.read()

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError('Can not write to input channel')
