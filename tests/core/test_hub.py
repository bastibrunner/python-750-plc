"""Test discovery, polling, writing and recovery of the hub."""

import asyncio
from collections.abc import AsyncGenerator, Callable
from typing import Any

import pytest

from wg750xxx.core import (
    Area,
    ButtonInput,
    DigitalInput,
    DigitalOutput,
    DiscoveryError,
    Hub,
    ModbusConnectionError,
    Slot,
)
from wg750xxx.HubConfig import HubConfig
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.ModuleConfig import ModuleConfig

from .simulator import DI2, DI4, DI16, DO4, DO16, WagoSimulator

MODULES = (559, DO4, DI4, 459, 641, DO16, DI2)
WRITE_FUNCTIONS = (5, 6, 15, 16)


async def wait_for(condition: Callable[[], bool], timeout: float = 6) -> None:
    """Wait until the condition is true.

    A connection lost during a request is only noticed after the 3 seconds for the answer.
    """
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.005)


def config(plc: WagoSimulator, *modules: ModuleConfig) -> HubConfig:
    """Create a configuration with fast polling."""
    return HubConfig(
        host="127.0.0.1", port=plc.port, update_interval=10, modules=list(modules)
    )


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler with some modules."""
    async with WagoSimulator.with_modules(*MODULES) as simulator:
        yield simulator


@pytest.fixture
async def hub(plc: WagoSimulator) -> AsyncGenerator[Hub]:
    """Start a hub without module configuration."""
    async with Hub(config(plc)) as hub:
        yield hub


def record(hub: Hub) -> list[tuple[str, Any, Any]]:
    """Record the changes of all channels."""
    changes: list[tuple[str, Any, Any]] = []
    for channel in hub.channels:
        channel.subscribe(
            lambda channel, new, old: changes.append((channel.id, new, old))
        )
    return changes


async def test_discovery(hub: Hub) -> None:
    """Modules and channels get their type, position, name and address."""
    names = ["352", "559", "DO", "DI", "459", "641", "DO", "DI"]
    assert [module.name for module in hub.modules] == names
    assert [module.index for module in hub.modules] == list(range(8))
    assert [len(module.channels) for module in hub.modules] == [0, 4, 4, 4, 4, 0, 16, 2]
    output, button = hub.modules[6].channels[3], hub.modules[7].channels[1]
    assert isinstance(output, DigitalOutput)
    assert isinstance(button, DigitalInput)
    assert (output.slot.address, button.slot.address) == (4 + 3, 4 + 1)
    assert (output.name, output.id) == ("Digital Out 3", "6_do_3_digital_out")


async def test_many_modules() -> None:
    """All four blocks of identifiers are read completely."""
    async with (
        WagoSimulator.with_modules(*[DI2, DO4] * 100, *[DI2] * 55) as plc,
        Hub(config(plc)) as hub,
    ):
        assert len(hub.modules) == 256
        assert hub.modules[64].name == "DO"
        assert hub.modules[255].channels[1].slot.address == 2 * 155 - 1


async def test_initial_values_are_no_changes() -> None:
    """Values are available after the start and cause no callbacks."""
    async with WagoSimulator.with_modules(DI4, DO4) as plc:
        plc.discrete[1] = plc.coils[2] = True
        async with Hub(config(plc)) as hub:
            changes = record(hub)
            assert [c.value for c in hub.channels] == [0, 1, 0, 0, 0, 0, 1, 0]
            await asyncio.sleep(0.05)
        assert changes == []


async def test_hub_only_writes_on_request(hub: Hub, plc: WagoSimulator) -> None:
    """Discovery and polling do not write."""
    await asyncio.sleep(0.1)
    assert len(plc.requests) > 20
    assert not [r for r in plc.requests if r[0] in WRITE_FUNCTIONS]


async def test_change_is_reported(hub: Hub, plc: WagoSimulator) -> None:
    """Inputs and outputs switched by the controller are reported once."""
    changes = record(hub)
    plc.discrete[5] = True
    plc.coils[4] = True
    await wait_for(lambda: len(changes) == 2)
    await asyncio.sleep(0.05)
    assert sorted(changes) == [
        ("6_do_0_digital_out", True, False),
        ("7_di_1_digital_in", True, False),
    ]
    assert hub.modules[7].channels[1].value is True


async def test_write(hub: Hub, plc: WagoSimulator) -> None:
    """A write changes one output and is reported once, before write() returns."""
    changes = record(hub)
    output = hub.modules[6].channels[2]
    assert isinstance(output, DigitalOutput)
    await output.write(True)
    assert plc.coils == [index == 4 + 2 for index in range(20)]
    assert output.value is True
    assert changes == [("6_do_2_digital_out", True, False)]
    await asyncio.sleep(0.05)
    assert len(changes) == 1
    with pytest.raises(ValueError):
        await output.write("off")  # type: ignore[arg-type]


async def test_write_while_polling_is_not_undone() -> None:
    """The answers to an older poll, which needs several requests, do not undo a write."""
    async with WagoSimulator.with_modules(*[559] * 64) as plc, Hub(config(plc)) as hub:
        slot = Slot(Area.HOLDING, 0)
        for value in range(1, 31):
            await asyncio.sleep(0.001 * (value % 10))
            await hub._write(slot, [value])
            for _ in range(10):
                assert hub._image.get(slot) == [value]
                await asyncio.sleep(0.001)


async def test_callbacks(hub: Hub, plc: WagoSimulator) -> None:
    """A failing callback does no harm and a subscription can be ended."""
    first, second = [], []
    channel = hub.modules[3].channels[0]

    def fail(*_: Any) -> None:
        raise ValueError("Test")

    async def coroutine(*_: Any) -> None:
        pass

    channel.subscribe(fail)
    unsubscribe = channel.subscribe(lambda _channel, new, _old: first.append(new))
    channel.subscribe(lambda _channel, new, _old: second.append(new))
    with pytest.raises(TypeError):
        channel.subscribe(coroutine)  # type: ignore[arg-type]
    plc.discrete[0] = True
    await wait_for(lambda: second == [True])
    unsubscribe()
    unsubscribe()
    plc.discrete[0] = False
    await wait_for(lambda: second == [True, False])
    assert first == [True]


async def test_update_interval(plc: WagoSimulator) -> None:
    """Changes within the interval are held back; the latest value is not lost."""
    di = ModuleConfig(
        name="di",
        type="DI",
        channels=[ChannelConfig(type="Digital In", update_interval=200)],
    )
    others = [ModuleConfig(name=n, type=n) for n in ("352", "559", "DO")]
    async with Hub(config(plc, *others, di)) as hub:
        changes = record(hub)
        channel = hub.modules[3].channels[0]
        for state in (True, False, True, False):
            plc.discrete[0] = state
            await wait_for(lambda state=state: channel.value is state)
        assert [new for _, new, _ in changes] == [True]
        await wait_for(lambda: len(changes) == 2)
        assert changes[1][1:] == (False, True)


async def test_configuration(plc: WagoSimulator) -> None:
    """Configured names are used, missing ones are generated."""
    modules = [
        ModuleConfig(name="Coupler", type="352", index=0),
        ModuleConfig(name="Dimmer", type="559"),
        ModuleConfig(
            name="Relays",
            type="DO",
            channels=[ChannelConfig(type="Digital Out", name="Lamp", icon="mdi:lamp")],
        ),
        ModuleConfig(
            name="Buttons",
            type="427",
            channels=[ChannelConfig(type="Digital In", device_class="event_button")],
        ),
    ]
    async with Hub(config(plc, *modules)) as hub:
        names = ["Coupler", "Dimmer", "Relays", "Buttons", "459", "641", "DO", "DI"]
        assert [module.name for module in hub.modules] == names
        lamp, second = hub.modules[2].channels[:2]
        assert (lamp.name, second.name) == ("Lamp", "Digital Out 1")
        assert (lamp.config.icon, lamp.config.platform) == ("mdi:lamp", "switch")
        buttons = hub.modules[3].channels
        assert [isinstance(c, ButtonInput) for c in buttons] == [True] + [False] * 3
        exported = hub.config
        ids = [channel.id for channel in hub.channels]
    async with Hub(exported) as hub:
        assert hub.config == exported
        assert [channel.id for channel in hub.channels] == ids


@pytest.mark.parametrize(
    "module",
    [
        ModuleConfig(name="wrong type", type="DO"),
        ModuleConfig(name="wrong index", type="352", index=1),
    ],
)
async def test_wrong_configuration(plc: WagoSimulator, module: ModuleConfig) -> None:
    """A configuration for other modules is rejected and the connection closed."""
    hub = Hub(config(plc, module))
    with pytest.raises(ValueError):
        await hub.start()
    assert not hub._client.connected
    assert hub.modules == []


async def test_unknown_module(plc: WagoSimulator) -> None:
    """Modules of unknown size are only accepted if they use no addresses."""
    plc.special[0x2030].append(999)
    async with Hub(config(plc)) as hub:
        assert hub.modules[-1].name == "999"
    plc.special[0x1023] = [(4 + 3 + 2) * 16]
    with pytest.raises(DiscoveryError, match="999 at position 8"):
        await Hub(config(plc)).start()


async def test_reconnect(hub: Hub, plc: WagoSimulator) -> None:
    """After an outage values are updated, but nothing is written."""
    changes = record(hub)
    output = hub.modules[2].channels[0]
    assert isinstance(output, DigitalOutput)
    await output.write(True)
    changes.clear()
    await plc.stop()
    await wait_for(lambda: not hub.available)
    with pytest.raises(ModbusConnectionError):
        await output.write(False)
    assert output.value is True
    plc.coils = [False] * 20
    plc.discrete[0] = True
    plc.requests.clear()
    await plc.start()
    await wait_for(lambda: hub.available)
    assert sorted(changes) == [
        ("2_do_0_digital_out", False, True),
        ("3_di_0_digital_in", True, False),
    ]
    assert not [r for r in plc.requests if r[0] in WRITE_FUNCTIONS]


async def test_changed_modules_block_writes(hub: Hub, plc: WagoSimulator) -> None:
    """If modules were exchanged, a write could switch the wrong output."""
    output = hub.modules[6].channels[0]
    assert isinstance(output, DigitalOutput)
    original = plc.special[0x2030]
    plc.special[0x2030] = [352, 559, DO16, DI4, 459, 641, DO4, DI2]
    plc.disconnect_all()
    await asyncio.sleep(0.02)
    with pytest.raises(DiscoveryError):
        await output.write(True)
    assert not any(plc.coils)
    await wait_for(lambda: not hub.available)
    plc.special[0x2030] = original
    await wait_for(lambda: hub.available)
    await output.write(True)
    assert plc.coils[4]


async def test_start_and_stop(plc: WagoSimulator) -> None:
    """The hub can be restarted; without running it neither polls nor writes."""
    hub = Hub(config(plc))
    await hub.start()
    with pytest.raises(RuntimeError):
        await hub.start()
    output = hub.modules[2].channels[0]
    assert isinstance(output, DigitalOutput)
    await hub.stop()
    await hub.stop()
    count = len(plc.requests)
    with pytest.raises(RuntimeError):
        await output.write(True)
    await asyncio.sleep(0.05)
    assert len(plc.requests) == count
    assert not hub.available
    async with hub:
        assert hub.available


async def test_not_reachable(plc: WagoSimulator) -> None:
    """The start fails with a clear error."""
    await plc.stop()
    with pytest.raises(ModbusConnectionError):
        await Hub(config(plc)).start()


async def test_warning_for_slow_button_polling(
    plc: WagoSimulator, caplog: pytest.LogCaptureFixture
) -> None:
    """The default interval is too slow for buttons."""
    button = ChannelConfig(type="Digital In", device_class="event_button")
    modules = [ModuleConfig(name=n, type=n) for n in ("352", "559", "DO", "DI")]
    modules[3].channels = [button]
    settings = config(plc, *modules)
    async with Hub(settings):
        assert "short presses" not in caplog.text
    async with Hub(settings.model_copy(update={"update_interval": 1000})):
        assert "short presses" in caplog.text


async def test_module_types_cover_simulated_modules() -> None:
    """Each simulated module is found with the sizes the simulator reports."""
    for identifier in (DI2, DI4, DI16, DO4, DO16, 459, 559, 641):
        async with WagoSimulator.with_modules(identifier) as plc, Hub(config(plc)):
            pass


async def test_subscribe_available(plc: WagoSimulator, hub: Hub) -> None:
    """The loss and the return of the connection are reported once each."""
    reports: list[bool] = []

    def failing(available: bool) -> None:
        raise RuntimeError

    hub.subscribe_available(failing)
    unsubscribe = hub.subscribe_available(reports.append)
    await plc.stop()
    await wait_for(lambda: reports == [False])
    await plc.start()
    await wait_for(lambda: reports == [False, True])
    unsubscribe()
    await plc.stop()
    await wait_for(lambda: not hub.available)
    assert reports == [False, True]


async def test_inverted_input() -> None:
    """An inverted input reports the opposite of the signal."""
    config = ChannelConfig(type="Digital In", inverted=True)
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="DI", type="DI", channels=[config]),
    ]
    async with WagoSimulator.with_modules(DI4) as plc:
        hub_config = HubConfig(
            host="127.0.0.1", port=plc.port, modules=modules, update_interval=20
        )
        async with Hub(hub_config) as hub:
            inverted, normal = hub.modules[1].channels[:2]
            assert (inverted.value, normal.value) == (True, False)
            plc.discrete[:2] = [True, True]
            async with asyncio.timeout(2):
                while not normal.value:
                    await asyncio.sleep(0.01)
            assert inverted.value is False


@pytest.mark.parametrize("options", [{"inverted": True}, {"double_tap": False}])
async def test_options_of_inputs(options: dict[str, bool]) -> None:
    """The settings are rejected where they would have no effect."""
    analog = ChannelConfig(type="Int16 In", **options)
    modules = [
        ModuleConfig(name="352", type="352"),
        ModuleConfig(name="451", type="451", channels=[analog]),
    ]
    async with WagoSimulator.with_modules(451) as plc:
        hub = Hub(HubConfig(host="127.0.0.1", port=plc.port, modules=modules))
        with pytest.raises(ValueError, match="only available for"):
            await hub.start()


async def test_outdated_readback_is_ignored() -> None:
    """The coupler returns the old value of an output for some milliseconds after writing."""
    async with WagoSimulator.with_modules(559) as plc, Hub(config(plc)) as hub:
        slot = Slot(Area.HOLDING, 0)
        await hub._write(slot, [5])
        assert await hub._read(slot) == [5]
        # Changes by others are seen as soon as the own value has settled
        plc.holding[0] = 7
        await wait_for(lambda: hub._image.get(slot) == [7])
