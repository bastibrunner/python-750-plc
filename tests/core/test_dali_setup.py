"""Test settings of the DALI lamps, their numbers and diagnosis."""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

import pytest

from wg750xxx.core import DaliError, DaliModule, DaliNoAnswerError, Hub
from wg750xxx.core.dali import LampInfo, LampSettings, ModuleSetup, ModuleVersion

from .dali_simulator import DaliModule as SimulatedModule, Lamp as SimulatedLamp
from .simulator import DI4, WagoSimulator
from .test_dali_groups import settings
from .test_dali_lamps import short_times  # noqa: F401
from .test_hub import config, record, wait_for


@pytest.fixture(autouse=True)
def short_setup_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the waiting times of the setup."""
    monkeypatch.setattr("wg750xxx.core.dali.lamp_setup._RESET_TIME", 0.01)
    monkeypatch.setattr("wg750xxx.core.dali.lamp._BLINK_TIME", 0.02)
    monkeypatch.setattr(ModuleSetup, "NOTICE_TIMEOUT", 0.3)


@pytest.fixture
async def module() -> AsyncGenerator[SimulatedModule]:
    """Start a DALI master with three lamps."""
    async with WagoSimulator.with_modules(DI4, 641) as plc:
        module = SimulatedModule(plc)
        module.lamps = {
            1: SimulatedLamp(level=100, groups={2}),
            2: SimulatedLamp(level=50, min_level=10, physical_min_level=5),
            3: SimulatedLamp(failure=True),
        }
        module.lamps[1].scenes[3] = 80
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


async def test_query_settings(dali: DaliModule, module: SimulatedModule) -> None:
    """All settings are read without changing anything."""
    lamp = module.lamps[2]
    lamp.fade_time, lamp.fade_rate, lamp.power_on_level = 4, 15, 255
    assert await dali.lamps[2].setup.query_settings() == LampSettings(
        min_level=10,
        max_level=254,
        physical_min_level=5,
        power_on_level=None,
        system_failure_level=254,
        fade_time=2.0,
        fade_rate=pytest.approx(2.8, abs=0.05),
    )
    assert dali.lamps[2].fade_time == 2.0
    assert settings(module) == []


async def test_change_settings(dali: DaliModule, module: SimulatedModule) -> None:
    """Every setting arrives in the right place, and only in this lamp."""
    setup, lamp = dali.lamps[2].setup, module.lamps[2]
    assert await setup.set_fade_time(2.1) == 2.0
    assert await setup.set_fade_rate(45) == pytest.approx(44.7, abs=0.05)
    await setup.set_min_level(20)
    await setup.set_max_level(200)
    await setup.set_power_on_level(None)
    await setup.set_system_failure_level(0)
    assert (lamp.fade_time, lamp.fade_rate) == (4, 7)
    assert (lamp.min_level, lamp.max_level) == (20, 200)
    assert (lamp.power_on_level, lamp.system_failure_level) == (255, 0)
    assert dali.lamps[2].fade_time == 2.0
    assert module.lamps[1].max_level == 254
    # Nothing is written if it is already stored
    module.log.clear()
    await setup.set_max_level(200)
    await setup.set_fade_time(2)
    assert settings(module) == []
    assert await setup.set_fade_time(0) == 0
    assert await setup.set_fade_time(90.5) == pytest.approx(90.5, abs=0.02)


async def test_new_limit_changes_the_brightness(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """The brightness is read again, as the lamp has to follow the limit."""
    changes = record(hub)
    await dali.lamps[1].setup.set_max_level(60)
    await wait_for(lambda: bool(changes))
    assert [(new, old) for _, new, old in changes] == [(60, 100)]


@pytest.mark.parametrize(
    "change",
    [
        lambda setup: setup.set_fade_time(-1),
        lambda setup: setup.set_fade_time(100),
        lambda setup: setup.set_fade_rate(0),
        lambda setup: setup.set_min_level(4),
        lambda setup: setup.set_min_level(255),
        lambda setup: setup.set_max_level(9),
        lambda setup: setup.set_max_level(255),
        lambda setup: setup.set_power_on_level(255),
        lambda setup: setup.reset(),
    ],
)
async def test_invalid_settings(
    dali: DaliModule, module: SimulatedModule, change: Callable[[Any], Awaitable[None]]
) -> None:
    """Nothing is written for values the lamp can not store, or without confirmation."""
    with pytest.raises(ValueError):
        await change(dali.lamps[2].setup)
    assert settings(module) == []


async def test_missed_setting(dali: DaliModule, module: SimulatedModule) -> None:
    """Settings are repeated, but not forever."""
    module.lamps[1].ignored_settings = 2
    await dali.lamps[1].setup.set_max_level(200)
    assert module.lamps[1].max_level == 200
    module.lamps[1].ignored_settings = 100
    with pytest.raises(DaliError, match="Lamp 1 has not stored the highest"):
        await dali.lamps[1].setup.set_max_level(100)
    del module.lamps[2]
    with pytest.raises(DaliNoAnswerError, match="Lamp 2 does not answer"):
        await dali.lamps[2].setup.query_settings()


async def test_diagnosis(dali: DaliModule, module: SimulatedModule) -> None:
    """The state in detail, fixed properties and versions of the module."""
    status = await dali.lamps[3].setup.query_status()
    assert (status.lamp_failure, status.ballast_failure) == (True, False)
    assert not status.is_on
    module.lamps[3].failure = False
    module.lamps[3].level = 5
    status = await dali.lamps[3].setup.query_status()
    assert (status.lamp_failure, status.is_on) == (False, True)
    assert not dali.lamps[3].lamp_failure
    info = await dali.lamps[3].setup.query_info()
    assert info == LampInfo(version=1, device_type=6, long_address=0x123456)
    assert await dali.setup.query_version() == ModuleVersion(software=7, hardware=4)


async def test_reset(dali: DaliModule, module: SimulatedModule) -> None:
    """Everything is deleted in this lamp and known to be so."""
    module.lamps[1].ignored_settings = 1
    module.lamps[2].groups = {2}
    await dali.lamps[1].setup.reset(confirm=True)
    await dali.wait_for_scenes()
    assert dali.groups[2].members == []
    assert dali.scenes[3].levels == {}
    assert dali.lamps[1].level == 254
    assert module.lamps[2].groups == {2}
    module.lamps[1].is_reset = False
    module.lamps[1].ignored_settings = 100
    with pytest.raises(DaliError, match="Lamp 1 has not been reset"):
        await dali.lamps[1].setup.reset(confirm=True)


@pytest.mark.parametrize("blink_time", [0.0, 0.05])
async def test_blink(
    dali: DaliModule, module: SimulatedModule, blink_time: float
) -> None:
    """Afterwards the lamp is as before, whenever the module confirms."""
    module.blink_time = blink_time
    await dali.lamps[2].blink(2)
    assert module.lamps[2].level == dali.lamps[2].level == 50
    assert (0, 0x05, 0, 2, 5) in module.log
    await dali.lamps[3].blink()
    assert module.lamps[3].level == 0
    await dali.all.blink(1)
    assert [lamp.level for lamp in module.lamps.values()] == [100, 50, 0]
    with pytest.raises(ValueError):
        await dali.lamps[2].blink(0)


@pytest.mark.parametrize("blink_time", [0.0, 0.05])
async def test_switched_while_blinking(
    dali: DaliModule, module: SimulatedModule, blink_time: float
) -> None:
    """The brightness somebody has chosen in the meantime is kept."""
    module.blink_time = blink_time
    task = asyncio.create_task(dali.lamps[2].blink(3))
    await asyncio.sleep(0.03)
    await dali.lamps[2].set_level(77)
    await task
    assert module.lamps[2].level == dali.lamps[2].level == 77


async def test_assign_new_lamps(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """New lamps can be used at once, others keep their number and state."""
    changes = record(hub)
    module.without_address = [SimulatedLamp(groups={4}), SimulatedLamp()]
    module.without_address[0].scenes[6] = 11
    assert await dali.setup.assign_new_lamps() == [0, 4]
    await dali.wait_for_scenes()
    assert dali.groups[4].members == [0]
    assert dali.scenes[6].levels == {0: 11}
    assert dali.lamps[4].level == 254
    assert changes == []
    assert {0, 4} <= {channel.config.index for channel in hub.modules[-1].channels}
    await dali.lamps[4].set_level(9)
    assert module.lamps[4].level == 9
    module.without_address = [SimulatedLamp()]
    assert await dali.setup.assign_new_lamps(light_up=False) == [5]
    assert module.lamps[5].level == 0
    assert await dali.setup.assign_new_lamps() == []


async def test_find_lamps(hub: Hub, dali: DaliModule, module: SimulatedModule) -> None:
    """Lamps that already have a number are added."""
    del module.lamps[1]
    module.lamps[9] = SimulatedLamp(level=8)
    assert await dali.setup.find_lamps() == [9]
    assert dali.lamps[9].level == 8
    assert not dali.lamps[1].available
    # It may come back with everything it had
    assert dali.groups[2].members == [1]
    assert await dali.setup.find_lamps() == []


async def test_reassign_all_lamps(dali: DaliModule, module: SimulatedModule) -> None:
    """Everything is read again, as each number may belong to another lamp."""
    lamp_1, lamp_3 = module.lamps[1], module.lamps[3]
    assert await dali.setup.reassign_all_lamps(confirm=True) == [0, 1, 2]
    await dali.wait_for_scenes()
    assert (module.lamps[0], module.lamps[2]) == (lamp_3, lamp_1)
    assert dali.groups[2].members == [2]
    assert dali.scenes[3].levels == {2: 80}
    assert (dali.lamps[0].lamp_failure, dali.lamps[3].available) == (True, False)
    assert dali.lamps[3].level is None


async def test_last_brightness_of_another_lamp(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """A lamp is not switched on with what another one had with this number."""
    await dali.lamps[1].turn_off()
    await dali.setup.reassign_all_lamps(confirm=True, light_up=False)
    assert dali.lamps[2].level == 0
    await dali.lamps[2].turn_on()
    assert module.lamps[2].level == 254


async def test_separate_lamps(dali: DaliModule, module: SimulatedModule) -> None:
    """Two lamps with the same number can be told apart afterwards."""
    module.twins[1] = SimulatedLamp(groups={5})
    assert await dali.setup.separate_lamps(1, confirm=True) == [0, 1, 2, 3]
    assert dali.groups[2].members == [0]
    assert dali.groups[5].members == [1]


async def test_change_number(dali: DaliModule, module: SimulatedModule) -> None:
    """Groups and scenes move with the lamp."""
    await dali.setup.change_number(1, 7)
    await dali.wait_for_scenes()
    assert sorted(module.lamps) == [2, 3, 7]
    assert dali.groups[2].members == [7]
    assert dali.scenes[3].levels == {7: 80}
    assert not dali.lamps[1].available
    with pytest.raises(ValueError, match="already is a lamp 3"):
        await dali.setup.change_number(2, 3)
    with pytest.raises(ValueError, match="no lamp 1"):
        await dali.setup.change_number(1, 8)
    assert sorted(module.lamps) == [2, 3, 7]


async def test_change_number_fails(
    dali: DaliModule, module: SimulatedModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The result is checked, and the lamp can still be used."""
    execute = module._macro
    monkeypatch.setattr(
        module, "_macro", lambda *data: None if data[3] == 0x04 else execute(*data)
    )
    with pytest.raises(DaliError, match="has not been changed"):
        await dali.setup.change_number(1, 7)
    assert dali.lamps[1].available
    assert dali.groups[2].members == [1]


