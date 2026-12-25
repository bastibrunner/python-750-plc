"""Settings and diagnosis of a single lamp."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from wg750xxx.core.exceptions import DaliError

from .bus import DaliBus, Priority
from .lamp import Lamp
from .memberships import ATTEMPTS, query_lamp
from .protocol import MASK, MAX_LEVEL, Command, Macro, command, macro

# Seconds a lamp needs for a reset; it ignores commands meanwhile
_RESET_TIME = 0.5

# Seconds for the codes 0 to 15, and brightness steps per second for the codes 1 to 15
FADE_TIMES = (0.0, *(0.5 * 2 ** (code / 2) for code in range(1, 16)))
FADE_RATES = tuple(506 / 2 ** (code / 2) for code in range(1, 16))


@dataclass(frozen=True)
class LampSettings:
    """Settings stored in a lamp."""

    min_level: int
    max_level: int
    # Lowest brightness the ballast is capable of
    physical_min_level: int
    # Brightness after a power failure; None is the last one before it
    power_on_level: int | None
    # Brightness if the DALI bus fails; None is no change
    system_failure_level: int | None
    # Seconds to a new brightness, and steps per second for dim_up() and dim_down()
    fade_time: float
    fade_rate: float


@dataclass(frozen=True)
class LampStatus:
    """State reported by a lamp."""

    ballast_failure: bool
    lamp_failure: bool
    is_on: bool
    # The last brightness was outside the limits
    limit_error: bool
    fading: bool
    # All settings have their initial values
    reset_state: bool
    address_missing: bool
    # Not switched since the last power failure
    power_failure: bool

    @classmethod
    def from_byte(cls, value: int) -> 'LampStatus':
        """Interpret the answer of the lamp."""
        return cls(*(bool(value >> bit & 1) for bit in range(8)))


@dataclass(frozen=True)
class LampInfo:
    """Fixed properties of a lamp."""

    # Version of the DALI standard and type of the device as numbers of the standard: version
    # 8 is 2.0, type 6 is LED
    version: int
    device_type: int
    # Random address used to assign the numbers
    long_address: int


class LampSetup:
    """Settings of a lamp, available as `lamp.setup`.

    They are stored in the lamp itself. Only real changes are written, as its memory wears
    out, and every change is read back.
    """

    def __init__(self, lamp: Lamp, bus: DaliBus, lock: asyncio.Lock, reread: Callable[[Lamp], Awaitable[None]]) -> None:
        """Create the access; the lock is shared by everything that changes settings."""
        self._lamp = lamp
        self._bus = bus
        self._lock = lock
        self._reread = reread

    async def query_settings(self) -> LampSettings:
        """Read all settings."""
        fade = await self._query(Command.QUERY_FADE)
        self._lamp.fade_time = FADE_TIMES[fade >> 4]
        return LampSettings(
            min_level=await self._query(Command.QUERY_MIN_LEVEL),
            max_level=await self._query(Command.QUERY_MAX_LEVEL),
            physical_min_level=await self._query(Command.QUERY_PHYSICAL_MIN_LEVEL),
            power_on_level=_optional(await self._query(Command.QUERY_POWER_ON_LEVEL)),
            system_failure_level=_optional(await self._query(Command.QUERY_SYSTEM_FAILURE_LEVEL)),
            fade_time=FADE_TIMES[fade >> 4],
            # Code 0 is not allowed as rate; the lamps use 1 instead
            fade_rate=FADE_RATES[max(fade & 15, 1) - 1],
        )

    async def query_status(self) -> LampStatus:
        """Read the state in detail."""
        status = LampStatus.from_byte(await self._query(Command.QUERY_STATUS))
        self._lamp.update_status(lamp_failure=status.lamp_failure, ballast_failure=status.ballast_failure)
        return status

    async def query_info(self) -> LampInfo:
        """Read the fixed properties."""
        version = await self._query(Command.QUERY_VERSION)
        device_type = await self._query(Command.QUERY_DEVICE_TYPE)
        long_address = 0
        for code in (Command.QUERY_RANDOM_ADDRESS_HIGH, Command.QUERY_RANDOM_ADDRESS_MIDDLE, Command.QUERY_RANDOM_ADDRESS_LOW):
            long_address = long_address << 8 | await self._query(code)
        return LampInfo(version, device_type, long_address)

    async def set_fade_time(self, seconds: float) -> float:
        """Set the time to a new brightness to the closest of 16 values up to 90.5 s and return it."""
        if not 0 <= seconds <= FADE_TIMES[-1] + 0.5:
            raise ValueError(f'Fade time must be between 0 and {FADE_TIMES[-1]:.1f} s')
        code = _closest(FADE_TIMES, seconds)
        async with self._lock:
            await self._store('fade time', Command.STORE_DTR_AS_FADE_TIME, code, Command.QUERY_FADE, lambda value: value >> 4)
            self._lamp.fade_time = FADE_TIMES[code]
        return FADE_TIMES[code]

    async def set_fade_rate(self, steps: float) -> float:
        """Set the steps per second of dim_up() and dim_down() to the closest of 15 values from 2.8 to 358 and return it."""
        if not 2 <= steps <= 360:
            raise ValueError('Fade rate must be between 2.8 and 358 steps per second')
        index = _closest(FADE_RATES, steps)
        async with self._lock:
            await self._store('fade rate', Command.STORE_DTR_AS_FADE_RATE, index + 1, Command.QUERY_FADE, lambda value: value & 15)
        return FADE_RATES[index]

    async def set_min_level(self, level: int) -> None:
        """Set the lowest brightness of the lamp when it is on."""
        async with self._lock:
            lowest = await self._query(Command.QUERY_PHYSICAL_MIN_LEVEL)
            highest = await self._query(Command.QUERY_MAX_LEVEL)
            _check_level(level, lowest, highest)
            await self._store('lowest brightness', Command.STORE_DTR_AS_MIN_LEVEL, level, Command.QUERY_MIN_LEVEL)
            self._check_brightness()

    async def set_max_level(self, level: int) -> None:
        """Set the highest brightness of the lamp."""
        async with self._lock:
            _check_level(level, await self._query(Command.QUERY_MIN_LEVEL), MAX_LEVEL)
            await self._store('highest brightness', Command.STORE_DTR_AS_MAX_LEVEL, level, Command.QUERY_MAX_LEVEL)
            self._check_brightness()

    async def set_power_on_level(self, level: int | None) -> None:
        """Set the brightness after a power failure; None is the last one before it."""
        await self._set_optional('brightness after a power failure', Command.STORE_DTR_AS_POWER_ON_LEVEL, level, Command.QUERY_POWER_ON_LEVEL)

    async def set_system_failure_level(self, level: int | None) -> None:
        """Set the brightness if the DALI bus fails; None is no change."""
        await self._set_optional('brightness without DALI bus', Command.STORE_DTR_AS_SYSTEM_FAILURE_LEVEL, level, Command.QUERY_SYSTEM_FAILURE_LEVEL)

    async def reset(self, *, confirm: bool = False) -> None:
        """Delete all settings, groups and scenes of the lamp; its number is kept.

        Needs confirm=True. The lamp goes to full brightness.
        """
        require_confirmation(confirm, f'delete all settings, groups and scenes of lamp {self._lamp.number}')
        async with self._lock:
            try:
                for _ in range(ATTEMPTS):
                    await self._bus.send(command(self._lamp.address, Command.RESET), Priority.SETUP)
                    await asyncio.sleep(_RESET_TIME)
                    if LampStatus.from_byte(await self._query(Command.QUERY_STATUS)).reset_state:
                        break
                else:
                    raise DaliError(f'Lamp {self._lamp.number} has not been reset')
            finally:
                await self._reread(self._lamp)

    async def _set_optional(self, name: str, store: Command, level: int | None, query: Command) -> None:
        """Set a brightness that may be missing."""
        if level is not None:
            _check_level(level, 0, MAX_LEVEL)
        async with self._lock:
            await self._store(name, store, MASK if level is None else level, query)

    async def _store(self, name: str, store: Command, value: int, query: Command, extract: Callable[[int], int] = lambda value: value) -> None:
        """Store a value unless it is already there, and make sure that it has arrived."""
        for _ in range(ATTEMPTS):
            if extract(await self._query(query)) == value:
                return
            await self._bus.send(macro(Macro.STORE, self._lamp.address, parameter_1=value, parameter_2=store), Priority.SETUP)
        if extract(await self._query(query)) != value:
            raise DaliError(f'Lamp {self._lamp.number} has not stored the {name}')

    async def _query(self, code: Command) -> int:
        """Read a value."""
        return await query_lamp(self._bus, self._lamp, command(self._lamp.address, code))

    def _check_brightness(self) -> None:
        """Have the brightness read, as new limits may change it."""
        self._lamp.end_change(self._lamp.begin_change(), None, fades=False)


def require_confirmation(confirm: bool, effect: str) -> None:
    """Raise a ValueError unless the caller has confirmed that something gets lost."""
    if confirm is not True:
        raise ValueError(f'This will {effect}; pass confirm=True if that is intended')


def _check_level(level: int, lowest: int, highest: int) -> None:
    """Raise a ValueError for a brightness out of range."""
    if not lowest <= level <= highest:
        raise ValueError(f'Level must be between {lowest} and {highest}, got {level}')


def _optional(level: int) -> int | None:
    """Return None for the mask."""
    return None if level == MASK else level


def _closest(values: tuple[float, ...], wanted: float) -> int:
    """Return the index of the closest value."""
    return min(range(len(values)), key=lambda index: abs(values[index] - wanted))
