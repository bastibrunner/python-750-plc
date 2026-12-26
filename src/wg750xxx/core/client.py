"""Async Modbus TCP client for WAGO 750 couplers."""

import asyncio
from collections.abc import Sequence
import logging
import time
from typing import Any

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

from .exceptions import ModbusConnectionError, ModbusResponseError
from .image import Area

log = logging.getLogger(__name__)

# Outputs are written from address 0 on and read back from address 512 on
OUTPUT_READ_OFFSET = 512
# Behind these limits the coupler maps other data to the same address range
MAX_BITS = 512
MAX_WORDS = 256
# Limits of a single Modbus request
READ_BITS, READ_WORDS = 2000, 125
WRITE_BITS, WRITE_WORDS = 1968, 123


class ModbusClient:
    """The only place that talks Modbus. Requests are sent one after the other.

    A lost connection is re-established by the next request. While the controller is not
    reachable, requests fail at once and a new attempt is made after a growing delay.
    Failed requests are never repeated, so outdated output values are not written later.
    """

    def __init__(self, host: str, port: int = 502, *, timeout: float = 3.0, min_retry_delay: float = 0.5, max_retry_delay: float = 30.0) -> None:
        """Create a client; the connection is opened by connect() or the first request.

        Args:
            host: Host name or IP address of the controller.
            port: Modbus TCP port.
            timeout: Seconds to wait for the connection and for each answer.
            min_retry_delay: Seconds to wait after the first failed connection attempt.
            max_retry_delay: Upper limit of the delay, which doubles with every failure.

        """
        self._host = host
        self._port = port
        self._timeout = timeout
        self._min_retry_delay = min_retry_delay
        self._max_retry_delay = max_retry_delay
        self._retry_delay = min_retry_delay
        self._next_attempt = 0.0
        self._client: AsyncModbusTcpClient | None = None
        self._lock = asyncio.Lock()
        self.connections = 0  # number of connections opened so far

    @property
    def connected(self) -> bool:
        """Whether the connection is open."""
        return self._client is not None and self._client.connected

    async def connect(self) -> None:
        """Open the connection now, regardless of a running retry delay."""
        async with self._lock:
            if not self.connected:
                await self._open()

    async def close(self) -> None:
        """Close the connection after the running request has finished."""
        async with self._lock:
            self._drop()

    async def read(self, area: Area, address: int, count: int) -> list[int]:
        """Read bits or words of the process image; outputs are read back."""
        self._check_range(area, address, count)
        offset = OUTPUT_READ_OFFSET if area.is_output else 0
        limit = READ_BITS if area.is_bit else READ_WORDS
        values: list[int] = []
        for start in range(address, address + count, limit):
            size = min(limit, address + count - start)
            values.extend(await self._read(area, start + offset, size))
        return values

    async def read_special(self, address: int, count: int = 1) -> list[int]:
        """Read special registers of the coupler, such as its configuration."""
        return await self._read(Area.INPUT, address, count)

    async def write(self, area: Area, address: int, values: Sequence[int]) -> None:
        """Write outputs and wait until the controller has confirmed them."""
        if not area.is_output:
            raise ValueError(f'{area.value} can not be written')
        self._check_range(area, address, len(values))
        limit = WRITE_BITS if area.is_bit else WRITE_WORDS
        for index in range(0, len(values), limit):
            chunk = list(values[index:index + limit])
            if area is Area.COIL:
                await self._request('write_coils', address + index, [bool(value) for value in chunk])
            else:
                await self._request('write_registers', address + index, chunk)

    @staticmethod
    def _check_range(area: Area, address: int, count: int) -> None:
        """Raise a ValueError unless the range is part of the directly addressable image."""
        limit = MAX_BITS if area.is_bit else MAX_WORDS
        if address < 0 or count < 1 or address + count > limit:
            raise ValueError(f'{area.value} {address} with length {count} is outside the supported range 0-{limit - 1}')

    async def _read(self, area: Area, address: int, count: int) -> list[int]:
        """Send a single read request."""
        methods = {
            Area.COIL: 'read_coils',
            Area.DISCRETE: 'read_discrete_inputs',
            Area.INPUT: 'read_input_registers',
            Area.HOLDING: 'read_holding_registers',
        }
        response = await self._request(methods[area], address, count=count)
        # Bits are padded to full bytes
        values = list(response.bits if area.is_bit else response.registers)[:count]
        if len(values) != count:
            raise ModbusResponseError(f'Expected {count} values from address {address}, got {len(values)}')
        return values

    async def _request(self, method: str, *args: Any, **kwargs: Any) -> Any:
        """Call a method of the pymodbus client, opening the connection if necessary.

        The type of the answer has different names in the versions of pymodbus.
        """
        async with self._lock:
            if not self.connected:
                if time.monotonic() < self._next_attempt:
                    raise ModbusConnectionError(f'{self._host}:{self._port} is not reachable')
                await self._open()
            assert self._client is not None
            try:
                response = await getattr(self._client, method)(*args, **kwargs)
            except ModbusException as e:
                self._drop()
                # Newer versions of pymodbus hide a cancellation, which would keep the task alive
                task = asyncio.current_task()
                if isinstance(e.__cause__, asyncio.CancelledError) and task is not None and task.cancelling():
                    raise asyncio.CancelledError from e
                raise ModbusConnectionError(f'No answer from {self._host}:{self._port}: {e}') from e
            except BaseException:
                self._drop()
                raise
        if response.isError():
            raise ModbusResponseError(f'{self._host}:{self._port} rejected the request: {response}')
        return response

    async def _open(self) -> None:
        """Open a new connection."""
        self._drop()
        # Reconnecting and repeating requests is up to this class
        client = AsyncModbusTcpClient(self._host, port=self._port, timeout=self._timeout, retries=0, reconnect_delay=0)
        try:
            connected = await client.connect()
        except BaseException:
            client.close()
            raise
        if not connected:
            client.close()
            self._next_attempt = time.monotonic() + self._retry_delay
            self._retry_delay = min(self._retry_delay * 2, self._max_retry_delay)
            raise ModbusConnectionError(f'Can not connect to {self._host}:{self._port}')
        log.info('Connected to %s:%s', self._host, self._port)
        self._client = client
        self.connections += 1
        self._retry_delay = self._min_retry_delay
        self._next_attempt = 0.0

    def _drop(self) -> None:
        """Close the connection.

        Necessary after every unanswered request: pymodbus does not compare transaction
        ids and would take a late answer for the answer to the next request.
        """
        if self._client is not None:
            self._client.close()
            self._client = None
