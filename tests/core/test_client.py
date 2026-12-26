"""Test the Modbus client against a simulated coupler."""

import asyncio
from collections.abc import AsyncGenerator
from random import Random

import pytest

from wg750xxx.core import Area, ModbusClient, ModbusConnectionError, ModbusResponseError

from .simulator import WagoSimulator

TIMEOUT = 0.2


@pytest.fixture
async def plc() -> AsyncGenerator[WagoSimulator]:
    """Start a coupler of the maximum size, filled with random data."""
    random = Random(750)
    async with WagoSimulator(
        coils=512, discrete=512, inputs=256, holding=256
    ) as simulator:
        simulator.coils = [random.random() < 0.5 for _ in range(512)]
        simulator.discrete = [random.random() < 0.5 for _ in range(512)]
        simulator.inputs = random.choices(range(65536), k=256)
        simulator.holding = random.choices(range(65536), k=256)
        yield simulator


@pytest.fixture
async def client(plc: WagoSimulator) -> AsyncGenerator[ModbusClient]:
    """Create a client for the simulated coupler."""
    client = ModbusClient(
        "127.0.0.1", plc.port, timeout=TIMEOUT, min_retry_delay=0.1, max_retry_delay=0.2
    )
    yield client
    await client.close()


async def test_read_all_areas(client: ModbusClient, plc: WagoSimulator) -> None:
    """All areas are read completely, split into allowed requests."""
    assert await client.read(Area.COIL, 0, 512) == plc.coils
    assert await client.read(Area.DISCRETE, 0, 512) == plc.discrete
    assert await client.read(Area.INPUT, 0, 256) == plc.inputs
    assert await client.read(Area.HOLDING, 0, 256) == plc.holding
    assert plc.requests[-3:] == [(3, 512, 125), (3, 637, 125), (3, 762, 6)]


async def test_read_part(client: ModbusClient, plc: WagoSimulator) -> None:
    """Padding bits are cut off."""
    assert await client.read(Area.DISCRETE, 3, 3) == plc.discrete[3:6]
    assert await client.read(Area.HOLDING, 7, 2) == plc.holding[7:9]


async def test_read_special(client: ModbusClient, plc: WagoSimulator) -> None:
    """Special registers are not limited to the range of the process image."""
    plc.special = {8240: [641]}
    assert await client.read_special(8240, 2) == [641, 0]


async def test_write(client: ModbusClient, plc: WagoSimulator) -> None:
    """Outputs are written from address 0 on and can be read back."""
    plc.readback_delay = 0
    words = list(range(1000, 1200))
    before = plc.holding.copy()
    await client.write(Area.HOLDING, 10, words)
    assert plc.holding == before[:10] + words + before[210:]
    assert await client.read(Area.HOLDING, 10, 200) == words
    await client.write(Area.COIL, 2, [True, False, True])
    assert plc.coils[2:5] == [True, False, True]


async def test_invalid_ranges(client: ModbusClient, plc: WagoSimulator) -> None:
    """Ranges that would hit other data on the device are not sent."""
    for area, address, count in (
        (Area.INPUT, 256, 1),
        (Area.COIL, 510, 3),
        (Area.INPUT, -1, 1),
        (Area.INPUT, 0, 0),
    ):
        with pytest.raises(ValueError):
            await client.read(area, address, count)
    with pytest.raises(ValueError):
        await client.write(Area.HOLDING, 255, [1, 2])
    with pytest.raises(ValueError):
        await client.write(Area.INPUT, 0, [1])
    assert plc.requests == []


async def test_rejected_request(client: ModbusClient, plc: WagoSimulator) -> None:
    """A Modbus exception is raised and the connection stays usable."""
    plc.inputs = [1, 2]
    with pytest.raises(ModbusResponseError):
        await client.read(Area.INPUT, 0, 3)
    assert await client.read(Area.INPUT, 0, 2) == [1, 2]
    assert plc.connections == 1


async def test_late_answer_is_not_mixed_up(
    client: ModbusClient, plc: WagoSimulator
) -> None:
    """The late answer to a timed out request must not answer the next one."""
    plc.inputs[:2] = [111, 222]
    await client.connect()
    plc.delays = [TIMEOUT * 1.5]
    with pytest.raises(ModbusConnectionError):
        await client.read(Area.INPUT, 0, 1)
    assert not client.connected
    plc.delays = [TIMEOUT * 0.75]
    assert await client.read(Area.INPUT, 1, 1) == [222]


async def test_cancelled_request(client: ModbusClient, plc: WagoSimulator) -> None:
    """The answer to a cancelled request must not answer the next one."""
    plc.inputs[:2] = [111, 222]
    await client.connect()
    plc.delays = [TIMEOUT / 2]
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(client.read(Area.INPUT, 0, 1), TIMEOUT / 4)
    plc.delays = [TIMEOUT / 2]
    assert await client.read(Area.INPUT, 1, 1) == [222]


async def test_reconnect_after_disconnect(
    client: ModbusClient, plc: WagoSimulator
) -> None:
    """The next request opens a new connection."""
    # Only with an answer it is certain that the coupler has accepted the connection
    await client.read(Area.INPUT, 0, 1)
    plc.disconnect_all()
    await asyncio.sleep(0.05)
    assert not client.connected
    assert await client.read(Area.INPUT, 0, 1) == plc.inputs[:1]
    assert plc.connections == 2


async def test_failed_write_is_not_repeated(
    client: ModbusClient, plc: WagoSimulator
) -> None:
    """After an outage only new values are written."""
    before = plc.holding[0]
    await client.read(Area.INPUT, 0, 1)
    plc.requests.clear()
    await plc.stop()
    with pytest.raises(ModbusConnectionError):
        await client.write(Area.HOLDING, 0, [before ^ 1])
    await plc.start()
    await client.connect()
    await client.read(Area.HOLDING, 0, 1)
    assert plc.holding[0] == before
    assert [function for function, *_ in plc.requests] == [3]


async def test_retry_delay(client: ModbusClient, plc: WagoSimulator) -> None:
    """While the delay is running, requests fail without a connection attempt."""
    await plc.stop()
    with pytest.raises(ModbusConnectionError, match="Can not connect"):
        await client.read(Area.INPUT, 0, 1)
    await plc.start()
    with pytest.raises(ModbusConnectionError, match="not reachable"):
        await client.read(Area.INPUT, 0, 1)
    assert plc.connections == 0
    await asyncio.sleep(0.11)
    assert await client.read(Area.INPUT, 0, 1) == plc.inputs[:1]


async def test_parallel_requests(client: ModbusClient, plc: WagoSimulator) -> None:
    """Parallel calls share the connection and get their own answers."""
    results = await asyncio.gather(
        *(client.read(Area.INPUT, address, 1) for address in range(50))
    )
    assert [value for (value,) in results] == plc.inputs[:50]
    assert plc.connections == 1
    assert plc.max_parallel == 1
