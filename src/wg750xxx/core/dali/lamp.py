"""Lamps of the DALI master and their last known state."""

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Callable, Iterable
import logging
from typing import TYPE_CHECKING, Any, ClassVar

from wg750xxx.core.channel import Channel

from .bus import DaliBus, Priority
from .protocol import (
    MAX_LEVEL,
    SCENES,
    Address,
    Command,
    Macro,
    Request,
    command,
    level,
    macro,
)

if TYPE_CHECKING:
    from .lamp_setup import LampSetup

log = logging.getLogger(__name__)

# Schedules a look at the brightness of a lamp after some seconds
CheckFunction = Callable[['Lamp', float], None]

# Seconds a lamp follows UP and DOWN, with some reserve
_STEP_TIME = 0.3
# Seconds for blinking once
_BLINK_TIME = 1.0


class Dimmable(ABC):
    """Everything that is switched with one address: a lamp, a group or all lamps."""

    address: Address
    _bus: DaliBus

    @property
    @abstractmethod
    def lamps(self) -> Iterable['Lamp']:
        """The lamps that react."""

    async def set_level(self, value: int) -> None:
        """Set the brightness from 0 (off) to 254; lamps limit it to their own range."""
        await self._switch(level(self.address, value), lambda _: value)

    async def turn_off(self) -> None:
        """Switch off without fading."""
        await self._switch(command(self.address, Command.OFF), lambda _: 0, fades=False)

    async def recall_max_level(self) -> None:
        """Switch to the highest brightness without fading."""
        await self._switch(command(self.address, Command.RECALL_MAX_LEVEL), fades=False)

    async def recall_min_level(self) -> None:
        """Switch to the lowest brightness without fading."""
        await self._switch(command(self.address, Command.RECALL_MIN_LEVEL), fades=False)

    async def dim_up(self) -> None:
        """Become brighter for 200 ms; does not switch on."""
        await self._switch(command(self.address, Command.UP), fades=False)

    async def dim_down(self) -> None:
        """Become darker for 200 ms; does not switch off."""
        await self._switch(command(self.address, Command.DOWN), fades=False)

    async def step_up(self) -> None:
        """Become one step brighter; does not switch on."""
        await self._switch(command(self.address, Command.STEP_UP), fades=False)

    async def step_down(self) -> None:
        """Become one step darker; does not switch off."""
        await self._switch(command(self.address, Command.STEP_DOWN), fades=False)

    async def step_down_and_off(self) -> None:
        """Become one step darker; switches off at the lowest brightness."""
        await self._switch(command(self.address, Command.STEP_DOWN_AND_OFF), fades=False)

    async def on_and_step_up(self) -> None:
        """Become one step brighter; switches on at the lowest brightness."""
        await self._switch(command(self.address, Command.ON_AND_STEP_UP), fades=False)

    async def recall_scene(self, number: int) -> None:
        """Switch to a scene; lamps that are not part of it keep their brightness."""
        request = command(self.address, Command.GO_TO_SCENE, number)
        # Lamps whose settings have not been read yet may be part of the scene
        lamps = [lamp for lamp in self.lamps if lamp.scene_levels.get(number, 0) is not None]
        await self._switch(request, lambda lamp: lamp.scene_levels.get(number), lamps=lamps)

    async def blink(self, times: int = 5) -> None:
        """Blink once per second to find a lamp, then return to the brightness before.

        The module executes nothing else meanwhile, so no light can be switched.
        """
        if not 1 <= times <= 255:
            raise ValueError('Lamps can blink 1 to 255 times')
        loop = asyncio.get_running_loop()
        changes = [(lamp, lamp.level, lamp.begin_change()) for lamp in self.lamps]
        start = loop.time()
        restore = []
        try:
            await self._bus.send(macro(Macro.BLINK, self.address, parameter_1=times, timeout=2 * times + 5.0), Priority.SETUP)
        finally:
            for lamp, before, change in changes:
                untouched = lamp.change == change
                lamp.end_change(change, None, fades=False)
                if untouched and before is not None:
                    restore.append((lamp, before, lamp.change))
        # The module 750-641 with software 7 confirms at the end; make sure that others are done as well
        await asyncio.sleep(start + times * _BLINK_TIME - loop.time())
        for lamp, before, change in restore:
            if lamp.change != change:
                # Switched by somebody in the meantime
                continue
            if before:
                await lamp.set_level(before)
            else:
                await lamp.turn_off()

    async def _switch(self, request: Request, expected: Callable[['Lamp'], int | None] | None = None, *, fades: bool = True, lamps: Iterable['Lamp'] | None = None) -> None:
        """Send a request, assume the expected brightness and have it checked."""
        changes = [(lamp, lamp.begin_change()) for lamp in (self.lamps if lamps is None else lamps)]
        sent = False
        try:
            await self._bus.send(request)
            sent = True
        finally:
            for lamp, change in changes:
                lamp.end_change(change, expected(lamp) if sent and expected else None, fades=fades)


