"""Groups and scenes. Both are stored in the lamps, so all lamps react at the same time."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Mapping
import inspect
import logging
from typing import Any, Self

from wg750xxx.core.exceptions import DaliError

from .bus import DaliBus
from .lamp import Dimmable, Lamp
from .memberships import Memberships
from .protocol import BROADCAST, MAX_LEVEL, Address

log = logging.getLogger(__name__)


class LampSet(Dimmable):
    """Several lamps switched with one command."""

    def __init__(self, address: Address, bus: DaliBus) -> None:
        """Create the set without knowing its lamps."""
        self.address = address
        self._bus = bus
        self._callbacks: dict[object, Callable[[Any, int | None, int | None], None]] = {}
        self._reported: int | None = None
        self._scheduled = False
        self._last_on: int | None = None

    @property
    def level(self) -> int | None:
        """Mean brightness of the lamps that are on, 0 if all are off, None if nothing is known."""
        levels = [lamp.level for lamp in self.lamps if lamp.level is not None]
        if not levels:
            return None
        lit = [level for level in levels if level]
        return round(sum(lit) / len(lit)) if lit else 0

    @property
    def is_on(self) -> bool | None:
        """Whether at least one lamp is on, None if nothing is known."""
        level = self.level
        return None if level is None else level > 0

    async def turn_on(self) -> None:
        """Switch all lamps on with the last brightness known, otherwise with the highest one."""
        await self.set_level(self._last_on or MAX_LEVEL)

    def subscribe(self, callback: Callable[[Self, int | None, int | None], None]) -> Callable[[], None]:
        """Call the function as (lamps, new, old) when `level` changes; returns a function that ends this."""
        if inspect.iscoroutinefunction(callback):
            raise TypeError('Callbacks must be normal functions; use asyncio.create_task inside to start async work')
        key = object()
        self._callbacks[key] = callback

        def unsubscribe() -> None:
            self._callbacks.pop(key, None)

        return unsubscribe

    def refresh(self) -> None:
        """Report the new brightness once all lamps of the current command are updated."""
        if not self._scheduled:
            self._scheduled = True
            asyncio.get_running_loop().call_soon(self._report)

    def _report(self) -> None:
        """Report a change."""
        self._scheduled = False
        new, old = self.level, self._reported
        if new:
            self._last_on = new
        if new == old:
            return
        self._reported = new
        for callback in list(self._callbacks.values()):
            try:
                callback(self, new, old)
            except Exception:  # noqa: PERF203
                log.exception('Callback of %r failed', self)


class AllLamps(LampSet):
    """All lamps of a module."""

    def __init__(self, bus: DaliBus, lamps: dict[int, Lamp]) -> None:
        """Create the set; lamps may be filled later."""
        super().__init__(BROADCAST, bus)
        self._lamps = lamps

    @property
    def lamps(self) -> Iterable[Lamp]:
        """All lamps."""
        return self._lamps.values()

    def __repr__(self) -> str:
        """Return the type."""
        return '<AllLamps>'


class Editor:
    """Common parts of the changes that concern several lamps."""

    def __init__(self, lamps: dict[int, Lamp], memberships: Memberships, lock: asyncio.Lock) -> None:
        """Create the editor; the lock is shared, so that changes do not mix."""
        self.lamps = lamps
        self.memberships = memberships
        self.lock = lock

    def check_numbers(self, numbers: Iterable[int]) -> None:
        """Raise a ValueError for lamps that do not exist."""
        if unknown := sorted(set(numbers) - self.lamps.keys()):
            raise ValueError(f'Unknown lamps: {', '.join(map(str, unknown))}')

    async def for_each(self, lamps: Iterable[Lamp], change: Callable[[Lamp], Awaitable[None]]) -> None:
        """Change all lamps, even if some of them fail, and report these at the end."""
        errors = []
        for lamp in lamps:
            try:
                await change(lamp)
            except DaliError as e:  # noqa: PERF203
                errors.append(str(e))
        if errors:
            raise DaliError('; '.join(errors))


class Group(LampSet):
    """One of the 16 groups."""

    def __init__(self, number: int, bus: DaliBus, editor: Editor) -> None:
        """Create the group; its members are known by the lamps."""
        super().__init__(Address.group(number), bus)
        self.number = number
        self._editor = editor

    @property
    def lamps(self) -> list[Lamp]:
        """Members of the group."""
        return [lamp for lamp in self._editor.lamps.values() if self.number in lamp.groups]

    @property
    def members(self) -> list[int]:
        """Numbers of the members."""
        return [lamp.number for lamp in self.lamps]

    async def set_members(self, numbers: Iterable[int]) -> None:
        """Store in the lamps which of them belong to the group.

        Lamps that do not answer are left out, unless they are to become or were a member.
        """
        members = set(numbers)
        self._editor.check_numbers(members)

        async def change(lamp: Lamp) -> None:
            await self._editor.memberships.set_group(lamp, self.number, member=lamp.number in members)

        async with self._editor.lock:
            lamps = [lamp for lamp in self._editor.lamps.values() if lamp.available or lamp.number in members or self.number in lamp.groups]
            await self._editor.for_each(lamps, change)

    async def add(self, number: int) -> None:
        """Add a lamp."""
        await self._change(number, member=True)

    async def remove(self, number: int) -> None:
        """Remove a lamp."""
        await self._change(number, member=False)

    async def _change(self, number: int, *, member: bool) -> None:
        """Add or remove a lamp."""
        self._editor.check_numbers([number])
        async with self._editor.lock:
            await self._editor.memberships.set_group(self._editor.lamps[number], self.number, member=member)

    def __repr__(self) -> str:
        """Return the number."""
        return f'<Group {self.number}>'


class Scene:
    """One of the 16 scenes: every lamp stores its own brightness for it."""

    def __init__(self, number: int, everything: AllLamps, editor: Editor, read_level: Callable[[Lamp], Awaitable[None]]) -> None:
        """Create the scene."""
        self.number = number
        self._all = everything
        self._editor = editor
        self._read_level = read_level

    @property
    def levels(self) -> dict[int, int]:
        """Brightness of the lamps in this scene. Complete as soon as the module has read all scenes."""
        return {number: level for number, lamp in self._editor.lamps.items() if (level := lamp.scene_levels.get(self.number)) is not None}

    async def recall(self) -> None:
        """Switch all lamps of the scene; other lamps keep their brightness."""
        await self._all.recall_scene(self.number)

    async def store(self, levels: Mapping[int, int]) -> None:
        """Store the brightness (0 to 254) of these lamps; all others leave the scene.

        The lamps are not switched. Lamps that do not answer are left out, unless they are to
        become or were a part of the scene.
        """
        self._editor.check_numbers(levels)
        if any(not 0 <= level <= MAX_LEVEL for level in levels.values()):
            raise ValueError(f'Level must be between 0 and {MAX_LEVEL}')
        await self._store(dict(levels))

    async def store_current(self, numbers: Iterable[int] | None = None) -> None:
        """Store the present brightness of these lamps, or of all lamps that answer."""
        numbers = [number for number, lamp in self._editor.lamps.items() if lamp.available] if numbers is None else list(numbers)
        self._editor.check_numbers(numbers)
        levels = {}
        for number in numbers:
            lamp = self._editor.lamps[number]
            await self._read_level(lamp)
            if not lamp.available or lamp.level is None:
                raise DaliError(f'The brightness of lamp {number} is not known')
            levels[number] = lamp.level
        await self._store(levels)

    async def clear(self) -> None:
        """Remove all lamps from the scene."""
        await self._store({})

    async def _store(self, levels: dict[int, int]) -> None:
        """Write the scene."""

        async def change(lamp: Lamp) -> None:
            await self._editor.memberships.set_scene(lamp, self.number, levels.get(lamp.number))

        async with self._editor.lock:
            lamps = [lamp for lamp in self._editor.lamps.values() if lamp.available or lamp.number in levels or lamp.number in self.levels]
            await self._editor.for_each(lamps, change)

    def __repr__(self) -> str:
        """Return the number."""
        return f'<Scene {self.number}>'
