"""Counter communication.

This module defines classes for managing counter control, status, and communication registers for Wago counter modules.
"""

from wg750xxx.modbus.registers import Register, Words
from wg750xxx.modbus.state import AddressDict, ModbusConnection


class CounterControlByte:
    """Control byte for counter operations.

    Provides bitwise access and control for counter operations (set, lock, DO1, DO2) via Modbus.
    """

    def __init__(self, register: Register, modbus_connection: ModbusConnection) -> None:
        """Initialize the CounterControlByte.

        Args:
            register (Register): The register to control.
            modbus_connection (ModbusConnection): The Modbus connection.

        """
        self.register: Register = register
        self.modbus_connection: ModbusConnection = modbus_connection

    def _set_and_write(self, bit_index: int, value: bool) -> None:
        """Set a bit in the register and write to Modbus.

        Args:
            bit_index (int): The bit index to set.
            value (bool): The value to set.

        """
        self.register.bits()[bit_index] = value
        self.modbus_connection.write_registers(self.register.address, self.register)

    @property
    def set_counter(self) -> bool:
        """Check if the counter is set.

        Returns:
            bool: True if set, False otherwise.

        """
        return self.register.bits()[5]

    @set_counter.setter
    def set_counter(self, value: bool) -> None:
        """Set the counter.

        Args:
            value (bool): The value to set.

        """
        self._set_and_write(5, value)

    @property
    def lock(self) -> bool:
        """Check if the counter is locked.

        Returns:
            bool: True if locked, False otherwise.

        """
        return self.register.bits()[4]

    @lock.setter
    def lock(self, value: bool) -> None:
        """Lock or unlock the counter.

        Args:
            value (bool): True to lock, False to unlock.

        """
        self._set_and_write(4, value)

    @property
    def set_do2(self) -> bool:
        """Check if DO2 is set.

        Returns:
            bool: True if set, False otherwise.

        """
        return self.register.bits()[3]

    @set_do2.setter
    def set_do2(self, value: bool) -> None:
        """Set DO2.

        Args:
            value (bool): The value to set.

        """
        self._set_and_write(3, value)

    @property
    def set_do1(self) -> bool:
        """Check if DO1 is set in the output register.

        Returns:
            bool: True if set, False otherwise.

        """
        return self.register.bits()[2]

    @set_do1.setter
    def set_do1(self, value: bool) -> None:
        """Set DO1 in the output register.

        Args:
            value (bool): The value to set.

        """
        self._set_and_write(2, value)


class CounterStatusByte:
    """Status byte for counter operations.

    Provides bitwise access to status flags for counter operations via Modbus.
    """

    def __init__(self, register: Register, modbus_connection: ModbusConnection) -> None:
        """Initialize the CounterStatusByte.

        Args:
            register (Register): The register to read status from.
            modbus_connection (ModbusConnection): The Modbus connection.

        """
        self.register: Register = register
        self.modbus_connection: ModbusConnection = modbus_connection

    def _read(self, bit_index: int) -> bool:
        """Read a bit from the register via Modbus.

        Args:
            bit_index (int): The bit index to read.

        Returns:
            bool: The value of the bit.

        """
        value = self.modbus_connection.read_input_registers(self.register.address, 1)
        if hasattr(value, "bits"):
            return bool(value.bits()[bit_index])
        return False

    @property
    def ack_set_counter(self) -> bool:
        """Check if the counter set operation is acknowledged.

        Returns:
            bool: True if acknowledged, False otherwise.

        """
        return self._read(5)

    @property
    def locked(self) -> bool:
        """Check if the counter is locked.

        Returns:
            bool: True if locked, False otherwise.

        """
        return self._read(4)

    @property
    def current_level_do2(self) -> bool:
        """Check the current level of DO2.

        Returns:
            bool: True if set, False otherwise.

        """
        return self._read(3)

    @property
    def current_level_do1(self) -> bool:
        """Check the current level of DO1.

        Returns:
            bool: True if set, False otherwise.

        """
        return self._read(2)

    @property
    def current_level_ud(self) -> bool:
        """Check the current level of UD.

        Returns:
            bool: True if set, False otherwise.

        """
        return self._read(1)

    @property
    def current_level_clock(self) -> bool:
        """Check the current level of the clock.

        Returns:
            bool: True if set, False otherwise.

        """
        return self._read(0)


class CounterCommunicationRegister:
    """Communication register for counter modules.

    Provides access to input/output registers, control/status bytes, and value manipulation for counters.
    """

    def __init__(
        self, modbus_connection: ModbusConnection, modbus_address: AddressDict
    ) -> None:
        """Initialize the CounterCommunicationRegister.

        Args:
            modbus_connection (ModbusConnection): The Modbus connection.
            modbus_address (AddressDict): The Modbus address mapping.

        """
        self.modbus_connection = modbus_connection
        self.modbus_address = modbus_address

        # Read the input registers
        input_registers = self.modbus_connection.read_input_registers(
            self.modbus_address["input"], 3, update=True
        )
        self.input_register = Register(
            self.modbus_address["input"], input_registers.value
        )

        # Read the output registers
        holding_registers = self.modbus_connection.read_holding_registers(
            self.modbus_address["holding"], 3, update=True
        )
        self.output_register = Register(
            self.modbus_address["holding"], holding_registers.value
        )

        # Create control and status bytes
        self.control_byte = CounterControlByte(
            Register(self.modbus_address["holding"], [self.output_register.value[0]]),
            modbus_connection,
        )
        self.status_byte = CounterStatusByte(
            Register(self.modbus_address["input"], [self.input_register.value[0]]),
            modbus_connection,
        )

    @property
    def value(self) -> int:
        """Get the current value of the counter.

        Returns:
            int: The current counter value.

        """
        register_subset = self.input_register[1:3]
        bytes_instance = register_subset.bytes()
        return bytes_instance.value_to_int()

    @value.setter
    def value(self, value: int) -> None:
        """Set the value of the counter.

        Args:
            value (int): The value to set.

        """
        # Convert value to bytes and create Words object
        value_bytes = value.to_bytes(4, byteorder="little")
        word_values = [
            int.from_bytes(value_bytes[0:2], byteorder="little"),
            int.from_bytes(value_bytes[2:4], byteorder="little"),
        ]
        self.input_register[1:3] = Words(word_values)  # type: ignore[assignment]
        self.control_byte.set_counter = True
        # TODO: we should async wait for the counter to be reset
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
