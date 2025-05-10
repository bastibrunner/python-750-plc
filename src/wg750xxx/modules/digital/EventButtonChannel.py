"""Implementation of EventButtonChannel."""

import asyncio
from collections.abc import Callable
import time
from typing import Any

from .DigitalEventChannel import DigitalEventChannel
from .DigitalInChannel import DigitalInChannel


class EventButtonChannel(DigitalInChannel):
    """Event Button Channel for Wago 750 modules.

    This channel detects button press patterns (short press, long press, double tap, etc.) and exposes them as events instead of raw binary state.
    All buttons are monitored by a single shared async task for efficiency.
    """

    platform: str = 'binary_sensor'
    device_class: str = 'event_button'
    unit_of_measurement: str = ''
    icon: str = 'mdi:gesture-tap-button'
    value_template: str = '{{ value }}'
    DEBOUNCE_TIMEOUT = 0.05
    SHORT_PRESS_TIMEOUT = 0.5
    HOLD_DURATION = 0.8
    DOUBLE_TAP_TIMEOUT = 0.5

    def __init__(self, *args: Any, from_channel: DigitalInChannel | None=None, **kwargs: Any) -> None:
        """Initialize the event button channel.

        Args:
            *args: Arguments to pass to the superclass.
            from_channel (DigitalIn | None): Optionally create from an existing DigitalIn channel.
            **kwargs: Keyword arguments to pass to the superclass.

        """
        if from_channel is None:
            super().__init__(*args, **kwargs)
        else:
            super().__init__(from_channel.modbus_channel, from_channel.config, from_channel.channel_index, from_channel.on_change_callback)
        self._last_state: bool = False
        self._last_press_time: float | None = None
        self._last_release_time: float | None = None
        self._press_start_time: float | None = None
        self._current_press_duration: float = 0
        self._last_event: DigitalEventChannel | None = None
        self._raw_callback: Callable[[Any, Any | None], None] | None = None
        self._last_state_change_time: float = 0
        self._pending_tasks: set[asyncio.Task] = set()
        self._current_event: DigitalEventChannel | None = None
        self._pending_event: DigitalEventChannel | None = None
        if self.modbus_channel is not None:
            self.modbus_channel.modbus_connection.register_channel_callback(self.modbus_channel, self._handle_raw_state_change)

    def _handle_raw_state_change(self, value: bool) -> None:
        """Handle raw state changes from the modbus channel, including debounce logic and event detection.

        Args:
            value (bool): The new binary state value.

        """
        current_time = time.time()
        if current_time - self._last_state_change_time < self.DEBOUNCE_TIMEOUT:
            return
        self._cancel_all_pending_tasks()
        if value and (not self._last_state):
            self._press_start_time = current_time
            self._current_press_duration = 0
            self._handle_press_start_event()
        elif not value and self._last_state:
            self._last_release_time = current_time
            if self._press_start_time is not None:
                self._current_press_duration = current_time - self._press_start_time
                self._handle_press_end_event()
        self._last_state_change_time = current_time
        self._last_state = value

    def _handle_press_start_event(self) -> None:
        """Handle the press start event."""
        task = asyncio.create_task(self._check_for_hold())
        self._pending_tasks.add(task)

    def _handle_press_end_event(self) -> None:
        """Handle the press end event."""
        press_time = 0.0
        if self._press_start_time is not None:
            press_time = self._current_press_duration
        if press_time <= self.SHORT_PRESS_TIMEOUT:
            if self._pending_event is None:
                self._pending_event = DigitalEventChannel.DOUBLE_TAP
                task = asyncio.create_task(self._check_for_short_press())
                self._pending_tasks.add(task)
            elif self._pending_event == DigitalEventChannel.DOUBLE_TAP:
                self._pending_event = None
                self._trigger_event(DigitalEventChannel.DOUBLE_TAP)
            elif self._pending_event == DigitalEventChannel.HOLD_END:
                self._pending_event = None
                self._trigger_event(DigitalEventChannel.HOLD_END)
        else:
            self._trigger_event(DigitalEventChannel.LONG_PRESS)

    def _cancel_all_pending_tasks(self) -> None:
        """Cancel all pending tasks."""
        for task in self._pending_tasks:
            if not task.done():
                task.cancel()
        self._pending_tasks.clear()

    async def _check_for_short_press(self) -> None:
        """Check if button is held for long press duration."""
        try:
            await asyncio.sleep(self.DOUBLE_TAP_TIMEOUT)
            self._trigger_event(DigitalEventChannel.PRESSED)
            self._pending_event = None
        except asyncio.CancelledError:
            pass

    async def _check_for_hold(self) -> None:
        """Check if button is held for hold duration."""
        try:
            await asyncio.sleep(self.HOLD_DURATION)
            self._trigger_event(DigitalEventChannel.HOLD_START)
            self._pending_event = DigitalEventChannel.HOLD_END
        except asyncio.CancelledError:
            pass

    async def _wait_for_hold_end(self) -> None:
        """Wait for hold to end."""
        while self._last_state:
            await asyncio.sleep(0.1)
        self._trigger_event(DigitalEventChannel.HOLD_END)

    def _trigger_event(self, event: DigitalEventChannel) -> None:
        """Trigger an event and call the callback.

        Args:
            event: The event to trigger

        """
        self._last_event = event
        if event in (DigitalEventChannel.PRESSED, DigitalEventChannel.DOUBLE_TAP):
            self._last_press_time = time.time()
        self.notify_value_change(event.value)

    @property
    def on_change_callback(self) -> Callable[[Any], None] | Callable[[Any, Any | None], None] | None:
        """Get the callback function.

        Returns:
            The callback function or None if not set

        """
        return self._raw_callback

    @on_change_callback.setter
    def on_change_callback(self, callback: Callable[[Any, Any | None], None] | None) -> None:
        """Set the callback function that gets called when an event is detected.

        Args:
            callback: The callback function to set

        """
        self._raw_callback = callback

    def read(self) -> str | None:
        """Read the current event state.

        Returns:
            The current event state as string or empty string if no event

        """
        return self._last_event.value if self._last_event else None

    def notify_value_change(self, new_value: Any) -> None:
        """Notify the channel that its value has changed."""
        if self.on_change_callback is None:
            return
        callback = self.on_change_callback
        if hasattr(callback, '__code__'):
            argcount = callback.__code__.co_argcount
            if argcount == 1:
                callback(new_value)  # type: ignore[call-arg]
            elif argcount == 2:
                callback(new_value, self)  # type: ignore[call-arg]
            else:
                raise ValueError(f'Callback function {callback.__name__} has {argcount} arguments, expected 1 or 2')
