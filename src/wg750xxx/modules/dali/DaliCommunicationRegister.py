"""Implementation of DaliCommunicationRegister."""

import logging
import sys
import time

from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modules.dali.ControlByte import ControlByte
from wg750xxx.modules.dali.DaliError import DaliError
from wg750xxx.modules.dali.DaliInputMessage import DaliInputMessage
from wg750xxx.modules.dali.DaliOutputMessage import DaliOutputMessage
from wg750xxx.modules.dali.StatusByte import StatusByte

log = logging.getLogger(__name__)
# Allow ten times longer when a debugger is attached
DEBUG_TIMEOUT_FACTOR = 10 if hasattr(sys, 'gettrace') and sys.gettrace() is not None else 1

class DaliCommunicationRegister:
    """Represents the DALI communication registers for synchronous Modbus operations.

    Provides methods for reading and writing DALI messages, managing control and status bytes, and synchronizing with the DALI master.
    """

    def __init__(self, modbus_connection: ModbusConnection, modbus_address: AddressDict) -> None:
        """Initialize the DALI communication register.

        Args:
            modbus_connection (ModbusConnection): The Modbus connection.
            modbus_address (AddressDict): The Modbus address mapping.

        """
        self.modbus_connection = modbus_connection
        self.modbus_address = modbus_address
        self.control_byte: ControlByte = ControlByte()
        self.status_byte: StatusByte = StatusByte()
        self.read_control_byte()
        self.read_status_byte()

    def read_request(self) -> bool:
        """Check if the DALI master is requesting a read.

        Returns:
            bool: True if a read is requested, False otherwise.

        """
        return self.status_byte.receive_request != self.control_byte.receive_accept

    def receive_accept(self) -> None:
        """Acknowledge a receive request from the DALI master."""
        self.control_byte.receive_accept = self.status_byte.receive_request
        self.modbus_connection.write_registers(self.modbus_address['holding'], self.control_byte.register)

    def read(self, wait: bool=False) -> DaliInputMessage:
        """Read a DALI input message from the Modbus channels.

        Args:
            wait (bool, optional): Whether to wait for the receive request bit to be set by the DALI master. Defaults to False.

        Returns:
            DaliInputMessage: The received DALI input message.

        """
        if wait:
            self.wait_for_receive_request()
        dali_input_message = DaliInputMessage(self.modbus_connection.read_input_registers(self.modbus_address['input'], 3, True))
        self.status_byte = dali_input_message.status_byte
        if self.status_byte.receive_request != self.control_byte.receive_accept:
            self.receive_accept()
        return dali_input_message

    def read_status_byte(self) -> None:
        """Read the status byte from the Modbus input register."""
        self.status_byte.value = self.modbus_connection.read_input_register(self.modbus_address['input'], True) & 255

    def read_control_byte(self) -> None:
        """Read the control byte from the Modbus holding register."""
        self.control_byte.value = self.modbus_connection.read_holding_register(self.modbus_address['holding'], True) & 255

    def write(self, dali_message: DaliOutputMessage, response: bool=False, timeout: float=0.2) -> DaliInputMessage | None:
        """Write a DALI output message to the Modbus channels and optionally wait for a response.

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
        self.read_status_byte()
        self.read_control_byte()
        if self.read_request():
            data = self.read()
            log.warning('DALI master is requesting an unexpected read before write: %s', data)
            raise DaliError('DALI master is requesting an unexpected read.')
        self.control_byte.transmit_request = not self.status_byte.transmit_accept
        dali_message.control_byte = self.control_byte
        self.modbus_connection.write_registers(self.modbus_address['holding'], dali_message.register)
        self.wait_for_transmit_accept(timeout)
        if response:
            return self.read(wait=False)
        if self.read_request():
            data = self.read()
            log.warning('DALI master is requesting an unexpected read after writing %s \n Data in register: %s', dali_message.register, data)
            raise DaliError('DALI master is requesting an unexpected read.')
        return None

    def wait_for_receive_request(self, timeout: float=0.2) -> None:
        """Wait for a receive request from the DALI master, with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        timeout = timeout * DEBUG_TIMEOUT_FACTOR
        self.read_status_byte()
        while self.status_byte.receive_request == self.control_byte.receive_accept:
            self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError('Timeout waiting for receive request')

    def wait_for_transmit_accept(self, timeout: float=0.2) -> None:
        """Wait for transmit accept from the DALI master, with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        timeout = timeout * DEBUG_TIMEOUT_FACTOR
        self.read_status_byte()
        while self.status_byte.transmit_accept != self.control_byte.transmit_request:
            self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError('Timeout waiting for transmit accept')

    def __str__(self) -> str:
        """Return a string representation of the DALI communication register.

        Returns:
            str: The string representation.

        """
        return f'Status: {self.status_byte.register} Control: {self.control_byte.register}'
