"""Implementation of ModbusChannel."""

from abc import abstractmethod
from typing import Any, ClassVar, Literal, Self

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusConnection import ModbusConnection

ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']
AddressDict = dict[ModbusChannelType, int]
ModbusChannelState = int | bool

class ModbusChannel:
    """Base Class for Modbus Channel representation.

    All Modbus Channel types inherit from this class.

    Args:
        address (int): The Modbus address for the channel.
        modbus_connection (ModbusConnection): The Modbus connection instance.

    Attributes:
        address (int): The Modbus address for the channel.
        modbus_connection (ModbusConnection): The Modbus connection instance.
        channel_type (ClassVar[ModbusChannelType | None]): The type of the channel.

    """

    channel_type: ClassVar[ModbusChannelType | None] = None

    def __init__(self, address: int, modbus_connection: ModbusConnection) -> None:
        """Initialize a ModbusChannel instance.

        Args:
            address (int): The Modbus address for the channel.
            modbus_connection (ModbusConnection): The Modbus connection instance.

        """
        self.address = address
        self.modbus_connection = modbus_connection
        self.state: ModbusChannelState | None = None
        if self.channel_type is None:
            raise ValueError(f'Channel type not set in {self.__class__.__name__}')

    def __repr__(self) -> str:
        """Return a string representation of the ModbusChannel.

        Returns:
            str: String representation.

        """
        return f'{self.__class__.__name__} object with id {hex(id(self))} (address={self.address}, channel_type={self.channel_type})'

    @abstractmethod
    def read(self, update: bool=False) -> int | bool:
        """Read the value from the channel.

        Args:
            update (bool): Whether to update state before reading.

        Returns:
            int | bool: Value read from the channel.

        """
        raise NotImplementedError

    @abstractmethod
    def write(self, value: Any) -> None:
        """Write a value to the channel.

        Args:
            value (Any): Value to write.

        """
        if self.channel_type not in ['coil', 'holding']:
            raise TypeError('This channel does not support writing')
        raise NotImplementedError

    def read_lsb(self, update: bool=False) -> int:
        """Read the least significant byte from the channel.

        Args:
            update (bool): Whether to update state before reading.

        Returns:
            int: Least significant byte value.

        """
        raise TypeError('This channel does not support reading the least significant byte')

    def read_msb(self, update: bool=False) -> int:
        """Read the most significant byte from the channel.

        Args:
            update (bool): Whether to update state before reading.

        Returns:
            int: Most significant byte value.

        """
        raise TypeError('This channel does not support reading the most significant byte')

    def write_lsb(self, value: int) -> None:
        """Write the least significant byte to the channel.

        Args:
            value (int): Value to write.

        """
        raise TypeError('This channel does not support reading the most significant byte')

    def write_msb(self, value: int) -> None:
        """Write the most significant byte to the channel.

        Args:
            value (int): Value to write.

        """
        raise TypeError('This channel does not support writing the most significant byte')

    @classmethod
    def create(cls, modbus_channel_type: ModbusChannelType, address: AddressDict, modbus_connection: ModbusConnection) -> Self:
        """Create a ModbusChannel instance for the given type and address.

        Args:
            modbus_channel_type (ModbusChannelType): The channel type.
            address (AddressDict): Address mapping.
            modbus_connection (ModbusConnection): The Modbus connection instance.

        Returns:
            Self: ModbusChannel instance.

        """
        for subclass in cls.__subclasses__():
            if subclass.channel_type == modbus_channel_type:
                return subclass(address=address.get(modbus_channel_type, 0), modbus_connection=modbus_connection)
        raise ValueError(f'Class for type {modbus_channel_type} not found in {cls.__name__}')

    @classmethod
    def create_channels(cls, count: ModbusChannelSpec, address: AddressDict, modbus_connection: ModbusConnection) -> dict[ModbusChannelType, list[Self]]:
        """Create multiple ModbusChannel instances for the given spec and address mapping.

        Args:
            count (ModbusChannelSpec): Channel spec for counts.
            address (AddressDict): Address mapping.
            modbus_connection (ModbusConnection): The Modbus connection instance.

        Returns:
            dict[ModbusChannelType, list[Self]]: Mapping of channel types to lists of channels.

        """
        return {module_type: [cls.create(module_type, {k: v + i for k, v in address.items()}, modbus_connection) for i in range(count)] for module_type, count in count.items()}
