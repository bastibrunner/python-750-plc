"""Module for Wago 750 ModuleIdentifier."""

from typing import LiteralString, Self

from .spec import IOType, ModbusChannelSpec


class ModuleIdentifier(int):
    """Class representing a Wago 750 Module Identifier.

    This class extends int to provide additional logic for interpreting and validating Wago module identifiers, including digital/analog type, channel count, and IO configuration.
    """

    def __new__(cls, value: int) -> Self:
        """Create a new module identifier.

        Args:
            value (int): The value of the module identifier (0-65535).

        Returns:
            ModuleIdentifier: The new module identifier instance.

        Raises:
            ValueError: If the value is not between 0 and 65535.

        """
        if not 0 <= value <= 0xFFFF:
            raise ValueError(
                f"Module identifier must be between 0 and 65535, got {value}"
            )
        return super().__new__(cls, value)

    def __init__(self, value: int) -> None:
        """Initialize the module identifier.

        Args:
            value (int): The value of the module identifier (0-65535).

        Raises:
            ValueError: If the value is not between 0 and 65535.

        """
        self._value = value

    def is_digital(self) -> bool:
        """Determine if the module is digital.

        Returns:
            bool: True if the module is digital, False otherwise.

        """
        return bool(self._value & 0x8000)

    def has_input(self) -> bool:
        """Determine if the module has input channels.

        Returns:
            bool: True if the module has input channels, False otherwise.

        Raises:
            ValueError: If the module is not digital.

        """
        if not self.is_digital():
            raise ValueError("Module is not digital")
        return bool(self._value & 0x0001)

    def has_output(self) -> bool:
        """Determine if the module has output channels.

        Returns:
            bool: True if the module has output channels, False otherwise.

        Raises:
            ValueError: If the module is not digital.

        """
        if not self.is_digital():
            raise ValueError("Module is not digital")
        return bool(self._value & 0x0002)

    def channel_count(self) -> int:
        """Get the number of channels in the module.

        Returns:
            int: The number of channels.

        Raises:
            ValueError: If the module is not digital.

        """
        if not self.is_digital():
            raise ValueError("Module is not digital")
        return (self._value & 0x7FFF) >> 8

    def io_type(self) -> IOType:
        """Get the IO type of the module.

        Returns:
            IOType: The IO type (digital/input/output) of the module.

        Raises:
            ValueError: If the module is not digital.

        """
        if not self.is_digital():
            raise ValueError("Module is not digital")
        return IOType(digital=True, input=self.has_input(), output=self.has_output())

    def io_channels(self) -> ModbusChannelSpec:
        """Get the IO channel configuration of the module.

        Returns:
            ModbusChannelSpec: The Modbus channel specification for the module.

        Raises:
            ValueError: If the module is not digital.

        """
        if not self.is_digital():
            raise ValueError("Module is not digital")
        return ModbusChannelSpec(
            coil=self.has_output() * self.channel_count(),
            discrete=self.has_input() * self.channel_count(),
        )

    def __str__(self) -> LiteralString | str:
        """Get a string representation of the module identifier.

        Returns:
            str: A string describing the module identifier (e.g., 'DIO', 'DI', 'DO', or the raw value).

        """
        if self.is_digital():
            return (
                f"D{'I' if self.has_input() else ''}{'O' if self.has_output() else ''}"
            )
        return str(self._value)
