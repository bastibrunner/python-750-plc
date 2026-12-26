"""What the coupler or controller says about itself."""

from dataclasses import dataclass

from .client import ModbusClient
from .exceptions import ModbusResponseError


@dataclass(frozen=True)
class ControllerInfo:
    """Type, firmware and network address. Values the device does not provide are None."""

    series: int | None = None
    item: int | None = None
    description: str | None = None
    revision: int | None = None
    firmware_version: str | None = None
    # As reported, for example 'Nov 22 2016 09:27:10'
    firmware_date: str | None = None
    # The only unique value; there is no serial number
    mac_address: str | None = None


async def read_controller_info(client: ModbusClient) -> ControllerInfo:
    """Read the information registers, which differ between the devices."""
    major, minor = await _number(client, 0x2013), await _number(client, 0x2014)
    time, date = await _text(client, 0x2021, 8), await _text(client, 0x2022, 8)
    mac = await _words(client, 0x1031, 3)
    return ControllerInfo(
        series=await _number(client, 0x2011),
        item=await _number(client, 0x2012),
        description=await _text(client, 0x2020, 16),
        revision=await _number(client, 0x2010),
        firmware_version=None if major is None or minor is None else f'{major}.{minor}',
        firmware_date=' '.join(part for part in (date, time) if part) or None,
        mac_address=':'.join(f'{byte:02x}' for word in mac for byte in word.to_bytes(2)) if mac and any(mac) else None,
    )


async def _words(client: ModbusClient, address: int, count: int) -> list[int] | None:
    """Read registers, or None if the device does not have them."""
    try:
        return await client.read_special(address, count)
    except ModbusResponseError:
        return None


async def _number(client: ModbusClient, address: int) -> int | None:
    """Read a number."""
    words = await _words(client, address, 1)
    return None if words is None else words[0]


async def _text(client: ModbusClient, address: int, count: int) -> str | None:
    """Read a text with the first character in the low byte, ended by a zero."""
    words = await _words(client, address, count)
    if words is None:
        return None
    data = b''.join(word.to_bytes(2, 'little') for word in words)
    return data.split(b'\0')[0].decode('latin-1').strip() or None