class Lamp(Channel, Dimmable):
    """A lamp with its last known state.

    `value` and `level` are the brightness from 0 to 254, or None if it is not known yet.
    """

    channel_type = 'Dali'
    setup: 'LampSetup'
    defaults: ClassVar[dict[str, str]] = {'platform': 'light', 'device_class': 'brightness', 'icon': 'mdi:brightness', 'value_template': '{{ value | int }}'}

    def __init__(self, *args: Any, bus: DaliBus, check: CheckFunction, changed: Callable[[], None], **kwargs: Any) -> None:
        """Create the lamp; its number is the index in the configuration."""
        self._level: int | None = None
        super().__init__(*args, **kwargs)
        assert self.config.index is not None
        self.number = self.config.index
        self.address = Address.lamp(self.number)
        # Seconds between the old and the new brightness
        self.fade_time = 0.0
        # Settings read from the lamp; scenes that have not been read yet are missing
        self.groups: frozenset[int] = frozenset()
        self.scene_levels: dict[int, int | None] = {}
        self._bus = bus
        self._check = check
        self._changed = changed
        self._last_on: int | None = None
        self._change = 0
        self._available = False
        self._lamp_failure = False
        self._ballast_failure = False
        self._status_callbacks: dict[object, Callable[[Lamp], None]] = {}

    @property
    def lamps(self) -> Iterable['Lamp']:
        """The lamp itself."""
        return (self,)

    @property
    def value(self) -> int | None:
        """Last known brightness."""
        return self._level

    @property
    def level(self) -> int | None:
        """Last known brightness."""
        return self._level

    @property
    def is_on(self) -> bool | None:
        """Whether the lamp is on, None if not known."""
        return None if self._level is None else self._level > 0

    @property
    def available(self) -> bool:
        """Whether the lamp has answered the last query."""
        return self._available

    @property
    def lamp_failure(self) -> bool:
        """Whether the ballast reports a defective lamp."""
        return self._lamp_failure

    @property
    def ballast_failure(self) -> bool:
        """Whether the ballast itself is defective."""
        return self._ballast_failure

    async def write(self, value: int) -> None:
        """Set the brightness, like set_level()."""
        await self.set_level(value)

    async def turn_on(self) -> None:
        """Switch on with the last brightness known, otherwise with the highest one."""
        await self.set_level(self._last_on or MAX_LEVEL)

    def subscribe_status(self, callback: Callable[['Lamp'], None]) -> Callable[[], None]:
        """Call the function when available or a failure changes; returns a function that ends this."""
        key = object()
        self._status_callbacks[key] = callback

        def unsubscribe() -> None:
            self._status_callbacks.pop(key, None)

        return unsubscribe

    @property
    def change(self) -> int:
        """Number of the last command, to recognize outdated answers."""
        return self._change

    def begin_change(self) -> int:
        """Note a command that will change the brightness and return its number."""
        self._change += 1
        return self._change

    def end_change(self, change: int, expected: int | None, *, fades: bool) -> None:
        """Assume the new brightness, unless a newer command is on its way."""
        if change == self._change:
            # Answers from before the command was executed are outdated as well
            self._change += 1
            if expected is not None:
                self.update_level(expected)
        self._check(self, self.fade_time if fades else _STEP_TIME)

    def update_level(self, value: int) -> None:
        """Store the brightness and report a change."""
        self._level = value
        if value:
            self._last_on = value
        self.refresh()
        self._changed()

    def forget(self) -> None:
        """Drop everything known, because the number may belong to another lamp now."""
        self._change += 1
        self._level = self._last_on = None
        self.scene_levels = {} if self._available else dict.fromkeys(range(SCENES))
        self.refresh()
        self.update_groups(frozenset())

    def update_groups(self, groups: frozenset[int]) -> None:
        """Store the groups the lamp belongs to."""
        self.groups = groups
        self._changed()

    def update_status(self, *, available: bool | None = None, lamp_failure: bool | None = None, ballast_failure: bool | None = None) -> None:
        """Store what is given and report a change."""
        old = (self._available, self._lamp_failure, self._ballast_failure)
        if available is not None:
            self._available = available
        if lamp_failure is not None:
            self._lamp_failure = lamp_failure
        if ballast_failure is not None:
            self._ballast_failure = ballast_failure
        if old == (self._available, self._lamp_failure, self._ballast_failure):
            return
        for callback in list(self._status_callbacks.values()):
            try:
                callback(self)
            except Exception:  # noqa: PERF203
                log.exception('Status callback of lamp %s failed', self.name)

    def __repr__(self) -> str:
        """Return name and number."""
        return f'<Lamp {self.name!r} {self.number}>'
