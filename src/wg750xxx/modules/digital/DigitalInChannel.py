"""Implementation of DigitalIn."""

from typing import Any, Self

from wg750xxx.modbus.Discrete import Discrete
from wg750xxx.modules.WagoChannel import WagoChannel
from wg750xxx.modules.WagoModuleError import WagoModuleError

from .EventButtonChannel import EventButtonChannel


class DigitalInChannel(WagoChannel):
    """Digital Input Channel for Wago 750 modules.

    This channel reads boolean values from a Modbus discrete input register.
    """

    platform: str = 'binary_sensor'
    device_class: str = 'binary_sensor'
    unit_of_measurement: str = ''
    icon: str = 'mdi:binary'
    value_template: str = '{{ value | bool }}'

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the digital input channel.

        Args:
            *args: The arguments to pass to the superclass.
            **kwargs: The keyword arguments to pass to the superclass.

        Raises:
            TypeError: If the modbus_channel is not a Discrete.

        """
        super().__init__('Digital In', *args, **kwargs)
        if not isinstance(self.modbus_channel, Discrete):
            raise TypeError('modbus_channel must be a Discrete')

    def get_instance(self) -> Self | EventButtonChannel:
        """Get an instance of the channel, returning an EventButtonChannel if the device_class is 'event_button'.

        Returns:
            DigitalInChannel | EventButtonChannel: The appropriate channel instance.

        """
        if self.config.device_class == 'event_button':
            return EventButtonChannel(self.modbus_channel, self.config)
        return self

    def read(self) -> str | bool | None:
        """Read the state of the digital input channel.

        Returns:
            str | bool | None: The current value, or None if the Modbus channel is not set.

        Raises:
            WagoModuleError: If the Modbus channel is not set or the value is not a bool.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f'Modbus channel not set for {self.name}')
        r = self.modbus_channel.read()
        if not isinstance(r, bool):
            raise WagoModuleError(f'Read value {r} is not a bool')
        return r

    def write(self, value: Any) -> None:
        """Attempt to write a value to the digital input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError('Can not write to input channel')
