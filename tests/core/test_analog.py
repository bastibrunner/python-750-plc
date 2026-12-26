"""Test analog channels with the values listed in the WAGO manuals."""

import asyncio
from collections.abc import AsyncGenerator

import pytest

from wg750xxx.core import AnalogInput, AnalogOutput, Hub
from wg750xxx.HubConfig import HubConfig
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.ModuleConfig import ModuleConfig

from .simulator import WagoSimulator
from .test_hub import record, wait_for


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler with analog modules around a DALI module."""
    async with WagoSimulator.with_modules(451, 559, 641, 459, 557) as simulator:
        yield simulator


@pytest.fixture
async def hub(plc: WagoSimulator) -> AsyncGenerator[Hub]:
    """Start a hub that reports every change."""
    settings = HubConfig(host="127.0.0.1", port=plc.port, update_interval=10)
    async with Hub(settings) as hub:
        for channel in hub.channels:
            channel.config.update_interval = 0
        yield hub


def output(hub: Hub, module: int, channel: int) -> AnalogOutput:
    """Return an analog output."""
    result = hub.modules[module].channels[channel]
    assert isinstance(result, AnalogOutput)
    return result


async def test_discovery(hub: Hub) -> None:
    """Channels follow each other; the words of the DALI module are left out."""
    assert [len(module.channels) for module in hub.modules] == [0, 8, 4, 0, 4, 4]
    last_input, last_output = hub.modules[4].channels[3], hub.modules[5].channels[3]
    assert isinstance(last_input, AnalogInput)
    assert last_input.slot.address == 8 + 3 + 3
    assert last_output.slot.address == 4 + 3 + 3
    assert last_input.id == "4_459_3_int16_in"
    assert last_output.id == "5_557_3_int16_out"


async def test_only_analog_inputs() -> None:
    """A coupler 750-362 with a single 750-471: the other areas are empty."""
    async with WagoSimulator.with_modules(471) as plc:
        plc.special[0x2030][0] = 362
        plc.inputs[:] = [0, 1, 0x7FFF, 0xFFFF]
        async with Hub(HubConfig(host="127.0.0.1", port=plc.port)) as hub:
            assert [module.type.name for module in hub.modules] == ["362", "471"]
            assert [channel.value for channel in hub.channels] == [0, 1, 32767, -1]


@pytest.mark.parametrize(
    ("word", "value"),
    [(0xF830, -2000), (0xFFFF, -1), (0, 0), (0x03E8, 1000), (0x2134, 8500)],
)
async def test_temperature(plc: WagoSimulator, word: int, value: int) -> None:
    """Temperatures of the 750-451 in 0.1 °C are signed."""
    plc.inputs[2] = word
    async with Hub(HubConfig(host="127.0.0.1", port=plc.port)) as hub:
        assert hub.modules[1].channels[2].value == value


async def test_change_through_zero(hub: Hub, plc: WagoSimulator) -> None:
    """Changes below zero are reported with the right sign."""
    changes = record(hub)
    channel = hub.modules[1].channels[0]
    for value in (5, -5):
        plc.inputs[0] = value & 0xFFFF
        await wait_for(lambda value=value: channel.value == value)
    assert changes == [("1_451_0_int16_in", 5, 0), ("1_451_0_int16_in", -5, 5)]


async def test_write(hub: Hub, plc: WagoSimulator) -> None:
    """Outputs reach the right address in the format of the module."""
    await output(hub, 2, 1).write(0x4000)
    await output(hub, 5, 0).write(-32767)
    assert plc.holding == [0, 0x4000, 0, 0] + [0] * 3 + [0x8001, 0, 0, 0]
    assert output(hub, 5, 0).value == -32767


async def test_invalid_values_are_not_written(hub: Hub, plc: WagoSimulator) -> None:
    """Negative values are only valid for bipolar modules."""
    unipolar, bipolar = output(hub, 2, 0), output(hub, 5, 0)
    for channel, value in ((unipolar, -1), (unipolar, 32768), (bipolar, -32769)):
        with pytest.raises(ValueError):
            await channel.write(value)
    for wrong in (1.5, True, "5"):
        with pytest.raises(TypeError):
            await unipolar.write(wrong)  # type: ignore[arg-type]
    assert not any(plc.holding)


async def test_default_update_interval(plc: WagoSimulator) -> None:
    """Noise is reported once per second unless configured otherwise."""
    analog = ModuleConfig(
        name="Temperatures",
        type="451",
        channels=[ChannelConfig(type="Int16 In", update_interval=0)],
    )
    modules = [ModuleConfig(name="352", type="352"), analog]
    settings = HubConfig(
        host="127.0.0.1", port=plc.port, update_interval=10, modules=modules
    )
    async with Hub(settings) as hub:
        assert [c.config.update_interval for c in hub.channels[:2]] == [0, 1000]
        changes = record(hub)
        fast, slow = hub.modules[1].channels[:2]
        for value in (1, 2, 3):
            plc.inputs[:2] = [value, value]
            await wait_for(lambda value=value: fast.value == slow.value == value)
            await asyncio.sleep(0.01)
        assert [new for name, new, _ in changes if name == fast.id] == [1, 2, 3]
        assert [new for name, new, _ in changes if name == slow.id] == [1]
