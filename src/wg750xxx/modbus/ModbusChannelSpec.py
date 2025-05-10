"""Implementation of ModbusChannelSpec."""

from collections.abc import ItemsView
from typing import Literal, cast, get_args

ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class ModbusChannelSpec:
    """Class for representing the Modbus channel specification.

    Args:
        spec (Optional[dict[ModbusChannelType, int]]): Dictionary specifying the number of channels for each type.
        **kwargs (int): Channel counts as keyword arguments.

    Attributes:
        _spec (dict[ModbusChannelType, int]): Internal mapping of channel types to counts.

    """

    def __init__(self, spec: dict[ModbusChannelType, int] | None=None, **kwargs: int):
        """Initialize the ModbusChannelSpec.

        Args:
            spec (Optional[dict[ModbusChannelType, int]]): Channel specification dictionary.
            **kwargs (int): Channel counts as keyword arguments.

        """
        if not all(key in get_args(ModbusChannelType) for key in kwargs):
            raise ValueError(f'Invalid channel type: {list(kwargs.keys())}')
        self._spec: dict[ModbusChannelType, int] = spec if spec is not None else cast(dict[ModbusChannelType, int], kwargs)

    def __getitem__(self, key: ModbusChannelType) -> int:
        """Get the number of channels for a specific type.

        Args:
            key (ModbusChannelType): The channel type.

        Returns:
            int: Number of channels for the type.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f'Invalid channel type: {key}')
        if key not in self._spec:
            return 0
        return self._spec[key]

    def __setitem__(self, key: ModbusChannelType, value: int) -> None:
        """Set the number of channels for a specific type.

        Args:
            key (ModbusChannelType): The channel type.
            value (int): Number of channels.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f'Invalid channel type: {key}')
        self._spec[key] = value

    def __len__(self) -> int:
        """Get the total number of channels.

        Returns:
            int: Total number of channels.

        """
        return self.channel_count()

    def get(self, key: ModbusChannelType, default: int=0) -> int:
        """Get the number of channels for a specific type, with a default.

        Args:
            key (ModbusChannelType): The channel type.
            default (int): Default value if not present.

        Returns:
            int: Number of channels for the type.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f'Invalid channel type: {key}')
        return self._spec.get(key, default)

    def __getattr__(self, key: str) -> int:
        """Get the number of channels for a specific type as an attribute.

        Args:
            key (str): The channel type as a string.

        Returns:
            int: Number of channels for the type.

        """
        if key in get_args(ModbusChannelType):
            return self._spec.get(cast(ModbusChannelType, key), 0)
        raise AttributeError(f'{self.__class__.__name__!r} object has no attribute {key!r}')

    def __setattr__(self, key: str, value: int) -> None:
        """Set the number of channels for a specific type as an attribute.

        Args:
            key (str): The channel type as a string.
            value (int): Number of channels.

        """
        if key in get_args(ModbusChannelType):
            self._spec[cast(ModbusChannelType, key)] = value
        else:
            super().__setattr__(key, value)

    def __delattr__(self, key: str) -> None:
        """Delete the number of channels for a specific type as an attribute.

        Args:
            key (str): The channel type as a string.

        """
        if key in get_args(ModbusChannelType):
            del self._spec[cast(ModbusChannelType, key)]
        else:
            super().__delattr__(key)

    def __repr__(self) -> str:
        """Get the string representation of the ModbusChannelSpec.

        Returns:
            str: String representation.

        """
        return f'ModbusChannelSpec({self._spec})'

    def __str__(self) -> str:
        """Get the string representation of the ModbusChannelSpec.

        Returns:
            str: String representation.

        """
        return f'ModbusChannelSpec({self._spec})'

    def __contains__(self, key: ModbusChannelType) -> bool:
        """Check if the ModbusChannelSpec contains a specific type.

        Args:
            key (ModbusChannelType): The channel type.

        Returns:
            bool: True if present, False otherwise.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f'Invalid channel type: {key}')
        return key in self._spec

    def channel_count(self, key: ModbusChannelType | None=None) -> int:
        """Get the number of channels for a specific type, or total if key is None.

        Args:
            key (Optional[ModbusChannelType]): The channel type, or None for total.

        Returns:
            int: Number of channels.

        """
        if key is None:
            return sum(self._spec.values())
        if key not in get_args(ModbusChannelType):
            raise ValueError(f'Invalid channel type: {key}')
        return self._spec[key]

    def items(self) -> ItemsView[ModbusChannelType, int]:
        """Get the items of the ModbusChannelSpec.

        Returns:
            ItemsView[ModbusChannelType, int]: Items view of the spec.

        """
        return self._spec.items()
