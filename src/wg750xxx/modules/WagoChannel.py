"""Implementation of WagoChannel."""

from collections.abc import Callable
import logging
import time
from typing import Any, Literal, Self

from wg750xxx.modbus.ModbusChannel import ModbusChannel
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL

log = logging.getLogger(__name__)
_UNSET: Any = object()
WagoChannelType = Literal['Digital In', 'Digital Out', 'Counter 16Bit', 'Counter 32Bit', 'Int8 In', 'Int8 Out', 'Int16 In', 'Int16 Out', 'Float16 In', 'Float16 Out', 'Dali']

class WagoChannel:
    """Represents the processed data and logic for a single channel of a Wago Module.

    This class is intended to be subclassed for specific channel types. It manages configuration, Modbus channel association, callbacks, and value change notification.

    Args:
        channel_type (Literal[WagoChannelType]): The type of the channel.
        modbus_channel (Optional[ModbusChannel]): The Modbus channel instance.
        config (Optional[ChannelConfig]): The configuration for the channel.
        channel_index (Optional[int]): The index of the channel within the module.
        on_change_callback (Optional[Callable]): Callback for value changes.
        update_interval (Optional[int]): Minimum interval (ms) between value change notifications.
        module_id (Optional[str]): The ID of the parent module.

    Attributes:
        platform (str): The platform type (default: 'sensor').
        device_class (str): The device class (default: 'temperature').
        unit_of_measurement (str): The unit of measurement (default: '°C').
        icon (str): The icon for the channel (default: 'mdi:thermometer').
        value_template (str): Template for value formatting.
        channel_type (Literal[WagoChannelType]): The type of the channel.
        modbus_channel (Optional[ModbusChannel]): The Modbus channel instance.
        update_interval (Optional[int]): Minimum interval (ms) between value change notifications.
        module_id (Optional[str]): The ID of the parent module.
        channel_index (Optional[int]): The index of the channel within the module.
        _config (ChannelConfig): The configuration object for the channel.
        _on_change_callback (Optional[Callable]): Callback for value changes.

    """

    platform: str = 'sensor'
    device_class: str = 'temperature'
    unit_of_measurement: str = '°C'
    icon: str = 'mdi:thermometer'
    value_template: str = '{{ value | float }}'

    def __init__(self, channel_type: Literal[WagoChannelType], modbus_channel: ModbusChannel | None=None, config: ChannelConfig | None=None, channel_index: int | None=None, on_change_callback: Callable[[Any, Any | None], None] | None=None, update_interval: int | None=None, module_id: str | None=None) -> None:
        """Initialize a WagoChannel instance.

        Args:
            channel_type (Literal[WagoChannelType]): The type of the channel.
            modbus_channel (Optional[ModbusChannel]): The Modbus channel instance.
            config (Optional[ChannelConfig]): The configuration for the channel.
            channel_index (Optional[int]): The index of the channel within the module.
            on_change_callback (Optional[Callable]): Callback for value changes.
            update_interval (Optional[int]): Minimum interval (ms) between value change notifications.
            module_id (Optional[str]): The ID of the parent module.

        """
        self.channel_type: Literal[WagoChannelType] = channel_type
        self.modbus_channel: ModbusChannel | None = modbus_channel
        self.update_interval: int | None = update_interval or DEFAULT_SCAN_INTERVAL
        self._last_update: float = 0
        self._last_notified_value: Any = _UNSET
        self._pending_value: Any = _UNSET
        self.module_id: str | None = module_id
        log.debug('Initializing channel %s', self.__repr__())
        assert self.channel_type is not None, f'channel_type for {self.__class__.__name__} not set'
        self.channel_index: int | None = channel_index
        self._config: ChannelConfig = config or ChannelConfig(type=self.channel_type, platform=self.platform, device_class=self.device_class, unit_of_measurement=self.unit_of_measurement, icon=self.icon, value_template=self.value_template, update_interval=self.update_interval)
        self._on_change_callback: Callable | Callable[[Any], None] | Callable[[Any, Any | None], None] | None = on_change_callback

    def auto_generated_name(self) -> str:
        """Generate a default name for the channel based on its type and index.

        Returns:
            str: The generated name.

        """
        index_value = self.channel_index if self.channel_index is not None else ''
        return f'{self.channel_type} {index_value}'.rstrip()

    @property
    def name(self) -> str:
        """Get the name of the channel.

        Returns:
            str: The channel name, either from config or auto-generated.

        """
        return self._config.name or self.auto_generated_name()

    @name.setter
    def name(self, value: str) -> None:
        """Set the name of the channel.

        Args:
            value (str): The name to set.

        """
        self._config.name = value

    def read(self) -> Any | None:
        """Read the value from the channel.

        Returns:
            Any | None: The value read from the channel, or None if not implemented.

        Raises:
            NotImplementedError: If not implemented in subclass.

        """
        raise NotImplementedError(f'read method not implemented for {self.__class__.__name__}')

    def write(self, value: Any) -> None:
        """Write a value to the channel.

        Args:
            value (Any): The value to write.

        Raises:
            NotImplementedError: If not implemented in subclass.

        """
        raise NotImplementedError(f'write method not implemented for {self.__class__.__name__}')

    def get_instance(self) -> Self:
        """Get an instance of the channel (returns self).

        Returns:
            Self: The channel instance.

        """
        return self

    def __str__(self) -> str:
        """Return a string representation of the channel.

        Returns:
            str: The string representation.

        """
        if self.modbus_channel is None:
            return f'{self.channel_type} (no modbus address)'
        return f'{self.channel_type} {self.modbus_channel.address}'

    def __repr__(self) -> str:
        """Return a detailed string representation of the channel instance.

        Returns:
            str: The detailed representation string.

        """
        if self.modbus_channel is None:
            return f'{self.channel_type} (no modbus address)'
        return f'{self.channel_type} {self.modbus_channel.address} with id {hex(id(self))}'

    def __eq__(self, other: object) -> bool:
        """Check if this channel is equal to another channel.

        Args:
            other (object): The object to compare.

        Returns:
            bool: True if equal, False otherwise.

        """
        if not isinstance(other, WagoChannel):
            return False
        return self.channel_type == other.channel_type and self.modbus_channel is not None and (other.modbus_channel is not None) and (self.modbus_channel.address == other.modbus_channel.address)

    @property
    def config(self) -> ChannelConfig:
        """Get the configuration object for the channel.

        Returns:
            ChannelConfig: The configuration object.

        """
        self._config.type = self.channel_type
        self._config.index = self.channel_index
        if not self._config.name:
            self._config.name = self.name
        self._config.module_id = self.module_id
        self._config.update_interval = self.update_interval
        return self._config

    @config.setter
    def config(self, config: ChannelConfig) -> None:
        """Set the configuration for the channel.

        Args:
            config (ChannelConfig): The configuration to set.

        Raises:
            ValueError: If the config type does not match the channel type.

        """
        if config.type != self.channel_type:
            raise ValueError(f'Channel type {config.type} does not match {self.channel_type}')
        self.channel_index = config.index or self.channel_index
        self.module_id = config.module_id or self.module_id
        self.update_interval = config.update_interval or self.update_interval
        self._config = config

    @property
    def on_change_callback(self) -> Callable | Callable[[Any], None] | Callable[[Any, Any | None], None] | None:
        """Get the callback function that is called when the channel value changes.

        Returns:
            Optional[Callable]: The callback function, or None if not set.

        """
        return self._on_change_callback

    @on_change_callback.setter
    def on_change_callback(self, callback: Callable | Callable[[Any], None] | Callable[[Any, Any | None], None] | None) -> None:
        """Set the callback function that is called when the channel value changes.

        Args:
            callback (Optional[Callable]): The callback function to set.

        """
        self._on_change_callback = callback
        self._last_notified_value = _UNSET
        self._pending_value = _UNSET
        if self.modbus_channel is not None and callback is not None:
            if hasattr(self.modbus_channel, 'modbus_connection') and hasattr(self.modbus_channel.modbus_connection, 'register_channel_callback'):
                self.modbus_channel.modbus_connection.register_channel_callback(self.modbus_channel, self)
        elif self.modbus_channel is not None and callback is None:
            if hasattr(self.modbus_channel, 'modbus_connection') and hasattr(self.modbus_channel.modbus_connection, 'unregister_channel_callback'):
                self.modbus_channel.modbus_connection.unregister_channel_callback(self.modbus_channel, self)

    def notify_value_change(self, new_value: Any) -> None:
        """Notify the channel that its value has changed and invoke the callback if appropriate.

        Changes arriving within the update interval are not dropped: the latest one is kept
        and delivered by flush_pending_value_change once the interval has passed.

        Args:
            new_value (Any): The new value of the channel.

        Raises:
            ValueError: If the callback function signature is invalid.

        """
        if self.update_interval is None or self._on_change_callback is None:
            return
        if self._is_throttled(self.update_interval):
            # Nothing to deliver later if the value is back to what the callback already knows
            self._pending_value = _UNSET if new_value == self._last_notified_value else new_value
            return
        self._pending_value = _UNSET
        self._last_notified_value = new_value
        self._last_update = time.time()
        code = getattr(self._on_change_callback, '__code__', None)
        if code is None or not hasattr(code, 'co_argcount'):
            self._on_change_callback(new_value, self) # type: ignore[call-arg]
        elif code.co_argcount == 1:
            self._on_change_callback(new_value) # type: ignore[call-arg]
        elif code.co_argcount == 2:
            self._on_change_callback(new_value, self) # type: ignore[call-arg]
        else:
            raise ValueError(f'Callback function has {code.co_argcount} arguments, expected 1 or 2')

    def _is_throttled(self, update_interval: int) -> bool:
        """Check whether the last notification is more recent than the update interval (ms)."""
        return time.time() - self._last_update < update_interval / 1000

    def flush_pending_value_change(self) -> None:
        """Deliver a value change held back by the update interval, once the interval has passed."""
        if self._pending_value is _UNSET or self.update_interval is None or self._is_throttled(self.update_interval):
            return
        self.notify_value_change(self._pending_value)
