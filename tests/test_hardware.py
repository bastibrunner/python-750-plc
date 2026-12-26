"""Test with a real coupler. Only reads; run it with WAGO750_HOST=... pytest -m hardware."""

import asyncio
import os

import pytest

from wg750xxx import Hub, HubConfig

pytestmark = pytest.mark.hardware


async def test_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """The modules are found and polling works; nothing can be written."""
    host = os.environ.get("WAGO750_HOST")
    if not host:
        pytest.skip("WAGO750_HOST is not set")

    async def refuse(*_: object) -> None:
        pytest.fail("This test must not write")

    monkeypatch.setattr("wg750xxx.core.client.ModbusClient.write", refuse)
    async with Hub(HubConfig(host=host, update_interval=100)) as hub:
        await asyncio.sleep(1)
        assert hub.available
        assert hub.info.item == int(hub.modules[0].type.name)
        assert len(hub.modules) > 1
        for channel in hub.channels:
            assert channel.value is not None, channel
