"""Implementation of CounterCommunicationRegister."""

import time

from wg750xxx.modbus.constants import Register
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modbus.Words import Words
from wg750xxx.modules.counter.CounterControlByte import CounterControlByte
from wg750xxx.modules.counter.CounterStatusByte import CounterStatusByte

SET_COUNTER_TIMEOUT = 1.0  # seconds


class CounterCommunicationRegister:
    """Communication register for counter modules.

    Provides access to input/output registers, control/status bytes, and value manipulation for counters.

    Process image of the 750-404 (high byte, low byte) in both directions, D0 being the least significant byte:
    word 0: -, status or control byte; word 1: D1, D0; word 2: D3, D2.
    """

    def __init__(self, modbus_connection: ModbusConnection, modbus_address: AddressDict) -> None:
        """Initialize the CounterCommunicationRegister.

        Args:
            modbus_connection (ModbusConnection): The Modbus connection.
            modbus_address (AddressDict): The Modbus address mapping.

        """
        self.modbus_connection = modbus_connection
        self.modbus_address = modbus_address
        input_registers = self.modbus_connection.read_input_registers(self.modbus_address['input'], 3, update=True)
        self.input_register = Register(self.modbus_address['input'], input_registers.value)
        holding_registers = self.modbus_connection.read_holding_registers(self.modbus_address['holding'], 3, update=True)
        self.output_register = Register(self.modbus_address['holding'], holding_registers.value)
        self.control_byte = CounterControlByte(Register(self.modbus_address['holding'], [self.output_register.value[0]]), modbus_connection)
        self.status_byte = CounterStatusByte(Register(self.modbus_address['input'], [self.input_register.value[0]]), modbus_connection)

    @property
    def value(self) -> int:
        """Get the current value of the counter.

        Returns:
            int: The current counter value.

        """
        low_word, high_word = self.modbus_connection.read_input_registers(self.modbus_address['input'] + 1, 2)
        return int(high_word) << 16 | int(low_word)

    @value.setter
    def value(self, value: int) -> None:
        """Set the value of the counter and wait until the module confirms it.

        Args:
            value (int): The value to set (32 bit unsigned).

        Raises:
            ValueError: If the value does not fit into 32 bits.
            TimeoutError: If the module does not confirm the new value.

        """
        if not 0 <= value <= 0xFFFFFFFF:
            raise ValueError('Counter value must be between 0 and 4294967295')
        # A confirmation left over from an earlier set must not be taken for the new one
        if self.control_byte.set_counter:
            self.control_byte.set_counter = False
        self._wait_for_ack(False)
        self.modbus_connection.write_registers(self.modbus_address['holding'] + 1, Words([value & 0xFFFF, value >> 16]))
        self.control_byte.set_counter = True
        try:
            self._wait_for_ack(True)
        finally:
            self.control_byte.set_counter = False
        self.modbus_connection.read_input_registers(self.modbus_address['input'], 3, update=True)

    def _wait_for_ack(self, expected: bool) -> None:
        """Wait until the status bit confirming a set operation has the expected state.

        Args:
            expected (bool): The state to wait for.

        Raises:
            TimeoutError: If the state is not reached in time.

        """
        deadline = time.monotonic() + SET_COUNTER_TIMEOUT
        while self.status_byte.ack_set_counter != expected:
            if time.monotonic() > deadline:
                raise TimeoutError('Timeout waiting for the counter module to confirm the set value')
            time.sleep(0.01)

    def reset(self) -> None:
        """Reset the counter to zero."""
        self.value = 0

    def lock(self) -> None:
        """Lock the counter."""
        self.control_byte.lock = True

    def unlock(self) -> None:
        """Unlock the counter."""
        self.control_byte.lock = False
