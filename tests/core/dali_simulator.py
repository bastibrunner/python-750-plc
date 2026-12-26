"""Simulated DALI master 750-641 with lamps, as described in its manual."""

import asyncio
from collections import deque
from dataclasses import dataclass, field

from .simulator import WagoSimulator

TRANSMIT, RECEIVE, INIT = 1, 2, 4
MASK = 255  # "no change" for a brightness and "not part of the scene"


@dataclass
class Lamp:
    """Ballast with its settings."""

    level: int = 0
    max_level: int = 254
    min_level: int = 1
    fade_time: int = 0
    fade_rate: int = 7
    power_on_level: int = 254
    system_failure_level: int = 254
    physical_min_level: int = 1
    long_address: int = 0x123456
    is_reset: bool = False
    groups: set[int] = field(default_factory=set)
    scenes: list[int] = field(default_factory=lambda: [MASK] * 16)
    failure: bool = False
    ignored_settings: int = 0  # number of coming changes the lamp misses

    def set_level(self, level: int) -> None:
        """Set the brightness within the limits."""
        if level != MASK:
            self.level = level and min(max(level, self.min_level), self.max_level)

    def reset(self) -> None:
        """Go back to the initial settings."""
        self.level = self.max_level = 254
        self.min_level = self.physical_min_level
        self.power_on_level = self.system_failure_level = 254
        self.fade_time, self.fade_rate = 0, 7
        self.groups = set()
        self.scenes = [MASK] * 16
        self.is_reset = True


