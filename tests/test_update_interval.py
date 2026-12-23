"""Test that value changes within the update interval are delayed, not lost."""

import sys
from unittest.mock import MagicMock

import pytest

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modules.WagoChannel import WagoChannel


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replace the clock of the channel module."""
    fake = MagicMock()
    fake.time.return_value = 1000.0
    monkeypatch.setattr(sys.modules[WagoChannel.__module__], "time", fake)
    return fake


@pytest.fixture
def received() -> list[int]:
    """Collect the values passed to the callback."""
    return []


@pytest.fixture
def channel(clock: MagicMock, received: list[int]) -> WagoChannel:
    """Create a channel with an update interval of one second."""
    return WagoChannel(
        "Int16 In",
        update_interval=1000,
        on_change_callback=lambda value: received.append(value),
    )


def test_latest_change_is_delivered_after_interval(channel, clock, received) -> None:
    """Only the latest held back value is delivered, once."""
    for value in (1, 2, 3):
        channel.notify_value_change(value)
    channel.flush_pending_value_change()
    assert received == [1]
    clock.time.return_value += 1.0
    channel.flush_pending_value_change()
    channel.flush_pending_value_change()
    assert received == [1, 3]


def test_value_returning_to_known_state_is_not_repeated(
    channel, clock, received
) -> None:
    """A change that is undone within the interval needs no notification."""
    for value in (1, 2, 1):
        channel.notify_value_change(value)
    clock.time.return_value += 1.0
    channel.flush_pending_value_change()
    assert received == [1]


def test_new_callback_gets_no_old_change(channel, clock, received) -> None:
    """A held back change is dropped when the callback is replaced."""
    channel.notify_value_change(1)
    channel.notify_value_change(2)
    channel.on_change_callback = lambda value: received.append(-value)
    clock.time.return_value += 1.0
    channel.flush_pending_value_change()
    assert received == [1]


def test_polling_delivers_held_back_change(clock, received) -> None:
    """A poll without new changes delivers the final state."""
    client = MagicMock()
    connection = ModbusConnection(client, ModbusChannelSpec(input=16))
    modbus_channel = MagicMock(
        channel_type="input", address=0, modbus_connection=connection
    )
    channel = WagoChannel("Int16 In", modbus_channel, update_interval=1000)
    channel.on_change_callback = lambda value: received.append(value)

    for value in (5, 7):
        client.read_input_registers.return_value.registers = [value]
        connection.update_state("input")
    assert received == [5]
    clock.time.return_value += 1.0
    connection.update_state("input")
    assert received == [5, 7]
