"""Channels: a value in the process image with subscriptions."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
import inspect
import logging
from typing import Any, ClassVar, Self

from wg750xxx.modules.ChannelConfig import ChannelConfig

from .image import ProcessImage, Slot

log = logging.getLogger(__name__)

WriteFunction = Callable[[Slot, Sequence[int]], Awaitable[None]]


class Channel:
    """Base class of all channels.

    Changes are reported to subscribers as (channel, new value, old value). If the
    configuration sets an update interval, changes within the interval are held back and
    the latest value is reported when it has passed.
    """

    channel_type: ClassVar[str]
    # Used for fields missing in the configuration; not evaluated by the channel
    defaults: ClassVar[dict[str, str]] = {}

    def __init__(self, image: ProcessImage, slot: Slot, config: ChannelConfig, write: WriteFunction) -> None:
        """Create a channel; the image must already hold the current values."""
        self.slot = slot
        self.config = config
        self._image = image
        self._write = write
        self._callbacks: dict[object, Callable[[Any, Any, Any], None]] = {}
        self._reported = self.value
        self._timer: asyncio.TimerHandle | None = None

    @property
    def name(self) -> str:
        """Name from the configuration or generated from type and index."""
        return self.config.name or f'{self.channel_type} {self.config.index}'

    @property
    def id(self) -> str:
        """Unique id within the hub."""
        return self.config.id

    @property
    def value(self) -> Any:
        """Last known value, without network access."""
        raise NotImplementedError

    def subscribe(self, callback: Callable[[Self, Any, Any], None]) -> Callable[[], None]:
        """Call the function on every change; returns a function that ends the subscription."""
        if inspect.iscoroutinefunction(callback):
            raise TypeError('Callbacks must be normal functions; use asyncio.create_task inside to start async work')
        key = object()
        self._callbacks[key] = callback

        def unsubscribe() -> None:
            self._callbacks.pop(key, None)

        return unsubscribe

    def refresh(self) -> None:
        """Report a change of the process image. Called by the hub."""
        if self._timer is None:
            self._report()

    def interrupt(self) -> None:
        """React to the loss of the connection. Called by the hub."""

    def close(self) -> None:
        """Stop all timers. Called by the hub."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _report(self) -> None:
        """Report the current value unless subscribers already know it."""
        self._timer = None
        new, old = self.value, self._reported
        if new == old:
            return
        self._reported = new
        if self.config.update_interval:
            self._timer = asyncio.get_running_loop().call_later(self.config.update_interval / 1000, self._report)
        self._notify(new, old)

    def _notify(self, new: Any, old: Any) -> None:
        """Call all subscribers; a failing one does not affect the others."""
        for callback in list(self._callbacks.values()):
            try:
                callback(self, new, old)
            except Exception:  # noqa: PERF203
                log.exception('Callback of channel %s failed', self.name)

    def __repr__(self) -> str:
        """Return type, name and address."""
        return f'<{type(self).__name__} {self.name!r} {self.slot.area.value} {self.slot.address}>'


class DigitalInput(Channel):
    """Digital input."""

    channel_type = 'Digital In'
    defaults: ClassVar[dict[str, str]] = {'platform': 'binary_sensor', 'device_class': 'binary_sensor', 'icon': 'mdi:binary', 'value_template': '{{ value | bool }}'}

    @property
    def value(self) -> bool:
        """Last known state."""
        return bool(self._image.get(self.slot)[0])


class DigitalOutput(Channel):
    """Digital output."""

    channel_type = 'Digital Out'
    defaults: ClassVar[dict[str, str]] = {'platform': 'switch', 'device_class': 'switch', 'icon': 'mdi:binary', 'value_template': '{{ value | bool }}'}

    @property
    def value(self) -> bool:
        """Last known state."""
        return bool(self._image.get(self.slot)[0])

    async def write(self, value: bool) -> None:
        """Switch the output and wait until the controller has confirmed it."""
        if value not in (True, False):
            raise ValueError(f'Value must be True or False, got {value!r}')
        await self._write(self.slot, [value])
