"""Test the counter against a simulated 750-404."""

import asyncio
from collections.abc import AsyncGenerator

import pytest

from wg750xxx.core import Counter, Hub, ModbusConnectionError
from wg750xxx.HubConfig import HubConfig
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.ModuleConfig import ModuleConfig

from .simulator import WagoSimulator
from .test_hub import record, wait_for

SET, LOCK = 0x20, 0x10


class CounterModule:
    """750-404 as described in its manual."""

    def __init__(self, plc: WagoSimulator, address: int) -> None:
        """Connect the module to the process image."""
        self.plc = plc
        self.address = address
        self.confirm = True
        self.controls: list[int] = []

    @property
    def control(self) -> int:
        """Return the control byte."""
        return self.plc.holding[self.address]

    @property
    def reading(self) -> int:
        """Return the counter reading."""
        low, high = self.plc.inputs[self.address + 1 : self.address + 3]
        return high << 16 | low

    @reading.setter
    def reading(self, value: int) -> None:
        self.plc.inputs[self.address + 1 : self.address + 3] = [
            value & 0xFFFF,
            value >> 16,
        ]

    def react(self) -> None:
        """React to written outputs."""
        if not self.controls or self.controls[-1] != self.control:
            self.controls.append(self.control)
        if self.confirm:
            self.plc.inputs[self.address] = self.control & (SET | LOCK)
        if self.control & SET:
            start = self.address + 1
            self.plc.inputs[start : start + 2] = self.plc.holding[start : start + 2]

    def pulse(self) -> None:
        """Count a pulse unless the counter is halted."""
        if not self.control & (SET | LOCK):
            self.reading = (self.reading + 1) & 0xFFFFFFFF


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler with two counters."""
    async with WagoSimulator.with_modules(404, 404) as simulator:
        yield simulator


@pytest.fixture
def module(plc: WagoSimulator) -> CounterModule:
    """Simulate the second counter."""
    module = CounterModule(plc, 3)
    module.reading = 0x00020003
    plc.on_write = module.react
    return module


@pytest.fixture
async def hub(plc: WagoSimulator, module: CounterModule) -> AsyncGenerator[Hub]:
    """Start a hub."""
    settings = HubConfig(host="127.0.0.1", port=plc.port, update_interval=10)
    async with Hub(settings) as hub:
        yield hub


@pytest.fixture
def counter(hub: Hub, monkeypatch: pytest.MonkeyPatch) -> Counter:
    """Return the second counter, with shorter times."""
    monkeypatch.setattr(Counter, "CONFIRMATION_TIMEOUT", 0.15)
    monkeypatch.setattr(Counter, "RELEASE_INTERVAL", 0.05)
    (counter,) = hub.modules[2].channels
    assert isinstance(counter, Counter)
    counter.config.update_interval = 0
    return counter


async def test_reading(hub: Hub, counter: Counter, module: CounterModule) -> None:
    """The low word comes first; a carry into the high word is one change."""
    assert counter.id == "2_404_0_counter_32bit"
    assert counter.value == 0x00020003
    changes = record(hub)
    module.reading = 0x0002FFFF
    await wait_for(lambda: counter.value == 0x0002FFFF)
    module.pulse()
    await wait_for(lambda: counter.value == 0x00030000)
    assert [new for _, new, _ in changes] == [0x0002FFFF, 0x00030000]


@pytest.mark.parametrize("value", [0, 100, 0x12345678, 0xFFFFFFFF])
async def test_write(
    counter: Counter, module: CounterModule, plc: WagoSimulator, value: int
) -> None:
    """The reading is set, the counter runs again and its neighbour is untouched."""
    await counter.write(value)
    assert counter.value == module.reading == value
    assert module.controls == [0, SET, 0]
    module.pulse()
    assert module.reading == (value + 1) & 0xFFFFFFFF
    assert plc.holding[:3] == [0, 0, 0]


async def test_parallel_writes(counter: Counter, module: CounterModule) -> None:
    """Commands are executed one after the other."""
    await asyncio.gather(*(counter.write(value) for value in range(1, 6)))
    assert counter.value == 5
    assert module.controls == [0] + [SET, 0] * 5


async def test_slow_module(
    counter: Counter, module: CounterModule, plc: WagoSimulator
) -> None:
    """An old confirmation is not taken for the one of the next command."""
    loop = asyncio.get_running_loop()
    plc.on_write = lambda: loop.call_later(0.03, module.react)
    for value in (7, 8, 9):
        await counter.write(value)
        assert module.reading == value


async def test_other_control_bits_are_kept(
    counter: Counter, module: CounterModule, plc: WagoSimulator
) -> None:
    """Locking and outputs switched by others survive setting the reading."""
    plc.holding[3] = 0x04
    await counter.lock()
    assert counter.locked
    module.pulse()
    await counter.reset()
    assert module.control == LOCK | 0x04
    await counter.unlock()
    assert not counter.locked
    module.pulse()
    assert module.reading == 1


async def test_missing_confirmation(counter: Counter, module: CounterModule) -> None:
    """Without confirmation the command fails, but the counter is not left halted."""
    module.confirm = False
    with pytest.raises(TimeoutError, match="did not confirm"):
        await counter.write(5)
    assert module.controls[-2:] == [SET, 0]
    module.confirm = True
    await counter.write(6)
    assert counter.value == 6


async def test_cancelled_write(counter: Counter, module: CounterModule) -> None:
    """A cancelled command does not leave the counter halted."""
    module.confirm = False
    task = asyncio.create_task(counter.write(5))
    await wait_for(lambda: module.control == SET)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert module.control == 0


async def test_connection_lost_while_setting(
    counter: Counter, module: CounterModule, plc: WagoSimulator, hub: Hub
) -> None:
    """The counter is started again as soon as the controller is back."""
    module.confirm = False
    task = asyncio.create_task(counter.write(5))
    await wait_for(lambda: module.control == SET)
    await plc.stop()
    with pytest.raises((ModbusConnectionError, TimeoutError)):
        await task
    assert module.control == SET
    await plc.start()
    await wait_for(lambda: module.control == 0)


async def test_stop_completes_command(
    hub: Hub, counter: Counter, module: CounterModule, plc: WagoSimulator
) -> None:
    """Stopping the hub waits for a running command."""
    halted = asyncio.Event()

    def react() -> None:
        module.react()
        if module.control & SET:
            halted.set()

    plc.on_write = react
    task = asyncio.create_task(counter.write(5))
    await halted.wait()
    await hub.stop()
    await task
    assert module.control == 0
    assert module.reading == 5


async def test_stop_without_connection(
    hub: Hub,
    counter: Counter,
    module: CounterModule,
    plc: WagoSimulator,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Stopping does not wait forever, but reports a counter that remains halted."""
    monkeypatch.setattr("wg750xxx.core.hub.STOP_TIMEOUT", 0.2)
    module.confirm = False
    task = asyncio.create_task(counter.write(5))
    await wait_for(lambda: module.control == SET)
    await plc.stop()
    with pytest.raises((ModbusConnectionError, TimeoutError)):
        await task
    async with asyncio.timeout(1):
        await hub.stop()
    assert "may be halted" in caplog.text


