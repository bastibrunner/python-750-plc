"""Numbers of the lamps and settings of the DALI module itself."""

import asyncio
from collections.abc import Awaitable, Callable, Collection
import contextlib
from dataclasses import dataclass
from typing import Protocol

from wg750xxx.core.exceptions import DaliError

from .bus import DaliBus, Priority
from .lamp_setup import require_confirmation
from .protocol import BROADCAST, LAMPS, Address, Macro, Request, macro

# Value of the parameters for assigning addresses
_ALL = 0x00
_WITHOUT_ADDRESS = 0xFF
_KEEP_BRIGHTNESS = 0x01


@dataclass(frozen=True)
class ModuleVersion:
    """Versions of the DALI module."""

    software: int
    hardware: int


class _Rescan(Protocol):
    """Looks for lamps, forgets and reads the given ones again and returns those not known before."""

    async def __call__(self, changed: Collection[int] = ()) -> list[int]:
        """Look for lamps."""


class ModuleSetup:
    """Setup of a DALI module, available as `dali.setup`.

    The module executes nothing else while it assigns numbers. That takes some seconds for
    every lamp, in which no light can be switched.
    """

    # Seconds until numbers must have been assigned to all lamps
    ASSIGN_TIMEOUT = 300.0
    # Seconds the module gets to notice a changed number
    NOTICE_TIMEOUT = 5.0

    def __init__(self, bus: DaliBus, lock: asyncio.Lock, query_present: Callable[[], Awaitable[set[int]]], rescan: _Rescan) -> None:
        """Create the access; the lock is shared by everything that changes settings."""
        self._bus = bus
        self._lock = lock
        self._query_present = query_present
        self._rescan = rescan

    async def query_version(self) -> ModuleVersion:
        """Read the versions of the module."""
        _, _, software, hardware = (await self._bus.query(macro(Macro.QUERY_VERSION))).values
        return ModuleVersion(software, hardware)

    async def find_lamps(self) -> list[int]:
        """Look for lamps that already have a number, but were not present so far, and return the new ones."""
        async with self._lock:
            await self._bus.send(macro(Macro.FAST_POLL), Priority.SETUP)
            return await self._rescan()

    async def assign_new_lamps(self, *, light_up: bool = True) -> list[int]:
        """Give numbers to all lamps without one and return them; other lamps are not changed.

        With light_up every lamp goes to full brightness as soon as it has its number.
        """
        async with self._lock:
            before = await self._query_present()
            await self._assign(_WITHOUT_ADDRESS, light_up=light_up)
            new = await self._query_present() - before
            await self._rescan(new)
            return sorted(new)

    async def separate_lamps(self, number: int, *, confirm: bool = False, light_up: bool = True) -> list[int]:
        """Give new numbers to all lamps that share this one, and return all numbers afterwards.

        Needs confirm=True, as the number may be given to another one of these lamps.
        """
        address = Address.lamp(number)
        require_confirmation(confirm, f'change the number of lamp {number}')
        async with self._lock:
            before = await self._query_present()
            await self._assign(address.byte | 1, light_up=light_up)
            present = await self._query_present()
            await self._rescan((present ^ before) | {number})
            return sorted(present)

    async def reassign_all_lamps(self, *, confirm: bool = False, light_up: bool = True) -> list[int]:
        """Give new numbers to all lamps in random order and return them.

        Needs confirm=True. The lamps keep their groups and scenes, but names and other things
        configured for a number belong to another lamp afterwards.
        """
        require_confirmation(confirm, 'change the numbers of all lamps')
        async with self._lock:
            await self._assign(_ALL, light_up=light_up)
            await self._rescan(range(LAMPS))
            return sorted(await self._query_present())

    async def change_number(self, old: int, new: int) -> None:
        """Give a lamp another number that is not used yet. Its groups and scenes are kept."""
        source, target = Address.lamp(old), Address.lamp(new)
        async with self._lock:
            present = await self._query_present()
            if old not in present:
                raise ValueError(f'There is no lamp {old}')
            if new in present:
                raise ValueError(f'There already is a lamp {new}')
            await self._bus.send(macro(Macro.REPLACE_ADDRESS, source, parameter_2=target.byte | 1), Priority.SETUP)
            await self._wait_for(lambda present: new in present and old not in present, {old, new}, f'The number of lamp {old} has not been changed')

    async def delete_number(self, number: int, *, confirm: bool = False) -> None:
        """Take away the number of a lamp, which can only be used in broadcasts then.

        Needs confirm=True. assign_new_lamps() gives it a new number.
        """
        address = Address.lamp(number)
        require_confirmation(confirm, f'delete the number of lamp {number}')
        async with self._lock:
            await self._bus.send(macro(Macro.DELETE_ADDRESS, address), Priority.SETUP)
            await self._wait_for(lambda present: number not in present, {number}, f'The number of lamp {number} has not been deleted')

    async def delete_all_numbers(self, *, confirm: bool = False) -> None:
        """Take away the numbers of all lamps. Needs confirm=True."""
        require_confirmation(confirm, 'delete the numbers of all lamps')
        async with self._lock:
            await self._bus.send(macro(Macro.DELETE_ADDRESS, BROADCAST), Priority.SETUP)
            await self._wait_for(lambda present: not present, range(LAMPS), 'Some numbers have not been deleted')

    async def _assign(self, lamps: int, *, light_up: bool) -> None:
        """Have numbers assigned."""
        request: Request = macro(Macro.ASSIGN_ADDRESSES, parameter_1=lamps, parameter_2=0 if light_up else _KEEP_BRIGHTNESS, timeout=self.ASSIGN_TIMEOUT)
        try:
            await self._bus.send(request, Priority.SETUP)
        except DaliError:
            # Some lamps may have a new number nevertheless
            with contextlib.suppress(DaliError):
                await self._rescan(range(LAMPS))
            raise

    async def _wait_for(self, condition: Callable[[set[int]], bool], changed: Collection[int], error: str) -> None:
        """Wait until the module has noticed a change, then read the lamps concerned."""
        try:
            async with asyncio.timeout(self.NOTICE_TIMEOUT):
                while not condition(await self._query_present()):
                    await asyncio.sleep(0.2)
        except TimeoutError as e:
            raise DaliError(error) from e
        finally:
            await self._rescan(changed)
