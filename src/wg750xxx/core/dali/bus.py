"""Queue and handshake of the DALI master 750-641."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import IntEnum
import logging

from wg750xxx.core.exceptions import (
    DaliError,
    DaliNoAnswerError,
    DaliTimeoutError,
    ModbusError,
)
from wg750xxx.core.image import ProcessImage, Slot

from .protocol import Address, Answer, Macro, Request, macro

log = logging.getLogger(__name__)

ReadFunction = Callable[[Slot], Awaitable[list[int]]]
WriteFunction = Callable[[Slot, Sequence[int]], Awaitable[None]]

# A command is requested by making TRANSMIT in the control byte differ from the status byte
# and is done when both are equal again. RECEIVE works the same way for messages from the
# module, with the roles exchanged.
_TRANSMIT = 1 << 0
_RECEIVE = 1 << 1
_INIT = 1 << 2
_LAMP_ERROR = 1 << 3
_ERRORS = {1 << 4: 'transmission error', 1 << 5: 'bus error, for example a short circuit', 1 << 6: 'general module error'}


class Priority(IntEnum):
    """Order of the waiting requests; lower values are sent first."""

    SWITCH = 0
    SETUP = 1
    QUERY = 2


@dataclass
class _Entry:
    """Waiting request with everyone who waits for its result; None resets the module."""

    request: Request | None
    priority: Priority
    futures: list[asyncio.Future[Answer | None]] = field(default_factory=list)


class DaliBus:
    """Sends requests to the module one after the other.

    The Modbus connection is only used for short single requests and is free while the module
    works, so that slow DALI commands do not delay other modules.
    """

    # Seconds between two looks at the status byte; longer after SLOW_AFTER seconds
    INTERVAL = 0.005
    SLOW_INTERVAL = 0.05
    SLOW_AFTER = 0.5
    # Seconds
    ANSWER_TIMEOUT = 0.3
    BUSY_TIMEOUT = 5.0
    REPEAT_LIMIT = 0.1

    def __init__(self, image: ProcessImage, slot: Slot, output: Slot, read: ReadFunction, write: WriteFunction) -> None:
        """Create the bus; slot and output are the words of the module."""
        self.slot = slot
        self._image = image
        self._output = output
        self._control_slot = Slot(output.area, output.address)
        self._read = read
        self._write = write
        self._waiting: list[_Entry] = []
        self._current: _Entry | None = None
        self._wake = asyncio.Event()
        self._idle = asyncio.Event()
        self._idle.set()
        self._finishing = False
        self._task: asyncio.Task[None] | None = None
        self._callbacks: dict[object, Callable[[Answer], None]] = {}

    @property
    def lamp_error(self) -> bool:
        """Whether the module reports a defective lamp or ballast."""
        return bool(self._image.get(self.slot)[0] & _LAMP_ERROR)

    async def send(self, request: Request, priority: Priority = Priority.SWITCH) -> None:
        """Send a request and wait until the module has executed it.

        If the brightness of the same lamps is set again while the request is still waiting,
        only the newer one is sent. Both calls return when that is done.
        """
        await self._submit(request, priority)

    async def query(self, request: Request, priority: Priority = Priority.QUERY) -> Answer:
        """Send a query and return the answer."""
        if not request.has_answer:
            raise ValueError('This request has no answer')
        answer = await self._submit(request, priority)
        assert answer is not None
        return answer

    async def reset_module(self) -> None:
        """Bring the module into its initial state; lamps and their settings are not changed."""
        await self._submit(None, Priority.SWITCH)

    def subscribe(self, callback: Callable[[Answer], None]) -> Callable[[], None]:
        """Call the function for messages that do not answer a query; returns a function that ends this."""
        key = object()
        self._callbacks[key] = callback

        def unsubscribe() -> None:
            self._callbacks.pop(key, None)

        return unsubscribe

    def refresh(self) -> None:
        """Fetch a message the module sends on its own. Called by the hub when the inputs change."""
        control = self._image.get(self._control_slot)[0]
        if self._task is not None and self._current is None and (self._image.get(self.slot)[0] ^ control) & _RECEIVE:
            self._wake.set()

    def start(self) -> None:
        """Accept requests; messages of the module are confirmed from now on."""
        self._finishing = False
        self._task = asyncio.create_task(self._run(), name=f'wg750xxx DALI {self.slot.address}')

    async def finish(self) -> None:
        """Send everything except waiting queries. Called by the hub before it stops."""
        self._finishing = True
        self._fail_waiting(RuntimeError('Hub is stopping'), Priority.QUERY)
        await self._idle.wait()

    async def stop(self) -> None:
        """Give up all requests. Called by the hub."""
        self._finishing = True
        if self._task is not None:
            self._task.cancel()
            await asyncio.wait({self._task})
            self._task = None
        self._fail_waiting(RuntimeError('Hub is stopped'))

    async def _submit(self, request: Request | None, priority: Priority) -> Answer | None:
        """Queue a request and wait for its result."""
        if self._task is None or self._finishing:
            raise RuntimeError('Hub is not running')
        entry = _Entry(request, priority)
        if request is not None and request.sets_level_of is not None and priority is Priority.SWITCH:
            self._enqueue_level(entry, request.sets_level_of)
        else:
            self._waiting.append(entry)
        future: asyncio.Future[Answer | None] = asyncio.get_running_loop().create_future()
        entry.futures.append(future)
        self._idle.clear()
        self._wake.set()
        return await future

    def _enqueue_level(self, entry: _Entry, address: Address) -> None:
        """Queue a brightness and drop an older one for the same lamps.

        It takes the place of the older one, unless a request in between may concern the
        same lamps. Then it has to stay behind that one.
        """
        for index, old in enumerate(self._waiting):
            if old.priority is entry.priority and old.request is not None and old.request.sets_level_of == address:
                entry.futures += old.futures
                later = [other for other in self._waiting[index + 1:] if other.priority is entry.priority]
                if address.is_lamp and all(_is_for_other_lamp(other.request, address) for other in later):
                    self._waiting[index] = entry
                    return
                del self._waiting[index]
                break
        self._waiting.append(entry)

    def _next(self) -> _Entry | None:
        """Take the most urgent request somebody still waits for."""
        self._waiting = [entry for entry in self._waiting if not all(future.done() for future in entry.futures)]
        if not self._waiting:
            return None
        entry = min(self._waiting, key=lambda entry: entry.priority)
        self._waiting.remove(entry)
        return entry

    def _fail_waiting(self, error: Exception, lowest: Priority = Priority.SWITCH) -> None:
        """Give up waiting requests with this priority or less urgent ones."""
        for entry in self._waiting:
            if entry.priority >= lowest:
                _resolve(entry, error)
        self._waiting = [entry for entry in self._waiting if entry.priority < lowest]

    async def _run(self) -> None:
        """Execute the requests."""
        try:
            while True:
                self._current = self._next()
                if self._current is not None:
                    await self._execute(self._current)
                    continue
                self._idle.set()
                self.refresh()
                await self._wake.wait()
                self._wake.clear()
                if not self._waiting:
                    await self._fetch_message()
        finally:
            if self._current is not None:
                _resolve(self._current, RuntimeError('Hub is stopped'))
            self._idle.set()

    async def _execute(self, entry: _Entry) -> None:
        """Execute a request and hand over its result."""
        result: Answer | Exception | None = None
        try:
            if entry.request is None:
                await self._initialize()
            else:
                result = await self._transfer(entry.request)
        except ModbusError as e:
            # Lamps should not be switched unexpectedly when the controller is back
            result = e
            self._fail_waiting(e)
        except DaliError as e:
            result = e
        except Exception as e:
            log.exception('Unexpected error while sending to the DALI module')
            result = e
        _resolve(entry, result)

    async def _fetch_message(self) -> None:
        """Fetch a message the module has sent on its own."""
        try:
            await self._settle()
        except (ModbusError, DaliError) as e:
            log.warning('Message of the DALI module could not be read: %s', e)

    async def _transfer(self, request: Request) -> Answer | None:
        """Send a request, twice if required."""
        if request.twice:
            loop = asyncio.get_running_loop()
            await self._exchange(request)
            start = loop.time()
            await self._exchange(request)
            if (duration := loop.time() - start) > self.REPEAT_LIMIT:
                log.warning('Lamps may have ignored a DALI setting, because repeating it took %d ms', duration * 1000)
            return None
        return await self._exchange(request)

    async def _exchange(self, request: Request) -> Answer | None:
        """Send a request and wait for its execution and the answer."""
        loop = asyncio.get_running_loop()
        control = await self._settle() ^ _TRANSMIT
        await self._write(self._output, request.words(control))
        start = loop.time()
        confirmed: float | None = None
        answer: Answer | None = None
        while True:
            words = await self._read(self.slot)
            status = words[0]
            now = loop.time()
            if (status ^ control) & _RECEIVE:
                control ^= _RECEIVE
                message = await self._accept(words, request.data[0] << 8 | control)
                if answer is None and request.is_answered_by(message):
                    answer = message
                else:
                    self._report(message)
                continue
            if not (status ^ control) & _TRANSMIT:
                confirmed = confirmed or now
                if request.has_answer and request.is_macro:
                    # Unlike the answer of a lamp it is there at once and not announced
                    answer = Answer.from_words(words)
                if not request.has_answer or answer is not None or now - confirmed > self.ANSWER_TIMEOUT:
                    break
            elif now - start > request.timeout:
                raise DaliTimeoutError('The DALI module did not confirm the command')
            await self._pause(now - start)
        if errors := [text for bit, text in _ERRORS.items() if status & bit]:
            raise DaliError(f'The DALI module reports: {', '.join(errors)}')
        if request.has_answer and answer is None:
            raise DaliNoAnswerError('No answer from the DALI bus')
        return answer

    async def _settle(self) -> int:
        """Wait for an earlier command, fetch old messages and return the control bits to continue with."""
        loop = asyncio.get_running_loop()
        start = loop.time()
        while True:
            words = await self._read(self.slot)
            output = (await self._read(self._control_slot))[0]
            difference = words[0] ^ output
            if difference & _RECEIVE:
                self._report(await self._accept(words, output ^ _RECEIVE))
            elif not difference & _TRANSMIT:
                return output & (_TRANSMIT | _RECEIVE)
            elif loop.time() - start > self.BUSY_TIMEOUT:
                raise DaliTimeoutError('The DALI module is still busy with an earlier command; reset_module() may help')
            else:
                await self._pause(loop.time() - start)

    async def _initialize(self) -> None:
        """Request the initial state. The data left in the outputs is a harmless query."""
        harmless = macro(Macro.QUERY_VERSION)
        await self._write(self._output, harmless.words(0))
        await self._write(self._output, harmless.words(_INIT))
        try:
            async with asyncio.timeout(self.BUSY_TIMEOUT):
                while not (await self._read(self.slot))[0] & _INIT:
                    await asyncio.sleep(self.SLOW_INTERVAL)
        except TimeoutError as e:
            raise DaliTimeoutError('The DALI module did not confirm the reset') from e
        finally:
            await self._write(self._output, harmless.words(0))

    async def _accept(self, words: Sequence[int], output: int) -> Answer:
        """Confirm a message, so that the module can send the next one."""
        await self._write(self._control_slot, [output])
        return Answer.from_words(words)

    async def _pause(self, elapsed: float) -> None:
        """Wait before the next look at the status byte."""
        await asyncio.sleep(self.INTERVAL if elapsed < self.SLOW_AFTER else self.SLOW_INTERVAL)

    def _report(self, message: Answer) -> None:
        """Pass on a message that does not answer a query."""
        log.debug('Message of the DALI module: %s', message)
        for callback in list(self._callbacks.values()):
            try:
                callback(message)
            except Exception:  # noqa: PERF203
                log.exception('Error in a DALI callback')


def _resolve(entry: _Entry, result: Answer | Exception | None) -> None:
    """Hand over the result to everyone waiting for it."""
    for future in entry.futures:
        if future.done():
            continue
        if isinstance(result, Exception):
            future.set_exception(result)
        else:
            future.set_result(result)


def _is_for_other_lamp(request: Request | None, address: Address) -> bool:
    """Whether a request concerns a single lamp other than this one."""
    if request is None or request.is_macro:
        return False
    other = Address(request.data[1] & 0xFE)
    return other.is_lamp and other != address