async def test_halted_at_start(
    plc: WagoSimulator, module: CounterModule, caplog: pytest.LogCaptureFixture
) -> None:
    """A counter halted by another program is reported, but not changed."""
    plc.holding[3] = SET
    async with Hub(HubConfig(host="127.0.0.1", port=plc.port)):
        assert "is halted" in caplog.text
    assert module.control == SET


async def test_invalid_values(counter: Counter, module: CounterModule) -> None:
    """Values that do not fit are not written."""
    for value in (-1, 1 << 32):
        with pytest.raises(ValueError):
            await counter.write(value)
    with pytest.raises(TypeError):
        await counter.write(1.5)  # type: ignore[arg-type]
    assert module.controls == []


async def test_signed(plc: WagoSimulator, module: CounterModule) -> None:
    """Counting backwards from 0 gives negative values, if configured."""
    module.reading = 1
    signed = ChannelConfig(type="Counter 32Bit", signed=True, update_interval=0)
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="404", type="404"),
        ModuleConfig(name="404", type="404", channels=[signed]),
    ]
    settings = HubConfig(
        host="127.0.0.1", port=plc.port, update_interval=10, modules=modules
    )
    async with Hub(settings) as hub:
        unsigned_counter, counter = hub.channels
        changes = record(hub)
        for reading, value in ((0, 0), (0xFFFFFFFF, -1), (0xFFFFD81C, -10212)):
            module.reading = reading
            await wait_for(lambda value=value: counter.value == value)
        assert [(new, old) for _, new, old in changes] == [
            (0, 1),
            (-1, 0),
            (-10212, -1),
        ]
        assert isinstance(counter, Counter)
        await counter.write(-5)
        assert counter.value == -5
        assert module.reading == 0xFFFFFFFB
        with pytest.raises(ValueError):
            await counter.write(1 << 31)
        plc.inputs[1:3] = [0xFFFF, 0xFFFF]
        await wait_for(lambda: unsigned_counter.value == 0xFFFFFFFF)


async def test_signed_needs_counter() -> None:
    """The setting is rejected where it would have no effect."""
    analog = ChannelConfig(type="Int16 In", signed=True)
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="451", type="451", channels=[analog]),
    ]
    async with WagoSimulator.with_modules(451) as plc:
        hub = Hub(HubConfig(host="127.0.0.1", port=plc.port, modules=modules))
        with pytest.raises(ValueError, match="only available for counters"):
            await hub.start()


async def test_configured_variant(plc: WagoSimulator) -> None:
    """The names of the variants used so far are accepted."""
    modules = [
        ModuleConfig(name=name, type=name) for name in ("352", "404_001", "404_004")
    ]
    settings = HubConfig(host="127.0.0.1", port=plc.port, modules=modules)
    async with Hub(settings) as hub:
        assert [m.name for m in hub.modules] == ["352", "404_001", "404_004"]
        assert all(isinstance(c, Counter) for c in hub.channels)
