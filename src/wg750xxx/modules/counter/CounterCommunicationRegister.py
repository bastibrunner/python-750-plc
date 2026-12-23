"""Implementation of CounterCommunicationRegister."""

from wg750xxx.modbus.constants import Register
from wg750xxx.modbus.ModbusConnection import ModbusConnection
from wg750xxx.modbus.types import AddressDict
from wg750xxx.modbus.Words import Words
from wg750xxx.modules.counter.CounterControlByte import CounterControlByte
from wg750xxx.modules.counter.CounterStatusByte import CounterStatusByte


class CounterCommunicationRegister:
    """Communication register for counter modules.

    Provides access to input/output registers, control/status bytes, and value manipulation for counters.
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
        register_subset = self.input_register[1:3]
        bytes_instance = register_subset.to_bytes()
        return bytes_instance.to_int(byteorder='big')

    @value.setter
    def value(self, value: int) -> None:
        """Set the value of the counter.

        Args:
            value (int): The value to set.

        """
        value_bytes = value.to_bytes(4, byteorder='little')
        word_values = [int.from_bytes(value_bytes[0:2], byteorder='little'), int.from_bytes(value_bytes[2:4], byteorder='little')]
        self.input_register[1:3] = Words(word_values)
        self.control_byte.set_counter = True
        if self.status_byte.ack_set_counter:
            self.control_byte.set_counter = False

    def reset(self) -> None:
        """Reset the counter to zero."""
        self.value = 0

    def lock(self) -> None:
        """Lock the counter."""
        self.control_byte.lock = True

    def unlock(self) -> None:
        """Unlock the counter."""
        self.control_byte.lock = False
