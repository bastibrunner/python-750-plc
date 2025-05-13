"""Client for Modbus TCP communication (async)."""
import logging
from typing import NoReturn

from pymodbus.client import AsyncModbusTcpClient

log = logging.getLogger(__name__)


async def main_loop(client: AsyncModbusTcpClient) -> NoReturn:
    """Run a continuous loop for the client."""
    while True:
        await client.write_coil(1, True)        # set information in device
        result = await client.read_coils(address=2, count=3)  # get information from device
        log.info(result.bits[0])                # use information

async def main() -> None:
    """Start the client and run a continuous loop."""
    client = AsyncModbusTcpClient('10.22.22.16', port=502)        # Create client object
    await client.connect()                               # connect to device, reconnect automatically
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info('Keyboard interrupt, closing client...')
    except Exception as e:
        log.error("Error in main loop: %s", e)
        raise
    finally:
        client.close()
        log.info('Client closed')

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    import asyncio
    asyncio.run(main())
