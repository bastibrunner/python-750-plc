"""Simulated WAGO coupler: a small Modbus TCP server on localhost.

It follows the address map of the real device, so the client is tested including pymodbus
and the network. Modules can react to written outputs with the on_write hook.
"""

import asyncio
from collections.abc import Callable
import time
from typing import Self

READ_LIMITS = {1: 2000, 2: 2000, 3: 125, 4: 125}
WRITE_LIMITS = {15: 1968, 16: 123}
ILLEGAL_FUNCTION, ILLEGAL_ADDRESS, ILLEGAL_VALUE = 1, 2, 3
OUTPUT_READ_OFFSET = 512

DI2, DI4, DI16 = 0x8201, 0x8401, 0x9001
DO2, DO4, DO16 = 0x8202, 0x8402, 0x9002
# Discrete inputs, coils, input words, holding words
MODULE_SIZES = {
    DI2: (2, 0, 0, 0),
    DI4: (4, 0, 0, 0),
    DI16: (16, 0, 0, 0),
    DO2: (0, 2, 0, 0),
    DO4: (0, 4, 0, 0),
    DO16: (0, 16, 0, 0),
    459: (0, 0, 4, 0),
    471: (0, 0, 4, 0),
    404: (0, 0, 3, 3),
    451: (0, 0, 8, 0),
    557: (0, 0, 0, 4),
    559: (0, 0, 0, 4),
    641: (0, 0, 3, 3),
}


def text(value: str) -> list[int]:
    """Encode a text like the coupler, with the first character in the low byte."""
    data = value.encode().ljust(len(value) + len(value) % 2, b"\0")
    return [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data), 2)]


class ModbusFault(Exception):
    """Answer a request with a Modbus exception code."""

    def __init__(self, code: int) -> None:
        """Store the exception code."""
        super().__init__(code)
        self.code = code