class DaliModule:
    """Reacts to the handshake, some time after the outputs were written."""

    def __init__(self, plc: WagoSimulator, inputs: int = 0, holding: int = 0) -> None:
        """Connect the module to the process image."""
        self.plc = plc
        self.inputs = inputs
        self.holding = holding
        self.lamps: dict[int, Lamp] = {}
        self.without_address: list[Lamp] = []
        self.twins: dict[int, Lamp] = {}  # second lamps with the same address
        self.blink_time = 0.0
        self.delay = 0.002
        self.answer_delay = 0.002  # from the confirmation to the answer of a lamp
        self.stuck = False
        self.errors = 0
        self.log: list[tuple[int, ...]] = []
        self._messages: deque[tuple[int, ...]] = deque()
        self._busy = False
        self._initialized = False
        self._previous: tuple[tuple[int, ...], float] = ((), 0)
        self._dtr = 0
        plc.on_write = self.react

    @property
    def status(self) -> int:
        """Return the status byte."""
        return self.plc.inputs[self.inputs] & 0xFF

    @status.setter
    def status(self, value: int) -> None:
        word = self.plc.inputs[self.inputs]
        self.plc.inputs[self.inputs] = word & 0xFF00 | value

    @property
    def control(self) -> int:
        """Return the control byte."""
        return self.plc.holding[self.holding] & 0xFF

    def react(self) -> None:
        """React to written outputs."""
        if self.control & INIT and not self._initialized:
            self.stuck = False
            self.status = INIT
        self._initialized = bool(self.control & INIT)
        self._send_next()
        if (self.control ^ self.status) & TRANSMIT and not self._busy:
            self._busy = True
            blinking = self.plc.holding[self.holding + 2] >> 8 == 0x05
            delay = self.blink_time if blinking else self.delay
            asyncio.get_running_loop().call_later(delay, self._finish)

    def report(self, *data: int) -> None:
        """Send a message on its own."""
        self._messages.append(data)
        self._send_next()

    def _finish(self) -> None:
        """Execute the request and confirm it."""
        self._busy = False
        if self.stuck or not (self.control ^ self.status) & TRANSMIT:
            return
        words = self.plc.holding[self.holding : self.holding + 3]
        d1, d2 = words[1] & 0xFF, words[1] >> 8
        d3, d4 = words[2] & 0xFF, words[2] >> 8
        data = (words[0] >> 8, d1, d2, d3, d4)
        self.log.append(data)
        if d4:
            self._macro(d1, d2, d3, d4)
        else:
            self._standard(data[0], d1)
        self._previous = (data, asyncio.get_running_loop().time())
        self.status = (self.status ^ TRANSMIT) & ~INIT & 0x07 | self.errors
        # Lamps answer after the confirmation
        asyncio.get_running_loop().call_later(self.answer_delay, self._send_next)

    def _send_next(self) -> None:
        """Send a message after the last one was accepted."""
        if self._messages and not (self.control ^ self.status) & RECEIVE:
            d0, d1, d2, d3, d4 = self._messages.popleft()
            status = self.status ^ RECEIVE
            start = self.inputs
            self.plc.inputs[start : start + 3] = [
                d0 << 8 | status,
                d2 << 8 | d1,
                d4 << 8 | d3,
            ]

    def _addressed(self, address: int) -> list[Lamp]:
        """Return the lamps meant by an address byte."""
        number = address >> 1
        if number < 64:
            return [self.lamps[number]] if number in self.lamps else []
        if number < 80:
            return [lamp for lamp in self.lamps.values() if number - 64 in lamp.groups]
        return list(self.lamps.values())

    def _standard(self, code: int, address: int) -> None:
        """Execute a command of the DALI standard."""
        lamps = self._addressed(address)
        if not address & 1:
            for lamp in lamps:
                lamp.set_level(code)
        elif code >= 144:
            for lamp in lamps[:1]:
                answer = self._answer(lamp, code)
                if answer is not None:
                    self._messages.append((answer, address, 0, 0, 0))
        elif 32 <= code <= 128:
            data, time = self._previous
            now = asyncio.get_running_loop().time()
            if data == (code, address, 0, 0, 0) and now - time < 0.1:
                self._configure(lamps, code)
        else:
            for lamp in lamps:
                self._switch(lamp, code)

    @staticmethod
    def _switch(lamp: Lamp, code: int) -> None:
        """Change the brightness."""
        if code >= 16:
            lamp.set_level(lamp.scenes[code - 16])
        elif code in (0, 5, 6):
            lamp.set_level({0: 0, 5: 254, 6: 1}[code])
        elif lamp.level:
            lamp.set_level(max(lamp.level + {3: 1, 4: -1}.get(code, 0), 1))

    def _configure(self, lamps: list[Lamp], code: int) -> None:
        """Change settings, with values from the data transfer register."""
        number = code & 15
        for lamp in lamps:
            if lamp.ignored_settings:
                lamp.ignored_settings -= 1
            elif code == 32:
                lamp.reset()
            elif code == 42:
                lamp.max_level = self._dtr
                lamp.set_level(lamp.level)
            elif code == 43:
                lamp.min_level = self._dtr
                lamp.set_level(lamp.level)
            elif code == 44:
                lamp.system_failure_level = self._dtr
            elif code == 45:
                lamp.power_on_level = self._dtr
            elif code == 46:
                lamp.fade_time = self._dtr
            elif code == 47:
                lamp.fade_rate = self._dtr
            elif 64 <= code < 80:
                lamp.scenes[number] = self._dtr
            elif 80 <= code < 96:
                lamp.scenes[number] = MASK
            elif 96 <= code < 112:
                lamp.groups.add(number)
            elif 112 <= code < 128:
                lamp.groups.discard(number)

    @staticmethod
    def _answer(lamp: Lamp, code: int) -> int | None:
        """Answer a query; None is no answer, which means no."""
        if 176 <= code < 192:
            return lamp.scenes[code - 176]
        groups = sum(1 << group for group in lamp.groups)
        return {
            144: lamp.failure << 1 | bool(lamp.level) << 2 | lamp.is_reset << 5,
            145: 0xFF,
            146: 0xFF if lamp.failure else None,
            147: 0xFF if lamp.level else None,
            151: 1,
            153: 6,
            154: lamp.physical_min_level,
            160: lamp.level,
            161: lamp.max_level,
            162: lamp.min_level,
            163: lamp.power_on_level,
            164: lamp.system_failure_level,
            165: lamp.fade_time << 4 | lamp.fade_rate,
            192: groups & 0xFF,
            193: groups >> 8,
            194: lamp.long_address >> 16,
            195: lamp.long_address >> 8 & 0xFF,
            196: lamp.long_address & 0xFF,
        }.get(code)

    def _macro(self, address: int, d2: int, d3: int, code: int) -> None:
        """Execute an extended command."""
        if code == 0x01:
            self._dtr = d3
            self._configure(self._addressed(address), d2)
        elif code == 0x02:
            self._assign(d3, keep_brightness=bool(d2 & 1))
        elif code == 0x03:
            for lamp in self._addressed(address):
                number = next(n for n, other in self.lamps.items() if other is lamp)
                self.without_address.append(self.lamps.pop(number))
        elif code == 0x04:
            self.lamps[d2 >> 1] = self.lamps.pop(address >> 1)
        elif code == 0x05:
            for lamp in self._addressed(address):
                lamp.level = 254
                if not self.blink_time:
                    # Confirmed at the beginning, so the lamp is still blinking
                    loop = asyncio.get_running_loop()
                    loop.call_later(0.012, setattr, lamp, "level", 254)
        elif 0x06 <= code <= 0x0D:
            first = 32 * (code % 2)
            tests = {
                3: lambda _: True,
                4: lambda _: False,
                5: lambda lamp: lamp.failure,
                6: lambda lamp: lamp.level > 0,
            }
            bits = sum(
                1 << number - first
                for number, lamp in self.lamps.items()
                if first <= number < first + 32 and tests[code // 2](lamp)
            )
            self._answer_macro(*bits.to_bytes(4, "little"))
        elif code == 0x17:
            self._answer_macro(0xFF, 0xFF, 7, 4)

    def _assign(self, lamps: int, *, keep_brightness: bool) -> None:
        """Give addresses to all lamps, those without one or those with this address."""
        if lamps == 0:
            # The order depends on random numbers
            self.without_address += reversed(self.lamps.values())
            self.lamps = {}
        elif lamps != 0xFF:
            number = lamps >> 1
            self.without_address += [self.lamps.pop(number), self.twins.pop(number)]
        for lamp in self.without_address:
            free = next(number for number in range(64) if number not in self.lamps)
            self.lamps[free] = lamp
            if not keep_brightness:
                lamp.level = 254
        self.without_address = []

    def _answer_macro(self, d0: int, d2: int, d3: int, d4: int) -> None:
        """Answer together with the confirmation and without a message of its own.

        The manual does not say so, but the real module does it like this.
        """
        start = self.inputs
        self.plc.inputs[start : start + 3] = [
            d0 << 8 | self.status,
            d2 << 8,
            d4 << 8 | d3,
        ]
