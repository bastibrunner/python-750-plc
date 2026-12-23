"""DALI master 750-641: finds the lamps and keeps track of their state."""

import asyncio
from collections.abc import Callable
import logging

from wg750xxx.core.exceptions import DaliError, DaliNoAnswerError, ModbusError
from wg750xxx.core.image import ProcessImage, Slot
from wg750xxx.modules.ChannelConfig import ChannelConfig

from .bus import DaliBus, ReadFunction, WriteFunction
from .lamp import AllLamps, Lamp
from .protocol import BROADCAST, LAMPS, MASK, Command, Macro, command, macro

log = logging.getLogger(__name__)

_PRESENT = (Macro.QUERY_PRESENT_0_31, Macro.QUERY_PRESENT_32_63)
_ON = (Macro.QUERY_LAMP_ON_0_31, Macro.QUERY_LAMP_ON_32_63)
_LAMP_FAILURE = (Macro.QUERY_LAMP_FAILURE_0_31, Macro.QUERY_LAMP_FAILURE_32_63)
_BALLAST_FAILURE = (Macro.QUERY_BALLAST_FAILURE_0_31, Macro.QUERY_BALLAST_FAILURE_32_63)


class DaliModule:
    """Lamps of a DALI master.

    Even queries are commands on the DALI bus and need the outputs of the module. Nothing is
    sent before start(), as only one program at a time may control the module.
    """

    # Seconds between two looks at which lamps are on, and at failures
    POLL_INTERVAL = 1.0
    STATUS_INTERVAL = 60.0
    # Seconds a lamp gets in addition to its fade time before its brightness is checked
    CHECK_DELAY = 0.2

    def __init__(self, image: ProcessImage, slot: Slot, output: Slot, read: ReadFunction, write: WriteFunction, *, module_id: str, configs: list[ChannelConfig]) -> None:
        """Create the module; configs are the lamps with their number as index."""
        self.slot = slot
        self.bus = DaliBus(image, slot, output, read, write)
        self.lamps: dict[int, Lamp] = {}
        self.all = AllLamps(BROADCAST, self.bus, self.lamps)
        self._image = image
        self._write = write
        self._module_id = module_id
        self._configs = _by_number(configs)
        self._checks: dict[int, float] = {}
        self._wake = asyncio.Event()
        self._turn = 0
        self._started = False
        self._task: asyncio.Task[None] | None = None
        self.on_lamps_found: Callable[[list[Lamp]], None] | None = None

    async def start(self) -> None:
        """Find the lamps, read their state and keep it up to date.

        Lamps from the configuration are created even if they do not answer.
        """
        if self._started:
            raise RuntimeError('DALI module is already started')
        self._started = True
        self.bus.start()
        try:
            present = await self._query_lamps(_PRESENT, range(LAMPS))
            if missing := self._configs.keys() - present:
                log.warning('Configured DALI lamps not found: %s', ', '.join(map(str, sorted(missing))))
            for number in sorted(present | self._configs.keys()):
                self.lamps[number] = self._create_lamp(number)
            for number in sorted(present):
                await self._read_fade_time(self.lamps[number])
                await self._read_level(self.lamps[number])
            await self._read_failures()
        except BaseException:
            self.lamps.clear()
            await self.bus.stop()
            self._started = False
            raise
        if self.on_lamps_found is not None:
            self.on_lamps_found(list(self.lamps.values()))
        self._task = asyncio.create_task(self._track(), name=f'wg750xxx DALI lamps {self.slot.address}')

    def refresh(self) -> None:
        """React to changed inputs. Called by the hub."""
        self.bus.refresh()

    async def finish(self) -> None:
        """Complete the commands sent so far. Called by the hub before it stops."""
        await self._stop_tracking()
        await self.bus.finish()

    async def stop(self) -> None:
        """Give up everything. Called by the hub."""
        await self._stop_tracking()
        await self.bus.stop()

    async def _stop_tracking(self) -> None:
        """End the background task."""
        if self._task is not None:
            self._task.cancel()
            await asyncio.wait({self._task})
            self._task = None

    def _create_lamp(self, number: int) -> Lamp:
        """Create a lamp with its configuration or defaults."""
        config = self._configs.get(number) or ChannelConfig(type=Lamp.channel_type)
        update = {'index': number, 'module_id': self._module_id}
        if 'update_interval' not in config.model_fields_set:
            update['update_interval'] = Lamp.default_update_interval
        update |= {key: value for key, value in Lamp.defaults.items() if getattr(config, key) is None}
        return Lamp(self._image, self.slot, config.model_copy(update=update), self._write, bus=self.bus, check=self._schedule_check)

    def _schedule_check(self, lamp: Lamp, delay: float) -> None:
        """Have the brightness of a lamp read after some seconds."""
        self._checks[lamp.number] = asyncio.get_running_loop().time() + delay + self.CHECK_DELAY
        self._wake.set()

    async def _track(self) -> None:
        """Read the state of the lamps regularly and after changes. Errors never end the task."""
        loop = asyncio.get_running_loop()
        next_poll = loop.time() + self.POLL_INTERVAL
        next_status = loop.time() + self.STATUS_INTERVAL
        while True:
            self._wake.clear()
            delay = min([next_poll, *self._checks.values()]) - loop.time()
            if delay > 0:
                try:
                    async with asyncio.timeout(delay):
                        await self._wake.wait()
                except TimeoutError:
                    pass
                else:
                    continue
            try:
                await self._read_due_levels(loop.time())
                if loop.time() >= next_poll:
                    next_poll = loop.time() + self.POLL_INTERVAL
                    await self._poll()
                if loop.time() >= next_status:
                    next_status = loop.time() + self.STATUS_INTERVAL
                    await self._find_returned_lamps()
                    await self._read_failures()
            except (DaliError, ModbusError) as e:
                log.debug('State of the DALI lamps could not be read: %s', e)
            except Exception:
                log.exception('Unexpected error while reading the state of the DALI lamps')

    async def _read_due_levels(self, now: float) -> None:
        """Read the lamps whose check is due."""
        for number in [number for number, due in self._checks.items() if due <= now]:
            del self._checks[number]
            await self._read_level(self.lamps[number])

    async def _poll(self) -> None:
        """Look for lamps switched by others and read one lamp in turn."""
        lamps = [lamp for lamp in self.lamps.values() if lamp.available and lamp.number not in self._checks]
        if not lamps:
            return
        changes = {lamp.number: lamp.change for lamp in lamps}
        on = await self._query_lamps(_ON, changes)
        self._turn += 1
        in_turn = lamps[self._turn % len(lamps)]
        for lamp in lamps:
            if lamp is in_turn or (lamp.is_on != (lamp.number in on) and lamp.change == changes[lamp.number]):
                await self._read_level(lamp)

    async def _find_returned_lamps(self) -> None:
        """Read lamps that did not answer before, but are present again."""
        missing = {number: lamp for number, lamp in self.lamps.items() if not lamp.available}
        if missing:
            for number in sorted(await self._query_lamps(_PRESENT, missing) & missing.keys()):
                await self._read_fade_time(missing[number])
                await self._read_level(missing[number])

    async def _read_failures(self) -> None:
        """Read which lamps and ballasts are defective."""
        lamps = await self._query_lamps(_LAMP_FAILURE, self.lamps)
        ballasts = await self._query_lamps(_BALLAST_FAILURE, self.lamps)
        for number, lamp in self.lamps.items():
            lamp.update_status(lamp_failure=number in lamps, ballast_failure=number in ballasts)

    async def _query_lamps(self, macros: tuple[Macro, Macro], numbers: 'dict[int, int] | dict[int, Lamp] | range') -> set[int]:
        """Return the lamps a query applies to, asking only for the halves needed."""
        found: set[int] = set()
        for first, code in zip((0, 32), macros, strict=True):
            if any(first <= number < first + 32 for number in numbers):
                answer = await self.bus.query(macro(code))
                found.update(first + bit for bit in answer.bits)
        return found

    async def _read_level(self, lamp: Lamp) -> None:
        """Read the brightness, unless it is changed in the meantime."""
        change = lamp.change
        try:
            answer = await self.bus.query(command(lamp.address, Command.QUERY_ACTUAL_LEVEL))
        except DaliNoAnswerError:
            lamp.update_status(available=False)
            return
        lamp.update_status(available=True)
        # The lamp answers with the mask while it is starting or defective
        if answer.value != MASK and lamp.change == change:
            lamp.update_level(answer.value)

    async def _read_fade_time(self, lamp: Lamp) -> None:
        """Read how long the lamp takes for a new brightness."""
        try:
            answer = await self.bus.query(command(lamp.address, Command.QUERY_FADE))
        except DaliNoAnswerError:
            return
        code = answer.value >> 4
        lamp.fade_time = 0.5 * 2 ** (code / 2) if code else 0.0


def _by_number(configs: list[ChannelConfig]) -> dict[int, ChannelConfig]:
    """Check the configuration of the lamps and order it by their number."""
    result: dict[int, ChannelConfig] = {}
    for config in configs:
        if config.type != Lamp.channel_type:
            raise ValueError(f'Channel {config.name} of a DALI module is configured as {config.type}, but has to be {Lamp.channel_type}')
        if config.index is None or not 0 <= config.index < LAMPS or config.index in result:
            raise ValueError(f'DALI lamp {config.name} needs its own number from 0 to {LAMPS - 1} as index, got {config.index}')
        if config.signed:
            raise ValueError('signed is only available for counters')
        result[config.index] = config
    return result
