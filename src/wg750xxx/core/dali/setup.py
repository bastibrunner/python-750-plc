"""Settings stored in the lamps. Every change is read back."""

import logging

from wg750xxx.core.exceptions import DaliError, DaliNoAnswerError

from .bus import DaliBus, Priority
from .lamp import Lamp
from .protocol import MASK, Command, Macro, Request, command, macro

log = logging.getLogger(__name__)

# Attempts to store a setting; the lamps can miss one if it is not repeated in time
_ATTEMPTS = 3


class LampSetup:
    """Reads and changes groups and scenes of single lamps.

    Only real changes are written, as the memory of the lamps wears out.
    """

    def __init__(self, bus: DaliBus) -> None:
        """Create the access to the settings."""
        self._bus = bus

    async def read_groups(self, lamp: Lamp) -> frozenset[int]:
        """Read the groups of a lamp."""
        low = await self._query(lamp, command(lamp.address, Command.QUERY_GROUPS_0_7))
        high = await self._query(lamp, command(lamp.address, Command.QUERY_GROUPS_8_15))
        bits = high << 8 | low
        lamp.update_groups(frozenset(group for group in range(16) if bits >> group & 1))
        return lamp.groups

    async def read_scene(self, lamp: Lamp, scene: int) -> int | None:
        """Read the brightness of a lamp in a scene; None if it is not part of it."""
        value = await self._query(lamp, command(lamp.address, Command.QUERY_SCENE_LEVEL, scene))
        lamp.scene_levels[scene] = None if value == MASK else value
        return lamp.scene_levels[scene]

    async def set_group(self, lamp: Lamp, group: int, *, member: bool) -> None:
        """Add a lamp to a group or remove it."""
        request = command(lamp.address, Command.ADD_TO_GROUP if member else Command.REMOVE_FROM_GROUP, group)
        for _ in range(_ATTEMPTS):
            if (group in await self.read_groups(lamp)) == member:
                return
            await self._bus.send(request, Priority.SETUP)
        if (group in await self.read_groups(lamp)) != member:
            raise DaliError(f'Lamp {lamp.number} has not stored the change of group {group}')

    async def set_scene(self, lamp: Lamp, scene: int, level: int | None) -> None:
        """Set the brightness of a lamp in a scene; None removes it from the scene."""
        if level is None:
            request = command(lamp.address, Command.REMOVE_FROM_SCENE, scene)
        else:
            request = macro(Macro.STORE, lamp.address, parameter_1=level, parameter_2=Command.STORE_DTR_AS_SCENE + scene)
        for _ in range(_ATTEMPTS):
            if await self.read_scene(lamp, scene) == level:
                return
            await self._bus.send(request, Priority.SETUP)
        if await self.read_scene(lamp, scene) != level:
            raise DaliError(f'Lamp {lamp.number} has not stored the change of scene {scene}')

    async def _query(self, lamp: Lamp, request: Request) -> int:
        """Send a query, naming the lamp if it does not answer."""
        try:
            return (await self._bus.query(request)).value
        except DaliNoAnswerError as e:
            lamp.update_status(available=False)
            raise DaliNoAnswerError(f'Lamp {lamp.number} does not answer') from e
