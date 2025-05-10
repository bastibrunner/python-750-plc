"""Implementation of Int8In."""

from typing import Any, Literal

from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError

BytePosition = Literal['MSB', 'LSB']

class Int8InChannel(WagoChannel):
    """8-Bit Analog Input Channel for Wago 750 modules.

    This channel reads unsigned 8-bit integer values from either the MSB or LSB of a Modbus input register.
    """

    platform: str = 'number'
    device_class: str = 'number'
    unit_of_measurement: str = ''
    icon: str = ''
    value_template: str = '{{ value | int }}'

    def __init__(self, byte_position: BytePosition, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int8In channel.

        Args:
            byte_position (Literal["MSB", "LSB"]): Which byte to read from the register.
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__('Int8 In', *args, **kwargs)
        self.byte_position = byte_position

    def read(self) -> int:
        """Read the value of the channel from the specified byte of the Modbus input register.

        Returns:
            int: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        return self.modbus_channel.read_lsb() if self.byte_position == 'LSB' else self.modbus_channel.read_msb()

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError('Can not write to input channel')
