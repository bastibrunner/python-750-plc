"""Implementation of ModbusState."""

from typing import Literal, Optional, Self, get_args

from wg750xxx.modbus.Bits import Bits
from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.Words import Words

ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

class ModbusState:
    """Class for handling the state of a Modbus connection.

    Args:
        state_width (Optional[ModbusChannelSpec]): Channel spec for state width.
        state (Optional[ModbusState | dict]): State to initialize from.

    Attributes:
        coil (Bits): Coil state.
        discrete (Bits): Discrete input state.
        input (Words): Input register state.
        holding (Words): Holding register state.

    """

    def __init__(self, state_width: ModbusChannelSpec | None=None, state: Self | dict[ModbusChannelType, int | Bits | Words] | None=None) -> None:
        """Initialize the ModbusState.

        Args:
            state_width (Optional[ModbusChannelSpec]): Channel spec for state width.
            state (Optional[ModbusState | dict]): State to initialize from.

        """
        if state_width is not None:
            self.coil: Bits = Bits(size=state_width.coil)
            self.discrete: Bits = Bits(size=state_width.discrete)
            self.input: Words = Words(size=state_width.input)
            self.holding: Words = Words(size=state_width.holding)
        elif state is not None:
            if isinstance(state, ModbusState):
                self.coil = state.coil.copy()
                self.discrete = state.discrete.copy()
                self.input = state.input.copy()
                self.holding = state.holding.copy()
            else:
                if not isinstance(state['coil'], Bits):
                    raise TypeError('coil must be a Bits object')
                if not isinstance(state['discrete'], Bits):
                    raise TypeError('discrete must be a Bits object')
                if not isinstance(state['input'], Words):
                    raise TypeError('input must be a Words object')
                if not isinstance(state['holding'], Words):
                    raise TypeError('holding must be a Words object')
                self.coil = state['coil'] if isinstance(state['coil'], Bits) else Bits(size=state['coil'])
                self.discrete = state['discrete'] if isinstance(state['discrete'], Bits) else Bits(size=state['discrete'])
                self.input = state['input'] if isinstance(state['input'], Words) else Words(size=state['input'])
                self.holding = state['holding'] if isinstance(state['holding'], Words) else Words(size=state['holding'])
        else:
            raise ValueError('Either state_width or state must be provided')

    def __getitem__(self, key: ModbusChannelType) -> Words | Bits:
        """Get the state of a specific channel type.

        Args:
            key (ModbusChannelType): The channel type.

        Returns:
            Words | Bits: State for the channel type.

        """
        return getattr(self, key)

    def __setitem__(self, key: ModbusChannelType, value: Words | Bits) -> None:
        """Set the state of a specific channel type.

        Args:
            key (ModbusChannelType): The channel type.
            value (Words | Bits): State to set.

        """
        setattr(self, key, value)

    def __len__(self) -> int:
        """Get the total number of channels in the ModbusState.

        Returns:
            int: Total number of channels.

        """
        return len(self.coil) + len(self.discrete) + len(self.input) + len(self.holding)

    def copy(self) -> 'ModbusState':
        """Create a copy of the ModbusState.

        Returns:
            ModbusState: A new copy of the state.

        """
        new_state = ModbusState.__new__(ModbusState)
        new_state.coil = self.coil.copy()
        new_state.discrete = self.discrete.copy()
        new_state.input = self.input.copy()
        new_state.holding = self.holding.copy()
        return new_state

    def get_changed_addresses(self, other: Self, channel_types: Optional[list[ModbusChannelType]]=None) -> dict[ModbusChannelType, set[int]]:
        """Get the addresses that have changed between the current state and the previous state.

        Args:
            other (ModbusState): The state to compare against.
            channel_types (Optional[list[ModbusChannelType]]): Channel types to check.

        Returns:
            dict[ModbusChannelType, set[int]]: Mapping of channel types to changed addresses.

        """
        changed_addresses: dict[ModbusChannelType, set[int]] = {}
        if channel_types is None:
            channel_types = list(get_args(ModbusChannelType))
        for key in channel_types or []:
            changed_addresses[key] = set()
            self_state = getattr(self, key)
            other_state = getattr(other, key)
            min_length = min(len(self_state), len(other_state))
            for i in range(min_length):
                if self_state[i] != other_state[i]:
                    changed_addresses[key].add(i)
            if len(self_state) > min_length:
                changed_addresses[key].update(range(min_length, len(self_state)))
            if len(other_state) > min_length:
                changed_addresses[key].update(range(min_length, len(other_state)))
        return changed_addresses
