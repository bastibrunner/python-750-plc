"""Test DALI timeouts, scene and group commands, and broadcast addressing."""

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest

from wg750xxx.modules.dali import DaliCommunicationRegister as register_module
from wg750xxx.modules.dali.DaliChannelCommands import DaliChannelCommands
from wg750xxx.modules.dali.DaliChannelSetup import DaliChannelSetup
from wg750xxx.modules.dali.DaliCommunicationRegister import DaliCommunicationRegister
from wg750xxx.modules.dali.Wg750DaliMaster import Wg750DaliMaster
from wg750xxx.PLCHub import PLCHub


class FakeClock:
    """Clock that advances 10 ms each time it is read."""

    def __init__(self) -> None:
        """Start at zero."""
        self.now = 0.0

    def time(self) -> float:
        """Return the current time and advance."""
        self.now += 0.01
        return self.now


@pytest.fixture
def slow_register(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[float], DaliCommunicationRegister]:
    """Create a register whose status byte acknowledges after a given delay."""
    clock = FakeClock()
    monkeypatch.setattr(register_module, "time", clock)
    monkeypatch.setattr(register_module, "DEBUG_TIMEOUT_FACTOR", 1, raising=False)

    def create(delay: float) -> DaliCommunicationRegister:
        connection = MagicMock()
        connection.read_holding_register.return_value = 0
        # Bit 0 is transmit accept, bit 1 is receive request
        connection.read_input_register.side_effect = lambda *_: (
            0b11 if clock.now >= delay else 0
        )
        return DaliCommunicationRegister(connection, {"input": 0, "holding": 0})

    return create


def test_transmit_accept_waits_for_slow_master(slow_register) -> None:
    """An answer within the timeout must not raise."""
    register = slow_register(0.1)
    register.control_byte.transmit_request = True
    register.wait_for_transmit_accept(timeout=0.2)
    assert register.status_byte.transmit_accept


def test_receive_request_waits_for_slow_master(slow_register) -> None:
    """An answer within the timeout must not raise."""
    register = slow_register(0.1)
    register.wait_for_receive_request(timeout=0.2)
    assert register.status_byte.receive_request


def test_wait_times_out(slow_register) -> None:
    """No answer within the timeout raises."""
    register = slow_register(10)
    register.control_byte.transmit_request = True
    with pytest.raises(TimeoutError):
        register.wait_for_transmit_accept(timeout=0.2)
    with pytest.raises(TimeoutError):
        register.wait_for_receive_request(timeout=0.2)


@pytest.mark.parametrize(
    ("cls", "method", "first_code"),
    [
        (DaliChannelCommands, "go_to_scene", 16),
        (DaliChannelSetup, "save_dtr_to_scene", 64),
        (DaliChannelSetup, "remove_from_scene", 80),
        (DaliChannelSetup, "add_to_group", 96),
        (DaliChannelSetup, "remove_from_group", 112),
    ],
)
def test_scene_and_group_commands_stay_in_range(cls, method, first_code) -> None:
    """Numbers 0-15 map to the 16 codes of a command; 16 would hit the next command."""
    register = MagicMock()
    send = getattr(cls(5, register), method)
    for number in range(16):
        send(number)
        assert register.write.call_args.args[0].d0 == first_code + number
    register.reset_mock()
    for number in (-1, 16):
        with pytest.raises(ValueError):
            send(number)
    register.write.assert_not_called()


def test_all_uses_broadcast_address(
    dali_hub: PLCHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The channel for all lights sends DALI broadcast frames."""
    module = dali_hub.modules["641"]
    assert isinstance(module, Wg750DaliMaster)
    write = MagicMock()
    monkeypatch.setattr(module.dali_communication_register, "write", write)
    module.all.commands.set_brightness(100)
    assert write.call_args.args[0].d1 == 0xFE
    module.all.commands.go_to_scene(0)
    assert write.call_args.args[0].d1 == 0xFF


@pytest.mark.parametrize(
    ("method", "responses", "expected"),
    [
        ("get_groups", {192: 0b10000001, 193: 0b10000001}, [0, 7, 8, 15]),
        ("get_direct_address", {194: 0x12, 195: 0x34, 196: 0x56}, 0x123456),
    ],
)
def test_multi_byte_queries(
    method: str, responses: dict[int, int], expected: object
) -> None:
    """Answers spread over several commands are combined in the right order."""
    register = MagicMock()
    register.write.side_effect = lambda message, **_: MagicMock(
        dali_response=responses[message.d0]
    )
    assert getattr(DaliChannelSetup(5, register), method)() == expected
