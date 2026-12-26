"""Detection of button gestures on a digital input."""

import asyncio
from enum import StrEnum
from typing import Any, ClassVar

from .channel import DigitalInput


class ButtonEvent(StrEnum):
    """Gestures of a button.

    A short press is reported once it can no longer become a double tap, or at once if
    `double_tap` is switched off in the configuration. Releasing a button after
    HOLD_START reports HOLD_END followed by LONG_PRESS.
    """

    PRESSED = 'pressed'
    DOUBLE_TAP = 'double_tap'
    LONG_PRESS = 'long_press'
    HOLD_START = 'hold_start'
    HOLD_END = 'hold_end'


class ButtonInput(DigitalInput):
    """Digital input that reports gestures instead of its state.

    Subscribers get every gesture, also when it is the same as before. The input has to be
    polled considerably faster than the times below. The update interval is not used.
    """

    defaults: ClassVar[dict[str, str]] = {'platform': 'binary_sensor', 'device_class': 'event_button', 'icon': 'mdi:gesture-tap-button', 'value_template': '{{ value }}'}

    # Seconds
    DEBOUNCE = 0.05
    SHORT_PRESS = 0.5
    HOLD = 0.8
    DOUBLE_TAP = 0.5

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Create the channel; a button that is already pressed causes no event."""
        self._event: ButtonEvent | None = None
        super().__init__(*args, **kwargs)
        self._state = self.pressed
        self._pressed_at = 0.0
        self._second_tap = False
        self._holding = False
        self._debounce_timer: asyncio.TimerHandle | None = None
        self._hold_timer: asyncio.TimerHandle | None = None
        self._tap_timer: asyncio.TimerHandle | None = None

    @property
    def pressed(self) -> bool:
        """Whether the button was pressed at the last poll."""
        return self.state

    @property
    def value(self) -> ButtonEvent | None:  # type: ignore[override]
        """Last gesture."""
        return self._event

    def refresh(self) -> None:
        """Evaluate a change of the input, unless it is bouncing."""
        if self._debounce_timer is None:
            self._evaluate()

    def interrupt(self) -> None:
        """End a running press: its duration is unknown without a connection."""
        if self._hold_timer is not None:
            self._hold_timer.cancel()
            self._hold_timer = None
        if self._holding:
            # Otherwise a dimmer started with HOLD_START would never stop
            self._holding = False
            self._emit(ButtonEvent.HOLD_END)

    def close(self) -> None:
        """Stop all timers."""
        for timer in (self._debounce_timer, self._hold_timer, self._tap_timer):
            if timer is not None:
                timer.cancel()
        self._debounce_timer = self._hold_timer = self._tap_timer = None

    def _evaluate(self) -> None:
        """Compare the input with the last accepted state; also runs after debouncing."""
        self._debounce_timer = None
        if self.pressed == self._state:
            return
        self._state = self.pressed
        self._debounce_timer = asyncio.get_running_loop().call_later(self.DEBOUNCE, self._evaluate)
        if self._state:
            self._on_press()
        else:
            self._on_release()

    def _on_press(self) -> None:
        """Start measuring the press."""
        loop = asyncio.get_running_loop()
        self._second_tap = self._tap_timer is not None
        if self._tap_timer is not None:
            self._tap_timer.cancel()
            self._tap_timer = None
        self._pressed_at = loop.time()
        self._hold_timer = loop.call_later(self.HOLD, self._on_hold)

    def _on_hold(self) -> None:
        """Report that the button is held."""
        self._hold_timer = None
        self._holding = True
        self._emit(ButtonEvent.HOLD_START)

    def _on_release(self) -> None:
        """Report the gesture that ends with the release."""
        loop = asyncio.get_running_loop()
        if self._holding:
            self._holding = False
            self._emit(ButtonEvent.HOLD_END)
            self._emit(ButtonEvent.LONG_PRESS)
            return
        if self._hold_timer is None:
            return  # interrupted or pressed since before the start
        self._hold_timer.cancel()
        self._hold_timer = None
        if loop.time() - self._pressed_at > self.SHORT_PRESS:
            self._emit(ButtonEvent.LONG_PRESS)
        elif self._second_tap:
            self._emit(ButtonEvent.DOUBLE_TAP)
        elif not self.config.double_tap:
            self._emit(ButtonEvent.PRESSED)
        else:
            self._tap_timer = loop.call_later(self.DOUBLE_TAP, self._on_single_tap)

    def _on_single_tap(self) -> None:
        """Report a short press that was not followed by a second one."""
        self._tap_timer = None
        self._emit(ButtonEvent.PRESSED)

    def _emit(self, event: ButtonEvent) -> None:
        """Report a gesture."""
        old, self._event = self._event, event
        self._notify(event, old)
