"""Implementation of AsyncDaliCommunicationRegister."""

import logging
import time

from wg750xxx.modbus.AsyncModbusConnection import AsyncModbusConnection
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modules.dali.ControlByte import ControlByte
from wg750xxx.modules.dali.DaliError import DaliError
from wg750xxx.modules.dali.DaliInputMessage import DaliInputMessage
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.StatusByte import StatusByte

log = logging.getLogger(__name__)

class AsyncDaliCommunicationRegister:
    """Asynchronous version of DaliCommunicationRegister using AsyncModbusConnection.

    Provides async methods for reading and writing DALI messages, managing control and status bytes, and synchronizing with the DALI master.
    """

    def __init__(self, modbus_connection: AsyncModbusConnection, modbus_address: AddressDict) -> None:
        """Initialize the AsyncDaliCommunicationRegister with the given connection and address.

        Args:
            modbus_connection (AsyncModbusConnection): The async Modbus connection.
            modbus_address (AddressDict): The Modbus address mapping.

        """
        self.modbus_connection = modbus_connection
        self.modbus_address = modbus_address
        self.control_byte: ControlByte = ControlByte()
        self.status_byte: StatusByte = StatusByte()

    async def read_request(self) -> bool:
        """Check asynchronously if a receive request is pending.

        Returns:
            bool: True if a receive request is pending, False otherwise.

        """
        return self.status_byte.receive_request != self.control_byte.receive_accept

    async def receive_accept(self) -> None:
        """Acknowledge the receive request asynchronously."""
        self.control_byte.receive_accept = self.status_byte.receive_request
        await self.modbus_connection.write_registers(self.modbus_address['holding'], self.control_byte.register)

    async def read(self, wait: bool=False) -> DaliInputMessage:
        """Asynchronously read a DALI input message, optionally waiting for a receive request.

        Args:
            wait (bool, optional): Whether to wait for a receive request. Defaults to False.

        Returns:
            DaliInputMessage: The received DALI input message.

        """
        if wait:
            await self.wait_for_receive_request()
        words = await self.modbus_connection.read_input_registers(self.modbus_address['input'], 3)
        dali_input_message = DaliInputMessage(words)
        self.status_byte = dali_input_message.status_byte
        if self.status_byte.receive_request != self.control_byte.receive_accept:
            await self.receive_accept()
        return dali_input_message

    async def read_status_byte(self) -> None:
        """Asynchronously read the status byte from the Modbus input register."""
        value = await self.modbus_connection.read_input_register(self.modbus_address['input'])
        self.status_byte.value = value & 255

    async def read_control_byte(self) -> None:
        """Asynchronously read the control byte from the Modbus holding register."""
        value = await self.modbus_connection.read_holding_register(self.modbus_address['holding'])
        self.control_byte.value = value & 255

    async def write(self, dali_message: DaliOutputMessage, response: bool=False, timeout: float=0.2) -> DaliInputMessage | None:
        """Asynchronously write a DALI output message and optionally wait for a response.

        Args:
            dali_message (DaliOutputMessage): The DALI message to write.
            response (bool, optional): Whether to wait for a response. Defaults to False.
            timeout (float, optional): Timeout for the operation in seconds. Defaults to 0.2.

        Returns:
            DaliInputMessage | None: The DALI message response, or None if not requested.

        Raises:
            DaliError: If the DALI master is requesting an unexpected read.
            TimeoutError: If waiting for transmit/receive accept times out.

        """
        await self.read_status_byte()
        await self.read_control_byte()
        if await self.read_request():
            data = await self.read()
            log.warning('DALI master is requesting an unexpected read before write: %s', data)
            raise DaliError('DALI master is requesting an unexpected read.')
        self.control_byte.transmit_request = not self.status_byte.transmit_accept
        dali_message.control_byte = self.control_byte
        await self.modbus_connection.write_registers(self.modbus_address['holding'], dali_message.register)
        await self.wait_for_transmit_accept(timeout)
        if response:
            return await self.read(wait=False)
        if await self.read_request():
            data = await self.read()
            log.warning('DALI master is requesting an unexpected read after writing %s \n Data in register: %s', dali_message.register, data)
            raise DaliError('DALI master is requesting an unexpected read.')
        return None

    async def wait_for_receive_request(self, timeout: float=0.2) -> None:
        """Wait asynchronously for a receive request with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        await self.read_status_byte()
        while self.status_byte.receive_request == self.control_byte.receive_accept:
            await self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError('Timeout waiting for receive request')

    async def wait_for_transmit_accept(self, timeout: float=0.2) -> None:
        """Wait asynchronously for transmit accept with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        await self.read_status_byte()
        while self.status_byte.transmit_accept != self.control_byte.transmit_request:
            await self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError('Timeout waiting for transmit accept')

    def __str__(self) -> str:
        """Return a string representation of the async DALI communication register.

        Returns:
            str: The string representation.

        """
        return f'Status: {self.status_byte.register} Control: {self.control_byte.register}'
