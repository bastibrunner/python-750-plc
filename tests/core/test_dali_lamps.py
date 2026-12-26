"""Test finding, switching and tracking DALI lamps."""

import asyncio
from collections.abc import AsyncGenerator
import logging
from typing import Any

import pytest

from wg750xxx.core import DaliError, DaliModule, Hub, ModbusError
from wg750xxx.core.dali import Lamp
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.ModuleConfig import ModuleConfig

from .dali_simulator import DaliModule as SimulatedModule, Lamp as SimulatedLamp
from .simulator import DI4, WagoSimulator
from .test_hub import WRITE_FUNCTIONS, config, record, wait_for

QUERY_LEVEL = 160


@pytest.fixture(autouse=True)
def short_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten all waiting times; polling is enabled by the tests that need it."""
    monkeypatch.setattr("wg750xxx.core.dali.bus.DaliBus.ANSWER_TIMEOUT", 0.03)
    monkeypatch.setattr("wg750xxx.core.dali.lamp._STEP_TIME", 0.02)
    monkeypatch.setattr(DaliModule, "CHECK_DELAY", 0.03)
    monkeypatch.setattr(DaliModule, "POLL_INTERVAL", 60)
    monkeypatch.setattr(DaliModule, "STATUS_INTERVAL", 60)


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler with a DALI master."""
    async with WagoSimulator.with_modules(DI4, 641) as simulator:
        yield simulator


@pytest.fixture
def module(plc: WagoSimulator) -> SimulatedModule:
    """Connect three lamps to the DALI master."""
    module = SimulatedModule(plc)
    module.lamps = {
        5: SimulatedLamp(level=100, fade_time=2),
        6: SimulatedLamp(min_level=85),
        40: SimulatedLamp(level=254, failure=True),
    }
    return module


@pytest.fixture
async def hub(plc: WagoSimulator, module: SimulatedModule) -> AsyncGenerator[Hub]:
    """Start a hub; the lamps are not searched yet."""
    async with Hub(config(plc)) as hub:
        yield hub


@pytest.fixture
async def dali(hub: Hub) -> DaliModule:
    """Find the lamps."""
    (dali,) = hub.dali
    await dali.start()
    for lamp in dali.lamps.values():
        lamp.fade_time = 0
    return dali


def level_queries(module: SimulatedModule) -> list[int]:
    """Return the lamps whose brightness was read."""
    return [d[1] >> 1 for d in module.log if d[0] == QUERY_LEVEL and not d[4]]


async def test_nothing_is_sent_before_start(
    hub: Hub, module: SimulatedModule, plc: WagoSimulator
) -> None:
    """Another program can use the DALI master while the hub only reads."""
    module.report(1, 0x0B, 0, 0, 0)
    await asyncio.sleep(0.1)
    assert not [request for request in plc.requests if request[0] in WRITE_FUNCTIONS]
    with pytest.raises(RuntimeError):
        await hub.dali[0].bus.reset_module()


async def test_find_lamps(hub: Hub, module: SimulatedModule) -> None:
    """All lamps are found with their state and become channels of the module."""
    (dali,) = hub.dali
    await dali.start()
    assert list(dali.lamps) == [5, 6, 40]
    assert [lamp.level for lamp in dali.lamps.values()] == [100, 0, 254]
    assert [lamp.is_on for lamp in dali.lamps.values()] == [True, False, True]
    assert [lamp.lamp_failure for lamp in dali.lamps.values()] == [False, False, True]
    assert all(lamp.available for lamp in dali.lamps.values())
    # Code 2 is one second according to the standard
    assert dali.lamps[5].fade_time == pytest.approx(1.0)
    assert hub.channels[-3:] == list(dali.lamps.values())
    assert dali.lamps[40].id == "2_641_40_dali"
    with pytest.raises(RuntimeError, match="already"):
        await dali.start()


async def test_configuration(
    plc: WagoSimulator, module: SimulatedModule, caplog: pytest.LogCaptureFixture
) -> None:
    """Names belong to lamp numbers; lamps that do not answer are kept."""
    lamps = [
        ChannelConfig(type="Dali", index=6, name="Bad"),
        ChannelConfig(type="Dali", index=9, name="Flur"),
    ]
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="DI", type="DI"),
        ModuleConfig(name="DALI", type="641", channels=lamps),
    ]
    async with Hub(config(plc, *modules)) as hub:
        # The names are not lost if the lamps are never searched
        assert [c.name for c in hub.config.modules[2].channels] == ["Bad", "Flur"]
        (dali,) = hub.dali
        await dali.start()
        assert "not found: 9" in caplog.text
        assert dali.lamps[6].name == "Bad"
        assert not dali.lamps[9].available
        assert dali.lamps[9].level is None
        assert dali.lamps[9].is_on is None
        saved = hub.config
    async with Hub(saved) as hub:
        await hub.dali[0].start()
        names = [lamp.name for lamp in hub.dali[0].lamps.values()]
        assert names == ["Dali 5", "Bad", "Flur", "Dali 40"]


