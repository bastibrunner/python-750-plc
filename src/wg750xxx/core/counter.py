"""Counter module 750-404."""

import asyncio
from collections.abc import Awaitable, Callable
import logging
from typing import Any, ClassVar

from .channel import Channel
from .codec import INT32_LOW_FIRST, UINT32_LOW_FIRST, Codec
from .exceptions import ModbusError
from .image import Slot

log = logging.getLogger(__name__)

ReadFunction = Callable[[Slot], Awaitable[list[int]]]

# Bits with the same meaning in the control byte (request) and the status byte (confirmation)
_SET = 1 << 5
_LOCK = 1 << 4
# Bits 6 and 7 of the control byte must be 0
_CONTROL_MASK = 0x3F


class Counter(Channel):
    """Counter with 32 bits, for all variants except 750-404/000-003 and 750-404/000-005.

    Process image in both directions: status or control byte in the low byte of the first
    word, then the counter value in two words, the low word first.

    The module counts from 0 to 0xFFFFFFFF and has no sign. With `signed` in the configuration
    the upper half is shown as negative values, so that counting backwards from 0 gives -1.
    """

    channel_type = 'Counter 32Bit'
    default_update_interval = 1000
    defaults: ClassVar[dict[str, str]] = {'platform': 'number', 'device_class': 'counter', 'icon': 'mdi:counter', 'value_template': '{{ value | int }}'}

    # Seconds
    CONFIRMATION_TIMEOUT = 1.0
    CONFIRMATION_INTERVAL = 0.01
    RELEASE_INTERVAL = 1.0

    def __init__(self, *args: Any, output: Slot, read: ReadFunction, **kwargs: Any) -> None:
        """Create the channel; output is the slot of the control byte and the set value."""
        super().__init__(*args, **kwargs)
        self._control_slot = Slot(output.area, output.address)
        self._set_value_slot = Slot(output.area, output.address + 1, 2)
        self._read = read
        self._command_lock = asyncio.Lock()
        self._control_lock = asyncio.Lock()
        self._release_task: asyncio.Task[None] | None = None
        if self._image.get(self._control_slot)[0] & _SET:
            log.warning('Counter %s is halted by the set bit in its control byte; write a value or reset it to continue', self.name)

    @property
    def _codec(self) -> Codec:
        """Conversion of the counter reading."""
        return INT32_LOW_FIRST if self.config.signed else UINT32_LOW_FIRST

    @property
    def value(self) -> int:
        """Last known counter reading."""
        return self._codec.decode(self._image.get(self.slot)[1:3])

    @property
    def locked(self) -> bool:
        """Whether the module ignores pulses because of lock()."""
        return bool(self._image.get(self.slot)[0] & _LOCK)

    async def write(self, value: int) -> None:
        """Set the counter reading and wait until the module has confirmed it.

        Pulses are not counted for the short time this takes. If the module does not
        confirm the value, a TimeoutError is raised.
        """
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f'Value must be an integer, got {value!r}')
        words = self._codec.encode(value)
        async with self._command_lock:
            if self._release_task is not None:
                self._release_task.cancel()
                self._release_task = None
            # A confirmation left over from an earlier attempt must not be taken for the new one
            await self._change_control(clear=_SET)
            await self._wait_for_status(_SET, expected=False)
            await self._write(self._set_value_slot, words)
            try:
                await self._change_control(set_=_SET)
                await self._wait_for_status(_SET, expected=True)
            finally:
                # The counter stands still until the bit is cleared, so this goes on in the
                # background if it fails now or if the caller is cancelled
                self._release_task = asyncio.create_task(self._release(), name=f'release {self.name}')
                await asyncio.wait({self._release_task}, timeout=self.CONFIRMATION_TIMEOUT)
            await self._read(self.slot)

    async def reset(self) -> None:
        """Set the counter reading to 0."""
        await self.write(0)

    async def lock(self) -> None:
        """Ignore pulses until unlock() is called."""
        await self._set_lock(True)

    async def unlock(self) -> None:
        """Count pulses again."""
        await self._set_lock(False)

    async def finish(self) -> None:
        """Wait for a running command, so that the counter does not remain halted."""
        async with self._command_lock:
            if self._release_task is not None:
                await asyncio.wait({self._release_task})

    def close(self) -> None:
        """Stop all timers and tasks."""
        super().close()
        if self._release_task is not None and not self._release_task.done():
            log.error('Counter %s may be halted, because its set bit could not be cleared', self.name)
            self._release_task.cancel()

    async def _set_lock(self, locked: bool) -> None:
        """Lock or unlock the counter and wait for the confirmation."""
        async with self._command_lock:
            await self._change_control(set_=_LOCK if locked else 0, clear=_LOCK)
            await self._wait_for_status(_LOCK, expected=locked)

    async def _change_control(self, *, set_: int = 0, clear: int = 0) -> None:
        """Change some bits of the control byte and keep the others."""
        async with self._control_lock:
            current = (await self._read(self._control_slot))[0]
            new = (current & ~clear | set_) & _CONTROL_MASK
            if new != current:
                await self._write(self._control_slot, [new])

    async def _release(self) -> None:
        """Clear the set bit, as often as necessary."""
        while True:
            try:
                await self._change_control(clear=_SET)
            except ModbusError as e:  # noqa: PERF203
                log.warning('Set bit of counter %s not cleared yet: %s', self.name, e)
                await asyncio.sleep(self.RELEASE_INTERVAL)
            else:
                return

    async def _wait_for_status(self, bit: int, *, expected: bool) -> None:
        """Wait until a bit of the status byte has the expected state."""
        try:
            async with asyncio.timeout(self.CONFIRMATION_TIMEOUT):
                while bool((await self._read(self.slot))[0] & bit) != expected:
                    await asyncio.sleep(self.CONFIRMATION_INTERVAL)
        except TimeoutError as e:
            raise TimeoutError(f'Counter {self.name} did not confirm the command') from e
