"""Test the counter registers against a simulated 750-404."""

from unittest.mock import MagicMock

import pytest

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modules.counter import CounterCommunicationRegister as register_module
from wg750xxx.modules.counter.CounterCommunicationRegister import (
    CounterCommunicationRegister,
)

OFFSET = 1  # words of another module in front of the counter
SET, LOCK = 1 << 5, 1 << 4


class CounterSimulation:
    """Modbus client behaving like a 750-404 as described in its manual."""

    def __init__(self) -> None:
        """Start with a counter reading of 0x00020003."""
        self.inputs = [0xAAAA, 0, 3, 2]
        self.outputs = [0xBBBB, 0, 0, 0]
        self.confirms = True
        self.log: list[tuple[int, list[int]]] = []

    def read_input_registers(self, address: int, count: int) -> MagicMock:
        """Read the input process image."""
        return MagicMock(registers=self.inputs[address : address + count])

    def read_holding_registers(self, address: int, count: int) -> MagicMock:
        """Read back the output process image."""
        address -= 512
        return MagicMock(registers=self.outputs[address : address + count])

    def write_registers(self, address: int, values: list[int]) -> None:
        """Write the output process image and let the module react."""
        self.log.append((address, list(values)))
        self.outputs[address : address + len(values)] = values
        control = self.outputs[OFFSET]
        if control & SET and self.confirms:
            self.inputs[OFFSET + 1 :] = self.outputs[OFFSET + 1 :]
        self.inputs[OFFSET] = control if self.confirms else control & ~SET


@pytest.fixture
def module() -> CounterSimulation:
    """Create the simulated module."""
    return CounterSimulation()


@pytest.fixture
def counter(module: CounterSimulation) -> CounterCommunicationRegister:
    """Create the counter registers connected to the simulated module."""
    connection = ModbusConnection(module, ModbusChannelSpec(input=64, holding=64))
    connection.update_state(["input", "holding"])
    return CounterCommunicationRegister(connection, {"input": 1, "holding": 1})


def test_read_has_low_word_first(counter, module) -> None:
    """D0/D1 are the low word; polling updates the reading."""
    assert counter.value == 0x00020003
    module.inputs[OFFSET + 1 :] = [0x5678, 0x1234]
    counter.modbus_connection.update_state("input")
    assert counter.value == 0x12345678


@pytest.mark.parametrize("value", [5, 0x12345678, 0xFFFFFFFF, 0])
def test_set_value(counter, module, value) -> None:
    """The value is written before the set bit, which is cleared afterwards."""
    counter.value = value
    assert counter.value == value
    assert module.log == [
        (OFFSET + 1, [value & 0xFFFF, value >> 16]),
        (OFFSET, [SET]),
        (OFFSET, [0]),
    ]
    assert module.outputs[0] == 0xBBBB


def test_reset_twice(counter) -> None:
    """Setting works repeatedly."""
    counter.value = 7
    counter.reset()
    assert counter.value == 0
    counter.reset()
    assert counter.value == 0


def test_lock_is_kept_when_setting(counter, module) -> None:
    """Lock and unlock change only their bit."""
    counter.lock()
    assert counter.status_byte.locked
    counter.value = 1
    assert module.outputs[OFFSET] == LOCK
    counter.unlock()
    assert not counter.status_byte.locked


def test_missing_confirmation(counter, module, monkeypatch) -> None:
    """Without confirmation the set bit is withdrawn and an error raised."""
    monkeypatch.setattr(register_module, "SET_COUNTER_TIMEOUT", 0.02)
    module.confirms = False
    with pytest.raises(TimeoutError):
        counter.value = 5
    assert module.outputs[OFFSET] == 0


@pytest.mark.parametrize("value", [-1, 1 << 32])
def test_value_out_of_range(counter, module, value) -> None:
    """Values that do not fit are rejected without writing."""
    with pytest.raises(ValueError):
        counter.value = value
    assert module.log == []
