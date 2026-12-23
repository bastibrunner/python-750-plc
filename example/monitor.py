"""Show the modules of a controller and all changes. Only reads, never writes.

Usage: PYTHONPATH=src python example/monitor.py HOST [--port 502] [--seconds 60]
"""

# ruff: noqa: T201
import argparse
import asyncio
from datetime import datetime
import logging
from typing import Any

from wg750xxx.core import Channel, Hub
from wg750xxx.HubConfig import HubConfig


def show_change(channel: Channel, new: Any, old: Any) -> None:
    """Print a change."""
    print(f"{datetime.now():%H:%M:%S.%f} {channel.id}: {old} -> {new}")


async def monitor(config: HubConfig, seconds: float) -> None:
    """Print the modules, then all changes until the time is over."""
    async with Hub(config) as hub:
        for module in hub.modules:
            values = " ".join(str(int(channel.value)) for channel in module.channels)
            slots = ", ".join(
                f"{slot.area.value} {slot.address}-{slot.address + slot.length - 1}"
                for slot in module.slots.values()
            )
            print(f"{module.index:3} {module.name:5} {slots:30} {values}")
        for channel in hub.channels:
            channel.subscribe(show_change)
        await asyncio.sleep(seconds)
        print("Connected" if hub.available else "Connection lost")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("host")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--seconds", type=float, default=60)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    settings = HubConfig(host=args.host, port=args.port, update_interval=100)
    asyncio.run(monitor(settings, args.seconds))
