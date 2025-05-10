"""Implementation of DigitalOut."""

from typing import Any

from wg750xxx.modbus.Coil import Coil
from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError


class DigitalOutChannel(WagoChannel):
    """Digital Output Channel for Wago 750 modules.

    This channel writes boolean values to a Modbus coil register.
    """

    platform: str = 'switch'
    device_class: str = 'switch'
    unit_of_measurement: str = ''
    icon: str = 'mdi:binary'
    value_template: str = '{{ value | bool }}'

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the digital output channel.

        Args:
            *args: The arguments to pass to the superclass.
            **kwargs: The keyword arguments to pass to the superclass.

        Raises:
            TypeError: If the modbus_channel is not a Coil.

        """
        super().__init__('Digital Out', *args, **kwargs)
        if not isinstance(self.modbus_channel, Coil):
            raise TypeError('modbus_channel must be a Coil')

    def write(self, value: Any) -> None:
        """Write a value to the digital output channel.

        Args:
            value (Any): The value to write to the Modbus channel.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        self.modbus_channel.write(value)

    def read(self) -> bool:
        """Read the state of the digital output channel.

        Returns:
            bool: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        return bool(self.modbus_channel.read())
