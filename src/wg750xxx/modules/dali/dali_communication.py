"""DALI Message and Communication.

This module defines DALI message classes and communication register interfaces for both synchronous and asynchronous DALI/Modbus operations.
"""

import logging
import sys
import time

from wg750xxx.modbus.registers import Words
from wg750xxx.modbus.state import AddressDict, AsyncModbusConnection, ModbusConnection

from .control_byte import ControlByte
from .exceptions import DaliError
from .status_byte import StatusByte

log = logging.getLogger(__name__)
trace = hasattr(sys, "gettrace") and sys.gettrace() is not None


class DaliInputMessage:
    """Represents a DALI input message received from the DALI bus.

    Provides access to DALI response, address, message bytes, and status byte, and supports conversion to and from Modbus register format.

    Args:
        register (Words): The Modbus register data representing the DALI message.

    Attributes:
        dali_response (int): The DALI response value.
        dali_address (int): The DALI address.
        message_3 (int): Message byte 3.
        message_2 (int): Message byte 2.
        message_1 (int): Message byte 1.
        status_byte (StatusByte): The DALI status byte.
        register (Words): The Modbus register representation.

    """

    def __init__(self, register: Words) -> None:
        """Initialize the DALI input message.

        Args:
            register (Words): The Modbus register data representing the DALI message.

        """
        self.dali_response: int = 0
        self.dali_address: int = 0
        self.message_3: int = 0
        self.message_2: int = 0
        self.message_1: int = 0
        self.status_byte: StatusByte = StatusByte()
        self.register: Words = register

    def __eq__(self, other: object) -> bool:
        """Check if the DALI message is equal to another object.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if the messages are equal, False otherwise.

        """
        if isinstance(other, DaliInputMessage):
            return self.__dict__ == other.__dict__
        return False

    def __repr__(self) -> str:
        """Return a string representation of the DALI input message.

        Returns:
            str: The string representation.

        """
        return f"{self.__class__.__name__} object at {hex(id(self))}: {self.__dict__}"

    def __str__(self) -> str:
        """Return a string representation of the DALI input message.

        Returns:
            str: The string representation.

        """
        return f"{self.__dict__}"

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register.

        Returns:
            Words: The register representation of the DALI message.

        """
        return Words(
            [
                self.dali_response << 8 | self.status_byte.value,
                self.dali_address | self.message_3 << 8,
                self.message_2 | self.message_1 << 8,
            ]
        )

    @register.setter
    def register(self, words: Words) -> None:
        """Set the DALI message from a 6-byte register value.

        Args:
            words (Words): The register value to set.

        """
        self.status_byte.value = words.value[0] & 0xFF
        self.dali_response = words.value[0] >> 8
        self.dali_address = words.value[1] & 0xFF
        self.message_3 = words.value[1] >> 8
        self.message_2 = words.value[2] & 0xFF
        self.message_1 = words.value[2] >> 8


class DaliOutputMessage:
    """Represents a DALI output message to be sent to the DALI bus.

    Supports construction of command, parameter, and brightness messages, and conversion to Modbus register format.

    Args:
        dali_address (int): The DALI address.
        command_code (int | None): The command code.
        parameter_2 (int | None): Optional parameter 2.
        parameter_1 (int | None): Optional parameter 1.
        command_extension (int | None): Optional command extension.
        brightness (int | None): Optional brightness value.

    Raises:
        ValueError: If no valid command or brightness is provided, or if parameters are inconsistent.

    """

    def __init__(
        self,
        dali_address: int = 0x00,
        command_code: int | None = None,
        parameter_2: int | None = None,
        parameter_1: int | None = None,
        command_extension: int | None = None,
        brightness: int | None = None,
    ) -> None:
        """Initialize the DALI output message.

        Args:
            dali_address (int): The DALI address.
            command_code (int | None): The command code.
            parameter_2 (int | None): Optional parameter 2.
            parameter_1 (int | None): Optional parameter 1.
            command_extension (int | None): Optional command extension.
            brightness (int | None): Optional brightness value.

        Raises:
            ValueError: If no valid command or brightness is provided, or if parameters are inconsistent.

        """
        if command_code is None and command_extension is None and brightness is None:
            raise ValueError(
                "One of command_code or command_extension or brightness must be provided"
            )
        if command_extension is None and (
            parameter_1 is not None or parameter_2 is not None
        ):
            raise ValueError(
                "command_extension must be provided if parameter_1 or parameter_2 is provided"
            )
        self.d0: int = command_code or brightness or 0
        self.d1: int = (dali_address << 1) + (
            brightness is None
        )  # Make YAAAAAAS style register value
        self.d2: int = parameter_2 or 0
        self.d3: int = parameter_1 or 0
        self.d4: int = command_extension or 0
        self.control_byte: ControlByte = ControlByte()

    def __eq__(self, other: object) -> bool:
        """Check if the DALI output message is equal to another object.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if the messages are equal, False otherwise.

        """
        if isinstance(other, DaliInputMessage):
            return self.__dict__ == other.__dict__
        return False

    def __repr__(self) -> str:
        """Return a string representation of the DALI output message.

        Returns:
            str: The string representation.

        """
        return f"{self.__class__.__name__} object at {hex(id(self))}: {self.__dict__}"

    def __str__(self) -> str:
        """Return a string representation of the DALI output message.

        Returns:
            str: The string representation.

        """
        return f"{self.__dict__}"

    @property
    def register(self) -> Words:
        """Get the full 6-byte value of the DALI register for this output message.

        Returns:
            Words: The register representation of the DALI output message.

        """
        return Words(
            [
                self.d0 << 8 | self.control_byte.value,
                self.d2 << 8 | self.d1,
                self.d4 << 8 | self.d3,
            ]
        )


class DaliCommunicationRegister:
    """Represents the DALI communication registers for synchronous Modbus operations.

    Provides methods for reading and writing DALI messages, managing control and status bytes, and synchronizing with the DALI master.
    """

    def __init__(
        self, modbus_connection: ModbusConnection, modbus_address: AddressDict
    ) -> None:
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
        self.modbus_connection.write_registers(
            self.modbus_address["holding"], self.control_byte.register
        )

    def read(self, wait: bool = False) -> DaliInputMessage:
        """Read a DALI input message from the Modbus channels.

        Args:
            wait (bool, optional): Whether to wait for the receive request bit to be set by the DALI master. Defaults to False.

        Returns:
            DaliInputMessage: The received DALI input message.

        """
        if wait:
            self.wait_for_receive_request()
        dali_input_message = DaliInputMessage(
            self.modbus_connection.read_input_registers(
                self.modbus_address["input"], 3, True
            )
        )
        self.status_byte = dali_input_message.status_byte
        if self.status_byte.receive_request != self.control_byte.receive_accept:
            self.receive_accept()
        return dali_input_message

    def read_status_byte(self) -> None:
        """Read the status byte from the Modbus input register."""
        self.status_byte.value = (
            self.modbus_connection.read_input_register(
                self.modbus_address["input"], True
            )
            & 0xFF
        )

    def read_control_byte(self) -> None:
        """Read the control byte from the Modbus holding register."""
        self.control_byte.value = (
            self.modbus_connection.read_holding_register(
                self.modbus_address["holding"], True
            )
            & 0xFF
        )

    def write(
        self,
        dali_message: DaliOutputMessage,
        response: bool = False,
        timeout: float = 0.2,
    ) -> DaliInputMessage | None:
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

        if (
            self.read_request()
        ):  # TODO: This is a hack to find out why the DALI master is requesting a read.
            data = self.read()
            log.warning(
                "DALI master is requesting an unexpected read before write: %s", data
            )
            raise DaliError("DALI master is requesting an unexpected read.")

        self.control_byte.transmit_request = not self.status_byte.transmit_accept
        dali_message.control_byte = self.control_byte
        self.modbus_connection.write_registers(
            self.modbus_address["holding"], dali_message.register
        )
        self.wait_for_transmit_accept(timeout)
        if response:
            return self.read(wait=False)
        if (
            self.read_request()
        ):  # TODO: This is a hack to find out why the DALI master is requesting a read.
            data = self.read()
            log.warning(
                "DALI master is requesting an unexpected read after writing %s \n Data in register: %s",
                dali_message.register,
                data,
            )
            raise DaliError("DALI master is requesting an unexpected read.")

        return None

    def wait_for_receive_request(self, timeout: float = 0.2) -> None:
        """Wait for a receive request from the DALI master, with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        timeout = timeout * (10 * trace)  # For debugging
        self.read_status_byte()
        while self.status_byte.receive_request == self.control_byte.receive_accept:
            self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError("Timeout waiting for receive request")

    def wait_for_transmit_accept(self, timeout: float = 0.2) -> None:
        """Wait for transmit accept from the DALI master, with a timeout.

        Args:
            timeout (float, optional): Timeout in seconds. Defaults to 0.2.

        Raises:
            TimeoutError: If waiting times out.

        """
        start_time = time.time()
        timeout = timeout * (10 * trace)
        self.read_status_byte()
        while self.status_byte.transmit_accept != self.control_byte.transmit_request:
            self.read_status_byte()
            if time.time() - start_time > timeout:
                raise TimeoutError("Timeout waiting for transmit accept")

    def __str__(self) -> str:
        """Return a string representation of the DALI communication register.

        Returns:
            str: The string representation.

        """
        return (
            f"Status: {self.status_byte.register} Control: {self.control_byte.register}"
        )


