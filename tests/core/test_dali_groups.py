"""Test DALI groups and scenes."""

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from wg750xxx.core import DaliError, DaliModule, Hub
from wg750xxx.core.dali import LampSet

from .dali_simulator import MASK, DaliModule as SimulatedModule, Lamp as SimulatedLamp
from .simulator import DI4, WagoSimulator
from .test_dali_lamps import level_queries, short_times  # noqa: F401
from .test_hub import config, record, wait_for


@pytest.fixture
async def module() -> AsyncGenerator[SimulatedModule]:
    """Start a DALI master with four lamps, a group and a scene."""
    async with WagoSimulator.with_modules(DI4, 641) as plc:
        module = SimulatedModule(plc)
        module.lamps = {
            1: SimulatedLamp(level=100, groups={2, 9}),
            2: SimulatedLamp(level=50, groups={2}),
            3: SimulatedLamp(),
            40: SimulatedLamp(level=254),
        }
        module.lamps[1].scenes[3] = 80
        module.lamps[3].scenes[3] = 0
        module.delay = 0.0005
        yield module


@pytest.fixture
async def hub(module: SimulatedModule) -> AsyncGenerator[Hub]:
    """Start a hub."""
    async with Hub(config(module.plc)) as hub:
        yield hub


@pytest.fixture
async def dali(hub: Hub) -> DaliModule:
    """Find the lamps and read their scenes."""
    (dali,) = hub.dali
    await dali.start()
    await dali.wait_for_scenes()
    return dali


def settings(module: SimulatedModule) -> list[tuple[int, ...]]:
    """Return the requests that change settings of the lamps."""
    return [
        data
        for data in module.log
        if data[4] == 1 or (data[1] & 1 and not data[4] and 32 <= data[0] <= 128)
    ]


def changes_of(lamps: LampSet) -> list[tuple[Any, Any]]:
    """Record the reported brightness."""
    changes: list[tuple[Any, Any]] = []
    lamps.subscribe(lambda _, new, old: changes.append((new, old)))
    return changes


async def test_read_at_start(dali: DaliModule) -> None:
    """Groups and scenes are taken from the lamps."""
    assert dali.groups[2].members == [1, 2]
    assert dali.groups[9].members == [1]
    assert dali.free_groups == [n for n in range(16) if n not in (2, 9)]
    # 0 means that the lamp is switched off by the scene
    assert dali.scenes[3].levels == {1: 80, 3: 0}
    assert dali.free_scenes == [n for n in range(16) if n != 3]


