"""Implementation of Int8Out."""

from typing import Any, Literal

from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError

BytePosition = Literal['MSB', 'LSB']

class Int8OutChannel(WagoChannel):
    """8-Bit Analog Output Channel for Wago 750 modules.

    This channel writes unsigned 8-bit integer values to either the MSB or LSB of a Modbus holding register.
    """

    platform: str = 'number'
    device_class: str = 'number'
    unit_of_measurement: str = ''
    icon: str = ''
    value_template: str = '{{ value | int }}'

    def __init__(self, byte_position: BytePosition, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int8Out channel.

        Args:
            byte_position (Literal["MSB", "LSB"]): Which byte to write to in the register.
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__('Int8 Out', *args, **kwargs)
        self.byte_position = byte_position

    def write(self, value: int) -> None:
        """Write a value to the output channel.

        Args:
            value (int): The value to write (0-255).

        Raises:
            AssertionError: If the value is not an integer between 0 and 255.
            WagoModuleError: If the Modbus channel is not set.

        """
        assert isinstance(value, int) and 0 <= value <= 255, 'Value must be an integer between 0 and 255'
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        if self.byte_position == 'LSB':
            self.modbus_channel.write_lsb(value)
        else:
            self.modbus_channel.write_msb(value)

    def read(self) -> int:
        """Read the value of the channel from the specified byte of the Modbus holding register.

        Returns:
            int: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        return self.modbus_channel.read_lsb() if self.byte_position == 'LSB' else self.modbus_channel.read_msb()
