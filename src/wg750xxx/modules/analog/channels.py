"""Basic channels for the Wago 750 series."""

from typing import Any, Literal

from wg750xxx.modules.channel import WagoChannel
from wg750xxx.modules.exceptions import WagoModuleError

BytePosition = Literal["MSB", "LSB"]


class Int16In(WagoChannel):
    """16-Bit Analog Input Channel for Wago 750 modules.

    This channel reads signed 16-bit integer values from a Modbus input register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | int }}"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int16In channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Int16 In", *args, **kwargs)

    def read(self) -> int | None:
        """Read the value of the channel from the Modbus input register.

        Returns:
            int | None: The current value, or None if the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            return None
        return self.modbus_channel.read()

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError("Can not write to input channel")


class Int16Out(WagoChannel):
    """16-Bit Analog Output Channel for Wago 750 modules.

    This channel writes signed 16-bit integer values to a Modbus holding register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | int }}"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int16Out channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Int16 Out", *args, **kwargs)

    def write(self, value: Any) -> None:
        """Write a value to the output channel.

        Args:
            value (Any): The value to write to the Modbus channel.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        self.modbus_channel.write(value)

    def read(self) -> int:
        """Read the value of the channel from the Modbus holding register.

        Returns:
            int: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        return self.modbus_channel.read()


class Int8In(WagoChannel):
    """8-Bit Analog Input Channel for Wago 750 modules.

    This channel reads unsigned 8-bit integer values from either the MSB or LSB of a Modbus input register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | int }}"

    def __init__(self, byte_position: BytePosition, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int8In channel.

        Args:
            byte_position (Literal["MSB", "LSB"]): Which byte to read from the register.
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Int8 In", *args, **kwargs)
        self.byte_position = byte_position

    def read(self) -> int:
        """Read the value of the channel from the specified byte of the Modbus input register.

        Returns:
            int: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        return (
            self.modbus_channel.read_lsb()
            if self.byte_position == "LSB"
            else self.modbus_channel.read_msb()
        )

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError("Can not write to input channel")


class Int8Out(WagoChannel):
    """8-Bit Analog Output Channel for Wago 750 modules.

    This channel writes unsigned 8-bit integer values to either the MSB or LSB of a Modbus holding register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | int }}"

    def __init__(self, byte_position: BytePosition, *args: Any, **kwargs: Any) -> None:
        """Initialize the Int8Out channel.

        Args:
            byte_position (Literal["MSB", "LSB"]): Which byte to write to in the register.
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Int8 Out", *args, **kwargs)
        self.byte_position = byte_position

    def write(self, value: int) -> None:
        """Write a value to the output channel.

        Args:
            value (int): The value to write (0-255).

        Raises:
            AssertionError: If the value is not an integer between 0 and 255.
            WagoModuleError: If the Modbus channel is not set.

        """
        assert isinstance(value, int) and 0 <= value <= 255, (
            "Value must be an integer between 0 and 255"
        )
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        if self.byte_position == "LSB":
            self.modbus_channel.write_lsb(value)
        else:
            self.modbus_channel.write_msb(value)

    def read(self) -> int:
        """Read the value of the channel from the specified byte of the Modbus holding register.

        Returns:
            int: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        return (
            self.modbus_channel.read_lsb()
            if self.byte_position == "LSB"
            else self.modbus_channel.read_msb()
        )


class Float16In(WagoChannel):
    """Float16 Analog Input Channel for Wago 750 modules.

    This channel reads 16-bit floating point values from a Modbus input register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | float }}"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Float16In channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Float16 In", *args, **kwargs)

    def read(self) -> float:
        """Read the value of the channel from the Modbus input register.

        Returns:
            float: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        return float(self.modbus_channel.read())

    def write(self, value: Any) -> None:
        """Attempt to write a value to the input channel (not supported).

        Args:
            value (Any): The value to write (ignored).

        Raises:
            WagoModuleError: Always, as writing to input channels is not allowed.

        """
        raise WagoModuleError("Can not write to input channel")


class Float16Out(WagoChannel):
    """Float16 Analog Output Channel for Wago 750 modules.

    This channel writes 16-bit floating point values to a Modbus holding register.
    """

    platform: str = "number"
    device_class: str = "number"
    unit_of_measurement: str = ""
    icon: str = ""
    value_template: str = "{{ value | float }}"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the Float16Out channel.

        Args:
            *args: Positional arguments passed to the base WagoChannel.
            **kwargs: Keyword arguments passed to the base WagoChannel.

        """
        super().__init__("Float16 Out", *args, **kwargs)

    def write(self, value: float) -> None:
        """Write a value to the output channel.

        Args:
            value (float): The value to write to the Modbus channel.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        self.modbus_channel.write(value)

    def read(self) -> float:
        """Read the value of the channel from the Modbus holding register.

        Returns:
            float: The current value.

        Raises:
            WagoModuleError: If the Modbus channel is not set.

        """
        if self.modbus_channel is None:
            raise WagoModuleError(f"Modbus channel not set for {self.name}")
        return float(self.modbus_channel.read())