class WagoSimulator:
    """Coupler with a process image, special registers and faults on demand."""

    def __init__(
        self, *, coils: int = 0, discrete: int = 0, inputs: int = 0, holding: int = 0
    ) -> None:
        """Create a coupler with the given number of bits and words."""
        self.coils = [False] * coils
        self.discrete = [False] * discrete
        self.inputs = [0] * inputs
        self.holding = [0] * holding
        self.special: dict[int, list[int]] = {}  # blocks by start address
        self.on_write: Callable[[], None] | None = None
        self.requests: list[tuple[int, int, int]] = []  # function, address, count
        self.connections = 0
        self.max_parallel = 0
        # Like the real coupler, outputs are read back with their old values for a while
        self.readback_delay = 0.015
        self._outdated: list[tuple[float, list[bool], list[int]]] = []
        self.delays: list[float] = []  # seconds, one entry per coming request
        self._parallel = 0
        self._server: asyncio.Server | None = None
        self._writers: set[asyncio.StreamWriter] = set()
        self.port = 0

    @classmethod
    def with_modules(cls, *identifiers: int) -> Self:
        """Create a coupler with modules, which must be known in MODULE_SIZES."""
        sizes = [MODULE_SIZES[identifier] for identifier in identifiers]
        discrete, coils, inputs, holding = (
            sum(size) for size in zip(*sizes, strict=True)
        )
        simulator = cls(coils=coils, discrete=discrete, inputs=inputs, holding=holding)
        entries = [352, *identifiers]
        simulator.special = {
            0x2030: entries[:65],
            0x2031: entries[65:129],
            0x2032: entries[129:193],
            0x2033: entries[193:],
            0x1022: [holding * 16],
            0x1023: [inputs * 16],
            0x1024: [coils],
            0x1025: [discrete],
            0x1031: [0x0030, 0xDE12, 0x3456],
            0x2010: [10],
            0x2011: [750],
            0x2012: [352],
            0x2013: [1],
            0x2014: [8],
            0x2020: text("WAGO 750-352 FC ETHERNET"),
            0x2021: text("09:27:10"),
            0x2022: text("Nov 22 2016"),
        }
        return simulator

    async def __aenter__(self) -> Self:
        """Start the server."""
        await self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        """Stop the server."""
        await self.stop()

    async def start(self) -> None:
        """Listen, after a stop on the same port again."""
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        """Stop listening and cut all connections."""
        if self._server is not None:
            self._server.close()
            self.disconnect_all()
            await self._server.wait_closed()
            self._server = None

    def disconnect_all(self) -> None:
        """Cut all connections."""
        for writer in self._writers:
            writer.close()

    async def _serve(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Answer the requests of one connection."""
        self.connections += 1
        self._writers.add(writer)
        try:
            while True:
                header = await reader.readexactly(7)
                pdu = await reader.readexactly(int.from_bytes(header[4:6]) - 1)
                self._parallel += 1
                self.max_parallel = max(self.max_parallel, self._parallel)
                try:
                    if self.delays:
                        await asyncio.sleep(self.delays.pop(0))
                    answer = self._answer(pdu)
                finally:
                    self._parallel -= 1
                length = (len(answer) + 1).to_bytes(2)
                writer.write(header[:4] + length + header[6:] + answer)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self._writers.discard(writer)
            writer.close()

    def _answer(self, pdu: bytes) -> bytes:
        """Execute a request."""
        function, address = pdu[0], int.from_bytes(pdu[1:3])
        count = int.from_bytes(pdu[3:5])
        self.requests.append((function, address, count))
        try:
            if function in READ_LIMITS:
                return self._read(function, address, count)
            if function in WRITE_LIMITS:
                return self._write(function, address, count, pdu)
        except ModbusFault as fault:
            return bytes([function | 0x80, fault.code])
        return bytes([function | 0x80, ILLEGAL_FUNCTION])

    def _read(self, function: int, address: int, count: int) -> bytes:
        """Read bits (1, 2) or words (3, 4); each pair behaves the same on the device."""
        if not 1 <= count <= READ_LIMITS[function]:
            raise ModbusFault(ILLEGAL_VALUE)
        if function in (1, 2):
            bits = self._select(address, count, self.discrete, self.coils)
            value = sum(bit << index for index, bit in enumerate(bits))
            data = value.to_bytes((count + 7) // 8, "little")
        else:
            if address in self.special:
                words = (self.special[address] + [0] * count)[:count]
            else:
                words = self._select(address, count, self.inputs, self.holding)
            data = b"".join(word.to_bytes(2) for word in words)
        return bytes([function, len(data)]) + data

    def _select(
        self, address: int, count: int, inputs: list[int], outputs: list[int]
    ) -> list[int]:
        """Select inputs, or outputs from address 512 on."""
        source = inputs
        if address >= OUTPUT_READ_OFFSET:
            source, address = outputs, address - OUTPUT_READ_OFFSET
            now = time.monotonic()
            self._outdated = [entry for entry in self._outdated if entry[0] > now]
            if self._outdated:
                source = self._outdated[0][1 if outputs is self.coils else 2]
        if address + count > len(source):
            raise ModbusFault(ILLEGAL_ADDRESS)
        return source[address : address + count]

    def _write(self, function: int, address: int, count: int, pdu: bytes) -> bytes:
        """Write bits (15) or words (16)."""
        if not 1 <= count <= WRITE_LIMITS[function]:
            raise ModbusFault(ILLEGAL_VALUE)
        target = self.coils if function == 15 else self.holding
        if address + count > len(target):
            raise ModbusFault(ILLEGAL_ADDRESS)
        visible = time.monotonic() + self.readback_delay
        self._outdated.append((visible, self.coils.copy(), self.holding.copy()))
        data = pdu[6:]
        if function == 15:
            value = int.from_bytes(data, "little")
            target[address : address + count] = [
                bool(value >> i & 1) for i in range(count)
            ]
        else:
            target[address : address + count] = [
                int.from_bytes(data[2 * i : 2 * i + 2]) for i in range(count)
            ]
        if self.on_write is not None:
            self.on_write()
        return pdu[:5]
