"""Implementation of CounterStatusByte."""

from wg750xxx.modbus.constants import Register
from wg750xxx.modbus.ModbusConnection import ModbusConnection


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
        if hasattr(value, 'bits'):
            return bool(value.to_bits()[bit_index])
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