async def test_nothing_is_changed_at_start(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """Finding out about groups and scenes only needs queries."""
    assert settings(module) == []
    assert all(data[4] in range(6, 14) or data[0] >= 144 for data in module.log)


async def test_group_is_switched_at_once(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """One command for all members, whose state is known at once."""
    group = dali.groups[2]
    lamp_changes, changes = record(hub), changes_of(group)
    assert (group.level, group.is_on) == (75, True)
    module.log.clear()
    await group.set_level(180)
    assert [data[:2] for data in module.log] == [(180, 0x84)]
    assert [new for _, new, _ in lamp_changes] == [180, 180]
    await wait_for(lambda: bool(changes))
    await group.turn_off()
    assert (group.level, group.is_on) == (0, False)
    await asyncio.sleep(0)
    await group.turn_on()
    await wait_for(lambda: len(changes) == 3)
    # No values in between while the lamps are updated one after the other
    assert changes == [(180, 75), (0, 180), (180, 0)]
    assert module.lamps[40].level == 254
    await wait_for(lambda: {1, 2} <= set(level_queries(module)))


async def test_group_follows_its_lamps(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """Switching a member changes the state of the group and of all lamps."""
    group, everything = changes_of(dali.groups[2]), changes_of(dali.all)
    await dali.lamps[2].turn_off()
    await wait_for(lambda: bool(group and everything))
    assert group == [(100, 75)]
    assert dali.all.level == 177
    assert dali.groups[5].level is None


async def test_set_members(dali: DaliModule, module: SimulatedModule) -> None:
    """Only differences are written, each command twice."""
    module.log.clear()
    await dali.groups[2].set_members([2, 3])
    assert [sorted(lamp.groups) for lamp in module.lamps.values()] == [
        [9],
        [2],
        [2],
        [],
    ]
    assert dali.groups[2].members == [2, 3]
    remove, add = (112 + 2, 0x03, 0, 0, 0), (96 + 2, 0x07, 0, 0, 0)
    assert settings(module) == [remove, remove, add, add]
    await dali.groups[2].add(40)
    await dali.groups[2].remove(2)
    assert dali.groups[2].members == [3, 40]
    with pytest.raises(ValueError, match="Unknown lamps: 7"):
        await dali.groups[2].add(7)


async def test_recall_scene(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """Lamps of the scene change with one command, all others stay as they are."""
    changes = record(hub)
    module.log.clear()
    await dali.scenes[3].recall()
    assert [data[:2] for data in module.log] == [(16 + 3, 0xFF)]
    assert [lamp.level for lamp in dali.lamps.values()] == [80, 50, 0, 254]
    assert [new for _, new, _ in changes] == [80]
    await wait_for(lambda: len(level_queries(module)) == 2)
    assert sorted(level_queries(module)) == [1, 3]


async def test_recall_scene_in_group(dali: DaliModule, module: SimulatedModule) -> None:
    """Only members of the group follow."""
    module.lamps[3].level = 10
    await dali.groups[2].recall_scene(3)
    assert [lamp.level for lamp in module.lamps.values()] == [80, 50, 10, 254]


async def test_recall_before_scenes_are_known(
    hub: Hub, module: SimulatedModule
) -> None:
    """The brightness is read from the lamps, as it can not be known yet."""
    module.delay = 0.01
    (dali,) = hub.dali
    await dali.start()
    await dali.scenes[3].recall()
    assert not dali.lamps[1].scene_levels.get(3)
    await wait_for(lambda: dali.lamps[1].level == 80)


async def test_store_scene(dali: DaliModule, module: SimulatedModule) -> None:
    """The given lamps are stored without switching them, others leave the scene."""
    before = [lamp.level for lamp in module.lamps.values()]
    module.log.clear()
    await dali.scenes[3].store({1: 80, 2: 254})
    stored = [lamp.scenes[3] for lamp in module.lamps.values()]
    assert stored == [80, 254, MASK, MASK]
    assert dali.scenes[3].levels == {1: 80, 2: 254}
    assert [lamp.level for lamp in module.lamps.values()] == before
    # Lamp 1 already had this brightness
    assert all(data[1] >> 1 in (2, 3) for data in settings(module))
    await dali.scenes[3].clear()
    assert dali.scenes[3].levels == {}
    assert 3 in dali.free_scenes


async def test_store_current(dali: DaliModule, module: SimulatedModule) -> None:
    """The present brightness is stored, even if others have changed it just now."""
    module.lamps[2].level = 33
    await dali.scenes[0].store_current([2, 3])
    assert dali.scenes[0].levels == {2: 33, 3: 0}
    dali.lamps[1].fade_time = 5
    await dali.lamps[1].set_level(200)
    module.lamps[1].level = 120  # still fading
    await dali.scenes[1].store_current()
    assert dali.scenes[1].levels == {1: 200, 2: 33, 3: 0, 40: 254}


@pytest.mark.parametrize("levels", [{7: 1}, {1: 255}, {1: -1}])
async def test_invalid_scene(
    dali: DaliModule, module: SimulatedModule, levels: dict[int, int]
) -> None:
    """Nothing is written if a lamp or brightness is wrong."""
    with pytest.raises(ValueError):
        await dali.scenes[3].store(levels)
    assert settings(module) == []


async def test_missed_setting_is_repeated(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """Settings are read back and written again if necessary."""
    module.lamps[3].ignored_settings = 2
    await dali.groups[7].add(3)
    assert module.lamps[3].groups == {7}
    module.lamps[3].ignored_settings = 1
    await dali.scenes[5].store({3: 9})
    assert module.lamps[3].scenes[5] == 9


async def test_failing_lamps_are_named(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """Problems with some lamps do not keep the others from being changed."""
    module.lamps[1].ignored_settings = 100
    del module.lamps[3]
    with pytest.raises(DaliError, match=r"Lamp 1 has not stored.*Lamp 3 does not"):
        await dali.groups[7].set_members([1, 2, 3, 40])
    assert dali.groups[7].members == [2, 40]
    assert not dali.lamps[3].available
    # A missing lamp that is not concerned is no problem
    await dali.groups[7].set_members([2])
    assert dali.groups[7].members == [2]


async def test_parallel_changes(dali: DaliModule, module: SimulatedModule) -> None:
    """The last change wins completely."""
    group, scene = dali.groups[7], dali.scenes[7]
    await asyncio.gather(
        group.set_members([1, 2]),
        scene.store({1: 5, 2: 6}),
        group.set_members([3]),
        scene.store({3: 7}),
    )
    assert group.members == [3]
    assert scene.levels == {3: 7}


async def test_returned_lamp_is_read_again(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """A lamp may have been replaced while it was gone."""
    del module.lamps[1]
    await dali._read_level(dali.lamps[1])
    module.lamps[1] = SimulatedLamp(groups={4})
    module.lamps[1].scenes[6] = 11
    await dali._find_returned_lamps()
    dali._wake.set()
    await dali.wait_for_scenes()
    assert dali.groups[2].members == [2]
    assert dali.groups[4].members == [1]
    assert dali.scenes[6].levels == {1: 11}
    assert dali.scenes[3].levels == {3: 0}


async def test_wait_for_scenes_ends_with_the_hub(
    hub: Hub, module: SimulatedModule
) -> None:
    """Nobody waits forever."""
    module.delay = 0.02
    (dali,) = hub.dali
    with pytest.raises(RuntimeError):
        await dali.wait_for_scenes()
    await dali.start()
    task = asyncio.create_task(dali.wait_for_scenes())
    await asyncio.sleep(0.05)
    await hub.stop()
    with pytest.raises(RuntimeError):
        await task


async def test_light_does_not_wait_for_scenes(
    hub: Hub, module: SimulatedModule
) -> None:
    """While the scenes are being read, a lamp waits for one query at most."""
    module.delay = 0.02
    (dali,) = hub.dali
    await dali.start()
    module.log.clear()
    await dali.lamps[1].set_level(7)
    assert (7, 0x02, 0, 0, 0) in module.log[:2]
