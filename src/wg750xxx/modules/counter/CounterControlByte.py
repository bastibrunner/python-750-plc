"""Implementation of CounterControlByte."""

from wg750xxx.modbus.constants import Register
from wg750xxx.modbus.ModbusConnection import ModbusConnection

# The control byte is the low byte of the word; bits 6 and 7 have to be 0
VALID_BITS = 0b00111111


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

    def _get(self, bit_index: int) -> bool:
        """Get a bit of the control byte, bit 0 being the least significant."""
        return bool(int(self.register) >> bit_index & 1)

    def _set_and_write(self, bit_index: int, value: bool) -> None:
        """Set a bit in the register and write to Modbus.

        Args:
            bit_index (int): The bit index to set.
            value (bool): The value to set.

        """
        mask = 1 << bit_index
        word = int(self.register)
        word = word | mask if value else word & ~mask
        self.register[0] = word & VALID_BITS
        self.modbus_connection.write_registers(self.register.address, self.register)

    @property
    def set_counter(self) -> bool:
        """Check if the counter is set.

        Returns:
            bool: True if set, False otherwise.

        """
        return self._get(5)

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
        return self._get(4)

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
        return self._get(3)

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
        return self._get(2)

    @set_do1.setter
    def set_do1(self, value: bool) -> None:
        """Set DO1 in the output register.

        Args:
            value (bool): The value to set.

        """
        self._set_and_write(2, value)