async def test_delete_numbers(dali: DaliModule, module: SimulatedModule) -> None:
    """The lamps are gone until they get a new number."""
    await dali.setup.delete_number(1, confirm=True)
    assert not dali.lamps[1].available
    assert dali.groups[2].members == []
    assert await dali.setup.assign_new_lamps() == [0]
    assert dali.groups[2].members == [0]
    await dali.setup.delete_all_numbers(confirm=True)
    assert not module.lamps
    assert not any(lamp.available for lamp in dali.lamps.values())


@pytest.mark.parametrize(
    "change",
    [
        lambda setup: setup.reassign_all_lamps(),
        lambda setup: setup.separate_lamps(1),
        lambda setup: setup.delete_number(1),
        lambda setup: setup.delete_all_numbers(),
        lambda setup: setup.delete_number(1, confirm=1),
    ],
)
async def test_confirmation_is_needed(
    dali: DaliModule, module: SimulatedModule, change: Callable[[Any], Awaitable[None]]
) -> None:
    """Nothing is sent without it."""
    module.log.clear()
    with pytest.raises(ValueError, match="confirm=True"):
        await change(dali.setup)
    assert module.log == []


async def test_failed_assignment(
    dali: DaliModule, module: SimulatedModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error is reported, and lamps that have a number nevertheless are found."""
    module.without_address = [SimulatedLamp()]
    assign = module._assign

    def fail(lamps: int, *, keep_brightness: bool) -> None:
        assign(lamps, keep_brightness=keep_brightness)
        module.errors = 0x20
        asyncio.get_running_loop().call_later(0.002, setattr, module, "errors", 0)

    monkeypatch.setattr(module, "_assign", fail)
    with pytest.raises(DaliError, match="reports"):
        await dali.setup.assign_new_lamps()
    module.errors = 0
    await dali.setup.find_lamps()
    assert dali.lamps[0].available


async def test_changes_wait_for_each_other(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """Members are not stored while the numbers change."""
    await asyncio.gather(
        dali.setup.reassign_all_lamps(confirm=True), dali.groups[8].set_members([1])
    )
    assert dali.groups[8].members == [1]
    assert module.lamps[1].groups == {8}
