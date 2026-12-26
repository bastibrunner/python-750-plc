"""Test the detection of button gestures."""

import asyncio
from collections.abc import AsyncGenerator

import pytest

from wg750xxx.core import Area, ButtonEvent, ButtonInput, ProcessImage, Slot
from wg750xxx.modules.ChannelConfig import ChannelConfig

P, D = ButtonEvent.PRESSED, ButtonEvent.DOUBLE_TAP
L, S, E = ButtonEvent.LONG_PRESS, ButtonEvent.HOLD_START, ButtonEvent.HOLD_END


class FastButton(ButtonInput):
    """Button with all times divided by five."""

    DEBOUNCE = 0.01
    SHORT_PRESS = 0.1
    HOLD = 0.16
    DOUBLE_TAP = 0.1


class Rig:
    """Button with a simulated input."""

    def __init__(self, pressed: bool = False, **options: bool) -> None:
        """Create the button."""
        self.image = ProcessImage({Area.DISCRETE: 1})
        self.image.update(Area.DISCRETE, 0, [pressed])
        config = ChannelConfig(
            type="Digital In", index=0, update_interval=1000, **options
        )
        slot = Slot(Area.DISCRETE, 0)
        self.button = FastButton(self.image, slot, config, None)  # type: ignore[arg-type]
        self.events: list[ButtonEvent] = []
        self.button.subscribe(lambda _channel, event, _old: self.events.append(event))

    def set(self, pressed: bool) -> None:
        """Change the input."""
        if self.image.update(Area.DISCRETE, 0, [pressed]):
            self.button.refresh()

    async def play(self, *seconds: float) -> list[ButtonEvent]:
        """Press and release alternately, wait each time, and return the events."""
        self.events.clear()
        for index, duration in enumerate(seconds):
            self.set(index % 2 == 0)
            await asyncio.sleep(duration)
        return self.events


@pytest.fixture
async def rig() -> AsyncGenerator[Rig]:
    """Create a released button."""
    rig = Rig()
    yield rig
    rig.button.close()


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        ((0.03, 0.03), []),
        ((0.03, 0.14), [P]),
        ((0.03, 0.03, 0.03, 0.14), [D]),
        ((0.03, 0.14, 0.03, 0.14), [P, P]),
        ((0.03, 0.03, 0.03, 0.03, 0.03, 0.14), [D, P]),
        ((0.13, 0.14), [L]),
        ((0.2,), [S]),
        ((0.2, 0.14), [S, E, L]),
    ],
)
async def test_gestures(
    rig: Rig, seconds: tuple[float, ...], expected: list[ButtonEvent]
) -> None:
    """Every gesture is reported exactly once."""
    assert await rig.play(*seconds) == expected
    assert rig.button.value == (expected[-1] if expected else None)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        ((0.03, 0.02), [P]),
        ((0.03, 0.03, 0.03, 0.03), [P, P]),
        ((0.13, 0.03), [L]),
        ((0.2, 0.03), [S, E, L]),
    ],
)
async def test_without_double_tap(
    seconds: tuple[float, ...], expected: list[ButtonEvent]
) -> None:
    """A short press is reported with the release."""
    rig = Rig(double_tap=False)
    assert await rig.play(*seconds) == expected
    rig.button.close()


async def test_inverted() -> None:
    """A contact that opens when pressed; not pressed at the start."""
    rig = Rig(pressed=True, inverted=True)
    assert not rig.button.pressed
    rig.set(False)
    await asyncio.sleep(0.2)
    rig.set(True)
    await asyncio.sleep(0.03)
    assert rig.events == [S, E, L]
    rig.button.close()


async def test_press_after_hold(rig: Rig) -> None:
    """A hold does not influence the next press."""
    await rig.play(0.2, 0.14)
    assert await rig.play(0.03, 0.14) == [P]


async def test_bouncing(rig: Rig) -> None:
    """Bouncing contacts cause one press and the final state is not lost."""
    for state in (True, False, True, False, True):
        rig.set(state)
        await asyncio.sleep(0.001)
    await asyncio.sleep(0.03)
    for state in (False, True, False):
        rig.set(state)
        await asyncio.sleep(0.001)
    await asyncio.sleep(0.14)
    assert rig.events == [P]


async def test_release_within_debounce_time(rig: Rig) -> None:
    """A release that is ignored at first does not leave the button pressed."""
    assert await rig.play(0.002, 0.3) == [P]


async def test_pressed_at_start() -> None:
    """The release of a button pressed before the start is no gesture."""
    rig = Rig(pressed=True)
    rig.set(False)
    await asyncio.sleep(0.14)
    assert rig.events == []
    assert await rig.play(0.03, 0.14) == [P]


async def test_interrupted_hold(rig: Rig) -> None:
    """If the connection is lost while holding, the hold ends."""
    await rig.play(0.2)
    rig.button.interrupt()
    assert rig.events == [S, E]
    rig.set(False)
    await asyncio.sleep(0.14)
    assert rig.events == [S, E]


async def test_interrupted_press(rig: Rig) -> None:
    """A press is not reported as held if the connection is lost."""
    await rig.play(0.03)
    rig.button.interrupt()
    await asyncio.sleep(0.2)
    rig.set(False)
    await asyncio.sleep(0.14)
    assert rig.events == []
