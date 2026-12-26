"""Test the queue, the handshake and the commands of the DALI master."""

import asyncio
from collections.abc import AsyncGenerator
import logging

import pytest

from wg750xxx.core import (
    DaliBus,
    DaliError,
    DaliNoAnswerError,
    DaliTimeoutError,
    Hub,
    ModbusError,
)
from wg750xxx.core.dali import (
    BROADCAST,
    Address,
    Answer,
    Command,
    Macro,
    Priority,
    command,
    level,
    macro,
)

from .dali_simulator import DaliModule, Lamp
from .simulator import DI4, WagoSimulator
from .test_hub import config, wait_for

LAMP = Address.lamp(5)
LEVEL_QUERY = command(LAMP, Command.QUERY_ACTUAL_LEVEL)


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler with a DALI master behind another module."""
    async with WagoSimulator.with_modules(DI4, 404, 641) as simulator:
        yield simulator


@pytest.fixture
def module(plc: WagoSimulator) -> DaliModule:
    """Connect three lamps to the DALI master."""
    module = DaliModule(plc, inputs=3, holding=3)
    module.lamps = {5: Lamp(level=100), 6: Lamp(groups={2}), 40: Lamp(groups={2})}
    return module


@pytest.fixture
async def hub(plc: WagoSimulator, module: DaliModule) -> AsyncGenerator[Hub]:
    """Start a hub."""
    async with Hub(config(plc)) as hub:
        yield hub


@pytest.fixture
async def bus(hub: Hub, monkeypatch: pytest.MonkeyPatch) -> DaliBus:
    """Return the DALI bus with short waiting times."""
    monkeypatch.setattr(DaliBus, "ANSWER_TIMEOUT", 0.05)
    monkeypatch.setattr(DaliBus, "BUSY_TIMEOUT", 0.2)
    (dali,) = hub.dali
    dali.bus.start()
    return dali.bus


def test_encoding() -> None:
    """The bytes are at the places given in the manual."""
    # Direct brightness, selection bit 0
    assert level(LAMP, 254).words(0b01) == [0xFE01, 0x000A, 0]
    # Standard command, selection bit 1
    assert command(Address.group(2), Command.OFF).words(0) == [0, 0x0085, 0]
    assert command(BROADCAST, Command.GO_TO_SCENE, 3).words(0) == [0x1300, 0x00FF, 0]
    # Set fade time 4: D1 address, D2 command, D3 value, D4 macro
    request = macro(
        Macro.STORE, LAMP, parameter_2=Command.STORE_DTR_AS_FADE_TIME, parameter_1=4
    )
    assert request.words(0b10) == [0x0002, 0x2E0B, 0x0104]


def test_answer_bits() -> None:
    """Bytes 1, 3, 4 and 5 hold the lamps in ascending order."""
    answer = Answer.from_words([0x0100, 0x0200, 0x8004])
    assert answer.bits == [0, 9, 18, 31]


def test_command_table() -> None:
    """Codes, repetition and answers follow the manual."""
    codes = [code for code in Command if command_of(code).twice]
    assert min(codes) == 32
    assert max(codes) == 128
    assert all(command_of(code).has_answer == (code >= 144) for code in Command)
    assert max(Macro) == 0x24


def command_of(code: Command):
    """Create a command, with a number if it needs one."""
    try:
        return command(LAMP, code)
    except ValueError:
        return command(LAMP, code, 0)


@pytest.mark.parametrize(
    "create",
    [
        lambda: Address.lamp(64),
        lambda: Address.group(16),
        lambda: level(LAMP, 255),
        lambda: level(LAMP, -1),
        lambda: command(LAMP, Command.GO_TO_SCENE),
        lambda: command(LAMP, Command.GO_TO_SCENE, 16),
        lambda: command(LAMP, Command.OFF, 1),
        lambda: macro(Macro.BLINK, LAMP, parameter_1=256),
    ],
)
def test_invalid_requests(create) -> None:
    """Wrong numbers would address other lamps or commands."""
    with pytest.raises(ValueError):
        create()


async def test_switch_and_query(bus: DaliBus, module: DaliModule) -> None:
    """Lamps, groups and all lamps are switched; the other modules are not touched."""
    await bus.send(level(LAMP, 180))
    assert (await bus.query(LEVEL_QUERY)).value == 180
    await bus.send(level(Address.group(2), 60))
    assert [lamp.level for lamp in module.lamps.values()] == [180, 60, 60]
    assert (await bus.query(macro(Macro.QUERY_LAMP_ON_32_63))).bits == [8]
    await bus.send(command(BROADCAST, Command.OFF))
    assert [lamp.level for lamp in module.lamps.values()] == [0, 0, 0]
    assert module.plc.holding[:3] == [0, 0, 0]


async def test_settings(bus: DaliBus, module: DaliModule) -> None:
    """Settings are sent twice or stored with the macro, then a scene can be recalled."""
    lamp = module.lamps[5]
    await bus.send(command(LAMP, Command.ADD_TO_GROUP, 9), Priority.SETUP)
    assert lamp.groups == {9}
    store = Command.STORE_DTR_AS_SCENE + 3
    await bus.send(macro(Macro.STORE, LAMP, parameter_2=store, parameter_1=77))
    await bus.send(command(BROADCAST, Command.GO_TO_SCENE, 3))
    assert [lamp.level for lamp in module.lamps.values()] == [77, 0, 0]


async def test_no_answer(bus: DaliBus) -> None:
    """A missing lamp does not answer; the next request works."""
    with pytest.raises(DaliNoAnswerError):
        await bus.query(command(Address.lamp(9), Command.QUERY_BALLAST))
    assert (await bus.query(LEVEL_QUERY)).value == 100


async def test_answer_of_other_lamp(bus: DaliBus, module: DaliModule) -> None:
    """A late answer is reported, but not taken for the answer of another lamp."""
    messages: list[Answer] = []
    bus.subscribe(messages.append)
    module.delay = 0.03
    task = asyncio.create_task(bus.query(LEVEL_QUERY))
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    module.report(33, 0x0D, 0, 0, 0)
    assert (await task).value == 100
    assert [message.value for message in messages] == [33]


async def test_message_without_request(bus: DaliBus, module: DaliModule) -> None:
    """Messages of the module are fetched and accepted while nothing is sent."""
    messages: list[Answer] = []
    unsubscribe = bus.subscribe(messages.append)
    module.report(1, 0x0B, 0, 0, 0)
    module.report(2, 0x0B, 0, 0, 0)
    await wait_for(lambda: len(messages) == 2)
    unsubscribe()
    module.report(3, 0x0B, 0, 0, 0)
    await wait_for(lambda: not (module.control ^ module.status) & 2)
    assert [message.value for message in messages] == [1, 2]
    assert module.log == []


async def test_switching_overtakes_queries(bus: DaliBus, module: DaliModule) -> None:
    """A lamp only waits for the request being executed, not for the other ones."""
    queries = [asyncio.create_task(bus.query(LEVEL_QUERY)) for _ in range(20)]
    await wait_for(lambda: len(module.log) >= 2)
    before = len(module.log)
    await bus.send(level(LAMP, 1))
    assert module.log.index((1, 0x0A, 0, 0, 0)) <= before + 1
    await asyncio.gather(*queries)


async def test_other_modules_are_not_delayed(
    hub: Hub, bus: DaliBus, module: DaliModule, plc: WagoSimulator
) -> None:
    """Buttons are polled as usual while the DALI master works on a command."""
    module.delay = 0.5
    task = asyncio.create_task(bus.send(level(LAMP, 1)))
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    loop = asyncio.get_running_loop()
    longest = 0.0
    for index in range(8):
        button = hub.modules[1].channels[index % 4]
        start = loop.time()
        plc.discrete[index % 4] = not button.value
        await wait_for(lambda button=button, old=button.value: button.value != old)
        longest = max(longest, loop.time() - start)
    assert not task.done()
    assert longest < 0.1
    await task


async def test_only_latest_level_is_sent(bus: DaliBus, module: DaliModule) -> None:
    """While dimming, outdated values are dropped, also for other callers."""
    module.delay = 0.03
    sends = [bus.send(level(LAMP, value)) for value in (10, 20, 30, 40)]
    await asyncio.gather(*sends)
    assert [data[0] for data in module.log] in ([10, 40], [40])
    assert module.lamps[5].level == 40


async def test_order_is_kept_for_groups(bus: DaliBus, module: DaliModule) -> None:
    """A newer value must not be sent before a group command between both."""
    lamp, other, group = Address.lamp(6), Address.lamp(40), Address.group(2)
    module.delay = 0.03
    await asyncio.gather(
        *(
            bus.send(request)
            for request in (
                level(LAMP, 1),
                level(lamp, 10),
                level(group, 50),
                level(lamp, 20),
                level(other, 30),
                level(lamp, 25),
            )
        )
    )
    assert module.lamps[6].level == 25
    assert module.lamps[40].level == 30


async def test_cancelled_request(bus: DaliBus, module: DaliModule) -> None:
    """A waiting request nobody waits for is dropped, a running one is completed."""
    module.delay = 0.05
    running = asyncio.create_task(bus.send(level(LAMP, 1)))
    waiting = asyncio.create_task(bus.send(level(Address.lamp(6), 99)))
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    running.cancel()
    waiting.cancel()
    assert (await bus.query(LEVEL_QUERY)).value == 1
    assert module.lamps[6].level == 0


async def test_reset_of_stuck_module(bus: DaliBus, module: DaliModule) -> None:
    """Without confirmation requests fail until the module is reset."""
    module.stuck = True
    with pytest.raises(DaliTimeoutError, match="did not confirm"):
        await bus.send(level(LAMP, 1))
    with pytest.raises(DaliTimeoutError, match="still busy"):
        await bus.send(level(LAMP, 2))
    await bus.reset_module()
    await bus.send(level(LAMP, 3))
    assert module.lamps[5].level == 3
    assert {data[4] for data in module.log if data[1] != 0x0A} <= {Macro.QUERY_VERSION}


async def test_reported_errors(bus: DaliBus, module: DaliModule) -> None:
    """Bus errors fail the request; a defective lamp somewhere does not."""
    module.errors = 0x20
    with pytest.raises(DaliError, match="bus error"):
        await bus.send(level(LAMP, 1))
    module.errors = 0x08
    await bus.send(level(LAMP, 2))
    assert bus.lamp_error


async def test_connection_lost(
    bus: DaliBus, module: DaliModule, plc: WagoSimulator, hub: Hub
) -> None:
    """Nothing that was waiting is sent after the connection is back."""
    module.delay = 0.1
    lamps = [Address.lamp(number) for number in (5, 6, 40)]
    tasks = [asyncio.create_task(bus.send(level(lamp, 9))) for lamp in lamps]
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    await plc.stop()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert all(isinstance(result, ModbusError) for result in results)
    # The hub may notice the loss later than the bus
    await wait_for(lambda: not hub.available)
    await plc.start()
    await wait_for(lambda: hub.available and len(module.log) == 1)
    await bus.send(level(LAMP, 7))
    assert [data[0] for data in module.log] == [9, 7]


async def test_short_interruption(
    bus: DaliBus, module: DaliModule, plc: WagoSimulator
) -> None:
    """Waiting requests are also given up if the controller is back at once."""
    module.delay = 0.1
    lamps = [Address.lamp(number) for number in (5, 6, 40)]
    tasks = [asyncio.create_task(bus.send(level(lamp, 9))) for lamp in lamps]
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    # Cut the connection while a request is on its way
    plc.delays = [0.05]
    await wait_for(lambda: not plc.delays)
    plc.disconnect_all()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert all(isinstance(result, ModbusError) for result in results)
    await bus.send(level(LAMP, 7))
    assert [data[0] for data in module.log] == [9, 7]


async def test_slow_repetition_is_logged(
    bus: DaliBus, module: DaliModule, caplog: pytest.LogCaptureFixture
) -> None:
    """Lamps ignore settings that are not repeated in time."""
    module.delay = 0.12
    with caplog.at_level(logging.WARNING):
        await bus.send(command(LAMP, Command.ADD_TO_GROUP, 1))
    assert "may have ignored" in caplog.text


async def test_stop(hub: Hub, bus: DaliBus, module: DaliModule) -> None:
    """Lamps are still switched, queries are given up, later requests are rejected."""
    module.delay = 0.03
    sends = [
        asyncio.create_task(bus.send(level(Address.lamp(number), 9)))
        for number in (5, 6, 40)
    ]
    query = asyncio.create_task(bus.query(LEVEL_QUERY))
    await asyncio.sleep(0)
    await hub.stop()
    await asyncio.gather(*sends)
    assert [lamp.level for lamp in module.lamps.values()] == [9, 9, 9]
    with pytest.raises(RuntimeError, match="stopping"):
        await query
    with pytest.raises(RuntimeError, match="not running"):
        await bus.send(level(LAMP, 1))


async def test_stop_with_stuck_module(
    hub: Hub, bus: DaliBus, module: DaliModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stopping does not wait forever."""
    monkeypatch.setattr("wg750xxx.core.hub.STOP_TIMEOUT", 0.1)
    module.stuck = True
    task = asyncio.create_task(bus.send(level(LAMP, 1)))
    await wait_for(lambda: bool(module.control ^ module.status) & 1)
    async with asyncio.timeout(1):
        await hub.stop()
    with pytest.raises(RuntimeError, match="stopped"):
        await task