class AsyncDaliCommunicationRegister:
    """Asynchronous version of DaliCommunicationRegister using AsyncModbusConnection.

    Provides async methods for reading and writing DALI messages, managing control and status bytes, and synchronizing with the DALI master.
    """

    def __init__(
        self, modbus_connection: AsyncModbusConnection, modbus_address: AddressDict
    ) -> None:
        """Initialize the AsyncDaliCommunicationRegister with the given connection and address.

        Args:
            modbus_connection (AsyncModbusConnection): The async Modbus connection.
            modbus_address (AddressDict): The Modbus address mapping.

        """
        self.modbus_connection = modbus_connection
        self.modbus_address = modbus_address
        self.control_byte: ControlByte = ControlByte()
        self.status_byte: StatusByte = StatusByte()
        # Async: user must call async read_control_byte/read_status_byte after init

    async def read_request(self) -> bool:
        """Check asynchronously if a receive request is pending.

        Returns:
            bool: True if a receive request is pending, False otherwise.

        """
        return self.status_byte.receive_request != self.control_byte.receive_accept

    async def receive_accept(self) -> None:
        """Acknowledge the receive request asynchronously."""
        self.control_byte.receive_accept = self.status_byte.receive_request
        await self.modbus_connection.write_registers(
            self.modbus_address["holding"], self.control_byte.register
        )

    async def read(self, wait: bool = False) -> DaliInputMessage:
        """Asynchronously read a DALI input message, optionally waiting for a receive request.

        Args:
            wait (bool, optional): Whether to wait for a receive request. Defaults to False.

        Returns:
            DaliInputMessage: The received DALI input message.

        """
        if wait:
            await self.wait_for_receive_request()
        words = await self.modbus_connection.read_input_registers(
            self.modbus_address["input"], 3
        )
        dali_input_message = DaliInputMessage(words)
        self.status_byte = dali_input_message.status_byte
        if self.status_byte.receive_request != self.control_byte.receive_accept:
            await self.receive_accept()
        return dali_input_message

    async def read_status_byte(self) -> None:
        """Asynchronously read the status byte from the Modbus input register."""
        value = await self.modbus_connection.read_input_register(
            self.modbus_address["input"]
        )
        self.status_byte.value = value & 0xFF

    async def read_control_byte(self) -> None:
        """Asynchronously read the control byte from the Modbus holding register."""
        value = await self.modbus_connection.read_holding_register(
            self.modbus_address["holding"]
        )
        self.control_byte.value = value & 0xFF

    async def write(
        self,
        dali_message: DaliOutputMessage,
        response: bool = False,
        timeout: float = 0.2,
    ) -> DaliInputMessage | None:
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
            log.warning(
                "DALI master is requesting an unexpected read before write: %s", data
            )
            raise DaliError("DALI master is requesting an unexpected read.")
        self.control_byte.transmit_request = not self.status_byte.transmit_accept
        dali_message.control_byte = self.control_byte
        await self.modbus_connection.write_registers(
            self.modbus_address["holding"], dali_message.register
        )
        await self.wait_for_transmit_accept(timeout)
        if response:
            return await self.read(wait=False)
        if await self.read_request():
            data = await self.read()
            log.warning(
                "DALI master is requesting an unexpected read after writing %s \n Data in register: %s",
                dali_message.register,
                data,
            )
            raise DaliError("DALI master is requesting an unexpected read.")
        return None

    async def wait_for_receive_request(self, timeout: float = 0.2) -> None:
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
                raise TimeoutError("Timeout waiting for receive request")

    async def wait_for_transmit_accept(self, timeout: float = 0.2) -> None:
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
                raise TimeoutError("Timeout waiting for transmit accept")

    def __str__(self) -> str:
        """Return a string representation of the async DALI communication register.

        Returns:
            str: The string representation.

        """
        return (
            f"Status: {self.status_byte.register} Control: {self.control_byte.register}"
        )