@pytest.mark.parametrize(
    "lamps",
    [
        [ChannelConfig(type="Digital Out", index=1)],
        [ChannelConfig(type="Dali")],
        [ChannelConfig(type="Dali", index=64)],
        [ChannelConfig(type="Dali", index=1), ChannelConfig(type="Dali", index=1)],
        [ChannelConfig(type="Dali", index=1, signed=True)],
        [ChannelConfig(type="Dali", index=1, inverted=True)],
        [ChannelConfig(type="Dali", index=1, double_tap=False)],
    ],
)
async def test_invalid_configuration(
    plc: WagoSimulator, lamps: list[ChannelConfig]
) -> None:
    """Mistakes are reported when the hub starts."""
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="DI", type="DI"),
        ModuleConfig(name="DALI", type="641", channels=lamps),
    ]
    with pytest.raises(ValueError):
        await Hub(config(plc, *modules)).start()


async def test_switching(hub: Hub, dali: DaliModule, module: SimulatedModule) -> None:
    """The new brightness is known at once, checked later and reported once."""
    lamp = dali.lamps[5]
    changes = record(hub)
    module.log.clear()
    await lamp.set_level(180)
    assert lamp.level == module.lamps[5].level == 180
    await wait_for(lambda: level_queries(module) == [5])
    await asyncio.sleep(0.03)
    await lamp.turn_off()
    assert module.lamps[5].level == 0
    await lamp.turn_on()
    assert module.lamps[5].level == 180
    assert [(new, old) for _, new, old in changes] == [(180, 100), (0, 180), (180, 0)]
    with pytest.raises(ValueError):
        await lamp.set_level(255)
    assert lamp.level == 180


async def test_turn_on_without_known_level(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """A lamp that was never seen on is switched to the maximum."""
    await dali.lamps[6].turn_on()
    assert module.lamps[6].level == 254


async def test_limited_level_is_corrected(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """The lamp can not go as low as requested, which the check finds out."""
    changes = record(hub)
    await dali.lamps[6].set_level(10)
    await wait_for(lambda: dali.lamps[6].level == 85)
    assert [new for _, new, _ in changes] == [10, 85]


async def test_relative_commands(dali: DaliModule, module: SimulatedModule) -> None:
    """The result of steps is read from the lamp."""
    lamp = dali.lamps[5]
    await lamp.step_up()
    await wait_for(lambda: lamp.level == 101)
    await lamp.step_down()
    await lamp.step_down()
    await wait_for(lambda: lamp.level == 99)
    await lamp.recall_max_level()
    await wait_for(lambda: lamp.level == 254)
    await lamp.recall_min_level()
    await wait_for(lambda: lamp.level == 1)


async def test_check_waits_for_fading(
    dali: DaliModule, module: SimulatedModule
) -> None:
    """While fading the lamp would answer with a value in between."""
    dali.lamps[5].fade_time = 0.3
    module.log.clear()
    await dali.lamps[5].set_level(10)
    await asyncio.sleep(0.2)
    assert level_queries(module) == []
    await wait_for(lambda: level_queries(module) == [5])


async def test_all_lamps(hub: Hub, dali: DaliModule, module: SimulatedModule) -> None:
    """One command switches all lamps and updates their state."""
    module.log.clear()
    await dali.all.set_level(120)
    assert [data[0] for data in module.log] == [120]
    assert [lamp.level for lamp in dali.lamps.values()] == [120] * 3
    await dali.all.turn_off()
    assert [lamp.level for lamp in dali.lamps.values()] == [0] * 3


async def test_dimming_reports_no_outdated_levels(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """Values that were replaced before they were sent are not reported."""
    module.delay = 0.02
    changes = record(hub)
    lamp = dali.lamps[5]
    await asyncio.gather(*(lamp.set_level(value) for value in (10, 20, 30, 40)))
    await wait_for(lambda: lamp.level == 40)
    assert 20 not in [new for _, new, _ in changes]
    assert 30 not in [new for _, new, _ in changes]


async def test_outdated_answer_is_ignored(
    hub: Hub, dali: DaliModule, module: SimulatedModule
) -> None:
    """A brightness read before a command must not replace the new one."""
    changes = record(hub)
    lamp = dali.lamps[5]
    module.delay = 0.03
    module.lamps[5].level = 33
    task = asyncio.create_task(dali._read_level(lamp))
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    await lamp.set_level(200)
    await task
    assert [new for _, new, _ in changes] == [200]


async def test_switched_by_others(
    hub: Hub,
    dali: DaliModule,
    module: SimulatedModule,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changes made without the hub are found, switching sooner than dimming."""
    monkeypatch.setattr(DaliModule, "POLL_INTERVAL", 0.02)
    dali._schedule_check(dali.lamps[5], 0)  # start with the new interval
    dali._task.cancel()
    dali._task = asyncio.create_task(dali._track())
    module.lamps[40].level = 0
    module.lamps[6].level = 90
    await wait_for(lambda: dali.lamps[40].level == 0 and dali.lamps[6].level == 90)
    module.lamps[6].level = 95
    await wait_for(lambda: dali.lamps[6].level == 95)


async def test_missing_lamp_returns(
    dali: DaliModule, module: SimulatedModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Loss and return of a lamp are reported; it is not asked in vain meanwhile."""
    # Reading them would find out about the missing lamp as well
    await dali.wait_for_scenes()
    lamp = dali.lamps[5]
    states: list[bool] = []
    lamp.subscribe_status(lambda lamp: states.append(lamp.available))
    missing = module.lamps.pop(5)
    await lamp.set_level(50)
    await wait_for(lambda: not lamp.available)
    module.log.clear()
    await dali._poll()
    assert 5 not in level_queries(module)
    module.lamps[5] = missing
    await dali._find_returned_lamps()
    assert lamp.level == 100
    assert states == [False, True]


async def test_failures(dali: DaliModule, module: SimulatedModule) -> None:
    """Defective lamps are reported when they change; a failing callback is harmless."""
    reports: list[Any] = []

    def fail(_: Lamp) -> None:
        raise RuntimeError

    dali.lamps[5].subscribe_status(fail)
    unsubscribe = dali.lamps[5].subscribe_status(
        lambda lamp: reports.append(lamp.lamp_failure)
    )
    module.lamps[5].failure = True
    await dali._read_failures()
    await dali._read_failures()
    assert reports == [True]
    unsubscribe()
    module.lamps[5].failure = False
    await dali._read_failures()
    assert reports == [True]


async def test_failed_command(dali: DaliModule, module: SimulatedModule) -> None:
    """If a command fails, the real brightness is read."""
    module.errors = 0x20
    with pytest.raises(DaliError):
        await dali.lamps[5].set_level(77)
    assert dali.lamps[5].level == 100
    module.errors = 0
    await wait_for(lambda: dali.lamps[5].level == 77)


async def test_connection_lost(
    hub: Hub,
    dali: DaliModule,
    module: SimulatedModule,
    plc: WagoSimulator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tracking continues after the connection is back."""
    monkeypatch.setattr(DaliModule, "POLL_INTERVAL", 0.05)
    dali._schedule_check(dali.lamps[5], 0)
    dali._task.cancel()
    dali._task = asyncio.create_task(dali._track())
    await plc.stop()
    with pytest.raises(ModbusError):
        await dali.lamps[5].set_level(1)
    module.lamps[5].level = 66
    await plc.start()
    await wait_for(lambda: dali.lamps[5].level == 66)


async def test_failed_start_can_be_repeated(hub: Hub, module: SimulatedModule) -> None:
    """After a failed start nothing is left behind."""
    (dali,) = hub.dali
    module.errors = 0x40
    with pytest.raises(DaliError, match="general module error"):
        await dali.start()
    assert not dali.lamps
    module.errors = 0
    await dali.start()
    assert len(dali.lamps) == 3
    assert len(hub.channels) == 7


async def test_stop_while_tracking(
    hub: Hub, dali: DaliModule, caplog: pytest.LogCaptureFixture
) -> None:
    """Stopping ends the background task without errors."""
    await dali.lamps[5].set_level(3)
    with caplog.at_level(logging.WARNING):
        await hub.stop()
    assert not caplog.records
    assert dali._task is None
