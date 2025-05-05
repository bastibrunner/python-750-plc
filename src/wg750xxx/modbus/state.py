"""Module for handling Modbus communication and channel types for WAGO 750 series I/O modules."""

from abc import abstractmethod
from collections.abc import Callable, ItemsView
from functools import wraps
import logging
from threading import Thread
import time
from typing import Any, ClassVar, Literal, Optional, Self, cast, get_args

from pymodbus.client import AsyncModbusTcpClient, ModbusTcpClient

from wg750xxx.const import DEFAULT_SCAN_INTERVAL

from .exceptions import ModbusCommunicationError
from .registers import Bits, Words

log = logging.getLogger(__name__)
ModbusChannelType = Literal["coil", "discrete", "input", "holding"]
ModbusBits = list[bool]
AddressDict = dict[ModbusChannelType, int]
ModbusChannelState = int | bool


class ModbusChannelSpec:
    """Class for representing the Modbus channel specification.

    Args:
        spec (Optional[dict[ModbusChannelType, int]]): Dictionary specifying the number of channels for each type.
        **kwargs (int): Channel counts as keyword arguments.

    Attributes:
        _spec (dict[ModbusChannelType, int]): Internal mapping of channel types to counts.

    """

    def __init__(self, spec: dict[ModbusChannelType, int] | None = None, **kwargs: int):
        """Initialize the ModbusChannelSpec.

        Args:
            spec (Optional[dict[ModbusChannelType, int]]): Channel specification dictionary.
            **kwargs (int): Channel counts as keyword arguments.

        """
        # Check if all keys in kwargs are in the ModbusChannelType enum
        if not all(key in get_args(ModbusChannelType) for key in kwargs):
            raise ValueError(f"Invalid channel type: {list(kwargs.keys())}")
        self._spec: dict[ModbusChannelType, int] = (
            spec if spec is not None else cast(dict[ModbusChannelType, int], kwargs)
        )

    def __getitem__(self, key: ModbusChannelType) -> int:
        """Get the number of channels for a specific type.

        Args:
            key (ModbusChannelType): The channel type.

        Returns:
            int: Number of channels for the type.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f"Invalid channel type: {key}")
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
            raise ValueError(f"Invalid channel type: {key}")
        self._spec[key] = value

    def __len__(self) -> int:
        """Get the total number of channels.

        Returns:
            int: Total number of channels.

        """
        return self.channel_count()

    def get(self, key: ModbusChannelType, default: int = 0) -> int:
        """Get the number of channels for a specific type, with a default.

        Args:
            key (ModbusChannelType): The channel type.
            default (int): Default value if not present.

        Returns:
            int: Number of channels for the type.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f"Invalid channel type: {key}")
        return self._spec.get(key, default)

    def __getattr__(self, key: str) -> int:
        """Get the number of channels for a specific type as an attribute.

        Args:
            key (str): The channel type as a string.

        Returns:
            int: Number of channels for the type.

        """
        # Only handle valid ModbusChannelType keys
        if key in get_args(ModbusChannelType):
            return self._spec.get(cast(ModbusChannelType, key), 0)
        # For everything else, raise AttributeError (let Python handle private/internal attributes)
        raise AttributeError(
            f"{self.__class__.__name__!r} object has no attribute {key!r}"
        )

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
        return f"ModbusChannelSpec({self._spec})"

    def __str__(self) -> str:
        """Get the string representation of the ModbusChannelSpec.

        Returns:
            str: String representation.

        """
        return f"ModbusChannelSpec({self._spec})"

    def __contains__(self, key: ModbusChannelType) -> bool:
        """Check if the ModbusChannelSpec contains a specific type.

        Args:
            key (ModbusChannelType): The channel type.

        Returns:
            bool: True if present, False otherwise.

        """
        if key not in get_args(ModbusChannelType):
            raise ValueError(f"Invalid channel type: {key}")
        return key in self._spec

    def channel_count(self, key: ModbusChannelType | None = None) -> int:
        """Get the number of channels for a specific type, or total if key is None.

        Args:
            key (Optional[ModbusChannelType]): The channel type, or None for total.

        Returns:
            int: Number of channels.

        """
        if key is None:
            return sum(self._spec.values())
        if key not in get_args(ModbusChannelType):
            raise ValueError(f"Invalid channel type: {key}")
        return self._spec[key]

    def items(self) -> ItemsView[ModbusChannelType, int]:
        """Get the items of the ModbusChannelSpec.

        Returns:
            ItemsView[ModbusChannelType, int]: Items view of the spec.

        """
        return self._spec.items()


def auto_reconnect(func: Callable, retries: int = 3) -> Callable:
    """Annotate the function to automatically reconnect to the Modbus server."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        for _ in range(retries):
            try:
                return func(*args, **kwargs)
            except BrokenPipeError as e:  # noqa: PERF203
                log.warning(
                    "Failed to execute %s: %s, reconnecting...", func.__name__, e
                )
                args[0].reconnect()
        raise ModbusCommunicationError(
            f"Failed to execute {func.__name__} after {retries} retries"
        )

    return wrapper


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

    def __init__(
        self,
        state_width: ModbusChannelSpec | None = None,
        state: Self | dict[ModbusChannelType, int | Bits | Words] | None = None,
    ) -> None:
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
                if not isinstance(state["coil"], Bits):
                    raise TypeError("coil must be a Bits object")
                if not isinstance(state["discrete"], Bits):
                    raise TypeError("discrete must be a Bits object")
                if not isinstance(state["input"], Words):
                    raise TypeError("input must be a Words object")
                if not isinstance(state["holding"], Words):
                    raise TypeError("holding must be a Words object")

                self.coil = (
                    state["coil"]
                    if isinstance(state["coil"], Bits)
                    else Bits(size=state["coil"])
                )
                self.discrete = (
                    state["discrete"]
                    if isinstance(state["discrete"], Bits)
                    else Bits(size=state["discrete"])
                )
                self.input = (
                    state["input"]
                    if isinstance(state["input"], Words)
                    else Words(size=state["input"])
                )
                self.holding = (
                    state["holding"]
                    if isinstance(state["holding"], Words)
                    else Words(size=state["holding"])
                )
        else:
            raise ValueError("Either state_width or state must be provided")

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

    def copy(self) -> "ModbusState":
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

    def get_changed_addresses(
        self, other: Self, channel_types: Optional[list[ModbusChannelType]] = None
    ) -> dict[ModbusChannelType, set[int]]:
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
            # Get the minimum length to avoid index errors
            min_length = min(len(self_state), len(other_state))

            # Compare values at each address in the range
            for i in range(min_length):
                if self_state[i] != other_state[i]:
                    changed_addresses[key].add(i)

            # If one state is longer than the other, all the additional addresses have changed
            if len(self_state) > min_length:
                changed_addresses[key].update(range(min_length, len(self_state)))
            if len(other_state) > min_length:
                changed_addresses[key].update(range(min_length, len(other_state)))

        return changed_addresses


class ModbusConnection:
    """Class for representing the Modbus connection to a Wago 750 hub.

    Used to update and cache the state of the modules connected to the hub.

    Args:
        modbus_tcp_client (ModbusTcpClient): The Modbus TCP client to use for the connection.
        count_bits_analog_in: The number of bits in the analog input registers.
        count_bits_analog_out: The number of bits in the analog output registers.
        count_bits_digital_in: The number of bits in the digital input registers.
        count_bits_digital_out: The number of bits in the digital output registers.

    Properties:
        state: The state of the Modbus connection.

    """

    def __init__(
        self,
        modbus_tcp_client: ModbusTcpClient,
        bits_in_state: ModbusChannelSpec,
        update_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        """Initialize the ModbusConnection.

        Args:
            modbus_tcp_client (ModbusTcpClient): The Modbus TCP client to use for communication.
            bits_in_state (ModbusChannelSpec): Channel spec for state width.
            update_interval (int): Update interval in milliseconds.

        """
        self.modbus_tcp_client = modbus_tcp_client
        self.bits_in_state: ModbusChannelSpec = bits_in_state
        self.state: ModbusState = ModbusState(
            ModbusChannelSpec(
                input=self.bits_in_state.input // 16,
                holding=self.bits_in_state.holding // 16,
                discrete=self.bits_in_state.discrete,
                coil=self.bits_in_state.coil,
            )
        )
        self._update_thread: Thread | None = None
        self._running = False
        # Default update intervals in seconds for each state type
        self._update_intervals = {
            "input": update_interval,
            "holding": update_interval,
            "discrete": update_interval,
            "coil": update_interval,
        }
        self._last_updates = {
            "input": 0.0,
            "holding": 0.0,
            "discrete": 0.0,
            "coil": 0.0,
        }

        # Channel callback registry: {channel_type: {address: [channels]}}
        self._channel_registry: dict[ModbusChannelType, dict[int, list[Any]]] = {
            "input": {},
            "holding": {},
            "discrete": {},
            "coil": {},
        }

    def reconnect(self) -> None:
        """Reconnect to the Modbus server."""
        if not self.modbus_tcp_client.is_socket_open():
            self.modbus_tcp_client.connect()
        else:
            self.modbus_tcp_client.close()
            self.modbus_tcp_client.connect()

    @auto_reconnect
    def _update_input_state(
        self, address: Optional[int] = None, width: Optional[int] = None
    ) -> None:
        """Update the state of the input registers.

        Args:
            address: The address of the first input register to update. Start address to read from.
            width: The number of input registers to update. Default is the entire input state.

        """
        if address is None:
            address = 0x0000
        if width is None:
            width = (
                self.bits_in_state["input"] // 16 - address
            )  # if no width is provided, read the entire input state starting from the address
        registers = Words(
            self.modbus_tcp_client.read_input_registers(address, count=width).registers
        )
        log.debug(
            "Updating input state from 0x%s - 0x%s with width %d",
            f"{address:04x}",
            f"{address + width:04x}",
            width,
        )
        log.debug("Registers: %s", registers.value_to_hex())
        self.state.input[address : address + width] = registers

    @auto_reconnect
    def _update_holding_state(
        self, address: Optional[int] = None, width: Optional[int] = None
    ) -> None:
        """Update the state of the holding registers.

        Args:
            address: The address of the first holding register to update.
            width: The number of holding registers to update.

        """
        if address is None:
            address = 0x0200
        else:
            address = address + 0x0200
        if width is None:
            width = (self.bits_in_state["holding"] // 16 + 0x0200) - address
        registers = Words(
            self.modbus_tcp_client.read_holding_registers(
                address, count=width
            ).registers
        )
        log.debug(
            "Updating holding state from 0x%s - 0x%s with width %d",
            f"{address:04x}",
            f"{address + width:04x}",
            width,
        )
        log.debug("Registers: %s", registers.value_to_hex())
        self.state.holding[address - 0x0200 : address + width - 0x0200] = registers

    @auto_reconnect
    def _update_discrete_state(
        self, address: Optional[int] = None, width: Optional[int] = None
    ) -> None:
        """Update the state of the discrete inputs.

        Args:
            address: The address of the first discrete input to update.
            width: The number of discrete inputs to update.

        """
        if address is None:
            address = 0x0000
        else:
            address = address + 0x0000
        if width is None:
            width = (self.bits_in_state["discrete"] + 0x0000) - address
        bits = Bits(
            self.modbus_tcp_client.read_discrete_inputs(address, count=width).bits,
            size=width,
        )
        log.debug(
            "Updating discrete state from 0x%s - 0x%s with width %d",
            f"{address:04x}",
            f"{address + width:04x}",
            width,
        )
        log.debug("Bits: %s", bits.value_to_bin())
        self.state.discrete[address : address + width] = bits

    @auto_reconnect
    def _update_coil_state(
        self, address: Optional[int] = None, width: Optional[int] = None
    ) -> None:
        """Update the state of the coils.

        Args:
            address: The address of the first coil to update.
            width: The number of coils to update.

        """
        if address is None:
            address = 0x0200
        else:
            address = address + 0x0200
        if width is None:
            width = (self.bits_in_state["coil"] + 0x0200) - address
        bits = Bits(
            self.modbus_tcp_client.read_coils(address, count=width).bits, size=width
        )
        log.debug(
            "Updating coil state from 0x%s - 0x%s with width %d",
            f"{address:04x}",
            f"{address + width:04x}",
            width,
        )
        log.debug("Bits: %s", bits.value_to_bin())
        self.state.coil[address - 0x0200 : address + width - 0x0200] = bits

    def update_state(
        self,
        states_to_update: list[ModbusChannelType] | ModbusChannelType | None = None,
    ) -> None:
        """Update the state of the ModbusConnection.

        Args:
            states_to_update (Optional[list[ModbusChannelType] | ModbusChannelType]): Channel types to update.

        """
        if states_to_update is None:
            states_to_update = ["coil", "discrete", "input", "holding"]
        if isinstance(states_to_update, str):
            states_to_update = [states_to_update]

        current_state = self.state.copy()
        for modbus_channel_type in states_to_update:
            # Store the current state before updating

            # Update the state
            if modbus_channel_type == "input":
                self._update_input_state()
            elif modbus_channel_type == "holding":
                self._update_holding_state()
            elif modbus_channel_type == "discrete":
                self._update_discrete_state()
            elif modbus_channel_type == "coil":
                self._update_coil_state()

            # Get changed addresses
            changed_addresses = self.state.get_changed_addresses(
                current_state, channel_types=[modbus_channel_type]
            )

            # Notify channels about changes
            self._notify_channels_of_changes(
                modbus_channel_type, changed_addresses[modbus_channel_type]
            )

    def _notify_channels_of_changes(
        self, channel_type: ModbusChannelType, changed_addresses: set[int]
    ) -> None:
        """Notify registered channels about changes in their addresses.

        Args:
            channel_type (ModbusChannelType): The channel type.
            changed_addresses (set[int]): Set of changed addresses.

        """
        for address in changed_addresses:
            if address in self._channel_registry[channel_type]:
                for channel in self._channel_registry[channel_type][address]:
                    # Read the new value and notify the channel
                    if channel_type == "input":
                        value = self.read_input_register(address)
                    elif channel_type == "holding":
                        value = self.read_holding_register(address)
                    elif channel_type == "discrete":
                        value = self.read_discrete_input(address)
                    elif channel_type == "coil":
                        value = self.read_coil(address)
                    else:
                        continue

                    # check if the object has a notify_value_change method
                    if hasattr(channel, "notify_value_change"):
                        channel.notify_value_change(value)

    def _continuous_update(self) -> None:
        """Continuously update the state of the Modbus connection in a separate thread.

        Each state type (input, holding, discrete, coil) is updated according to
        its own interval.
        """
        if not self._running:
            log.info("Starting continuous state update thread")
            self._running = True

        update_counter = dict.fromkeys(self._update_intervals, 0)
        last_log_time = time.time()
        while self._running:
            try:
                current_time = time.time()
                # Check and update each state type based on its interval
                for state_type, interval in self._update_intervals.items():
                    if current_time - self._last_updates[state_type] >= interval / 1000:
                        log.debug("Updating %s state", state_type)
                        update_counter[state_type] += 1
                        self.update_state(cast(ModbusChannelType, state_type))
                        self._last_updates[state_type] = current_time
                if current_time - last_log_time > 30:
                    log.info("Updates in last 30 seconds: %s", str(update_counter))
                    update_counter = dict.fromkeys(self._update_intervals, 0)
                    last_log_time = current_time

                # Sleep for a short time to prevent excessive CPU usage
                # Use the smallest interval as the sleep time, but minimum 0.01 second
                min_interval = min(self._update_intervals.values())
                time.sleep(min(min_interval / 1000, 0.01))

            except Exception as e:  # pylint: disable=broad-exception-caught # noqa: PERF203 BLE001
                # TODO: Dont catch broad exception
                log.error("Error in continuous update thread: %s", e)
                time.sleep(0.5)  # Pause briefly after an error

    def start_continuous_update(
        self,
        interval: int | None = None,
        input_interval: int | None = None,
        holding_interval: int | None = None,
        discrete_interval: int | None = None,
        coil_interval: int | None = None,
    ) -> None:
        """Start the continuous update of the state."""
        self.set_update_interval(
            interval, input_interval, holding_interval, discrete_interval, coil_interval
        )

        if not self._running:
            self._running = True
            self._update_thread = Thread(target=self._continuous_update, daemon=True)
            self._update_thread.start()

    def set_update_interval(
        self,
        interval: int | None = None,
        input_interval: int | None = None,
        holding_interval: int | None = None,
        discrete_interval: int | None = None,
        coil_interval: int | None = None,
    ) -> None:
        """Set the update interval for the continuous update thread.

        Args:
            interval (Optional[int]): Time in milliseconds between updates for all state types.
            input_interval (Optional[int]): Time in milliseconds between input register updates.
            holding_interval (Optional[int]): Time in milliseconds between holding register updates.
            discrete_interval (Optional[int]): Time in milliseconds between discrete input updates.
            coil_interval (Optional[int]): Time in milliseconds between coil updates.

        """
        # Set individual intervals if provided
        if interval is not None:
            # If a general interval is provided, use it for all state types
            for state_type in self._update_intervals:
                self._update_intervals[state_type] = interval
            log.info(
                "Setting update interval for all state types to %s seconds", interval
            )
        if input_interval is not None:
            self._update_intervals["input"] = input_interval
            log.info(
                "Setting input state update interval to %s seconds", input_interval
            )

        if holding_interval is not None:
            self._update_intervals["holding"] = holding_interval
            log.info(
                "Setting holding state update interval to %s seconds",
                holding_interval,
            )

        if discrete_interval is not None:
            self._update_intervals["discrete"] = discrete_interval
            log.info(
                "Setting discrete state update interval to %s seconds",
                discrete_interval,
            )

        if coil_interval is not None:
            self._update_intervals["coil"] = coil_interval
            log.info("Setting coil state update interval to %s seconds", coil_interval)

    def stop_continuous_update(self) -> None:
        """Stop the continuous update thread."""
        if self._update_thread is None or not self._update_thread.is_alive():
            log.warning("No continuous update thread running")
            return

        log.info("Stopping continuous update thread")
        self._running = False
        self._update_thread.join(
            timeout=2 * min(self._update_intervals.values()) / 1000
        )
        if self._update_thread.is_alive():
            log.warning("Continuous update thread did not terminate gracefully")
        self._update_thread = None

    def read_input_register(self, address: int, update: bool = False) -> int:
        """Read a single input register value.

        Args:
            address (int): Register address.
            update (bool): Whether to update state before reading.

        Returns:
            int: Register value.

        """
        if update:
            self._update_input_state(address, 1)

        register_value = self.state["input"][address]
        if isinstance(register_value, (Words, Bits)):
            return register_value.value_to_int()
        return register_value

    def read_input_registers(
        self, address: int, width: int, update: bool = False
    ) -> Words:
        """Read multiple input register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.
            update (bool): Whether to update state before reading.

        Returns:
            Words: Register values.

        """
        if update:
            self._update_input_state(address, width)

        registers = self.state["input"][address : address + width]
        if isinstance(registers, Words):
            return registers
        if isinstance(registers, Bits):
            # Convert to Words if necessary
            return Words([registers.value_to_int()])
        return Words([registers])

    def read_holding_register(self, address: int, update: bool = False) -> int:
        """Read a single holding register value.

        Args:
            address (int): Register address.
            update (bool): Whether to update state before reading.

        Returns:
            int: Register value.

        """
        if update:
            self._update_holding_state(address, 1)

        register_value = self.state["holding"][address]
        if isinstance(register_value, (Words, Bits)):
            return register_value.value_to_int()
        return register_value

    def read_holding_registers(
        self, address: int, width: int, update: bool = False
    ) -> Words:
        """Read multiple holding register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.
            update (bool): Whether to update state before reading.

        Returns:
            Words: Register values.

        """
        if update:
            self._update_holding_state(address, width)

        registers = self.state.holding[address : address + width]
        if isinstance(registers, Words):
            return registers
        if isinstance(registers, Bits):
            # Convert to Words if necessary
            return Words([registers.value_to_int()])
        return Words([registers])

    def read_discrete_input(self, address: int, update: bool = False) -> bool:
        """Read a single discrete input value.

        Args:
            address (int): Input address.
            update (bool): Whether to update state before reading.

        Returns:
            bool: Input value.

        """
        if update:
            self._update_discrete_state(address, 1)

        input_value = self.state.discrete[address]
        if isinstance(input_value, Bits):
            return bool(input_value.value_to_int())
        return bool(input_value)

    def read_discrete_inputs(
        self, address: int, width: int, update: bool = False
    ) -> Bits:
        """Read multiple discrete input values.

        Args:
            address (int): Start address.
            width (int): Number of inputs to read.
            update (bool): Whether to update state before reading.

        Returns:
            Bits: Input values.

        """
        if update:
            log.debug("Updating discrete state from modbus")
            self._update_discrete_state(address, width)
        value = Bits(self.state.discrete[address : address + width])
        log.debug(
            "Reading discrete inputs from 0x%s - 0x%s Value: %s",
            f"{address:04x}",
            f"{address + width:04x}",
            value.value_to_bin(),
        )
        return value

    def read_coil(self, address: int, update: bool = False) -> bool:
        """Read a single coil value.

        Args:
            address (int): Coil address.
            update (bool): Whether to update state before reading.

        Returns:
            bool: Coil value.

        """
        if update:
            self._update_coil_state(address, 1)

        coil_value = self.state["coil"][address]
        if isinstance(coil_value, Bits):
            return bool(coil_value.value_to_int())
        return bool(coil_value)

    def read_coils(self, address: int, width: int, update: bool = False) -> Bits:
        """Read multiple coil values.

        Args:
            address (int): Start address.
            width (int): Number of coils to read.
            update (bool): Whether to update state before reading.

        Returns:
            Bits: Coil values.

        """
        if update:
            self._update_coil_state(address, width)
        value = Bits(self.state.coil[address : address + width])
        log.debug(
            "Reading coils from 0x%s - 0x%s Value: %s",
            f"{address:04x}",
            f"{address + width:04x}",
            value.value_to_bin(),
        )
        return value

    @auto_reconnect
    def write_coil(self, address: int, value: bool) -> None:
        """Write a single coil value.

        Args:
            address (int): Coil address.
            value (bool): Value to write.

        """
        log.debug("Writing coil 0x%s Value: %s", f"{address:04x}", value)
        self.modbus_tcp_client.write_coil(address, value)
        self._update_coil_state()

    @auto_reconnect
    def write_coils(self, address: int, bits: Bits) -> None:
        """Write multiple coil values.

        Args:
            address (int): Start address.
            bits (Bits): Values to write.

        """
        log.debug(
            "Writing coils from 0x%s - 0x%s Value: %s",
            f"{address:04x}",
            f"{address + len(bits):04x}",
            bits.value_to_bin(),
        )
        self.modbus_tcp_client.write_coils(address, bits.value.tolist())
        self._update_coil_state()

    @auto_reconnect
    def write_register(self, address: int, value: int) -> None:
        """Write a single holding register value.

        Args:
            address (int): Register address.
            value (int): Value to write.

        """
        log.debug(
            "Writing register 0x%s Value: 0x%s (%s)",
            f"{address:04x}",
            f"{value:04x}",
            f"0b{value:016b}",
        )
        self.modbus_tcp_client.write_register(address, value)
        self._update_holding_state()

    @auto_reconnect
    def write_registers(self, address: int, registers: Words) -> None:
        """Write multiple holding register values.

        Args:
            address (int): Start address.
            registers (Words): Values to write.

        """
        log.debug(
            "Writing registers from 0x%s - 0x%s Value: %s (%s)",
            f"{address:04x}",
            f"{address + len(registers):04x}",
            registers.value_to_hex(),
            registers.value_to_bin(),
        )
        self.modbus_tcp_client.write_registers(address, registers.value.tolist())
        self._update_holding_state()

    def register_channel_callback(
        self, modbus_channel: "ModbusChannel", object: object
    ) -> None:
        """Register a callback for a channel.

        Args:
            modbus_channel (ModbusChannel): The channel to register.
            object (object): The object to notify.

        """
        if modbus_channel.channel_type not in self._channel_registry:
            log.warning(
                "Cannot register callback for unsupported channel type: %s",
                modbus_channel.channel_type,
            )
            return

        if (
            modbus_channel.address
            not in self._channel_registry[modbus_channel.channel_type]
        ):
            self._channel_registry[modbus_channel.channel_type][
                modbus_channel.address
            ] = []

        self._channel_registry[modbus_channel.channel_type][
            modbus_channel.address
        ].append(object)

    def unregister_channel_callback(
        self, modbus_channel: "ModbusChannel", object: Any
    ) -> None:
        """Unregister a callback for a channel.

        Args:
            modbus_channel (ModbusChannel): The channel to unregister.
            object (object): The object to remove.

        """
        if (
            modbus_channel.channel_type in self._channel_registry
            and modbus_channel.address
            in self._channel_registry[modbus_channel.channel_type]
        ):
            channel_list = self._channel_registry[modbus_channel.channel_type][
                modbus_channel.address
            ]
            if object in channel_list:
                channel_list.remove(object)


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
            raise ValueError(f"Channel type not set in {self.__class__.__name__}")

    def __repr__(self) -> str:
        """Return a string representation of the ModbusChannel.

        Returns:
            str: String representation.

        """
        return f"{self.__class__.__name__} object with id {hex(id(self))} (address={self.address}, channel_type={self.channel_type})"

    @abstractmethod
    def read(self, update: bool = False) -> int | bool:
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
        if self.channel_type not in ["coil", "holding"]:
            raise TypeError("This channel does not support writing")

        raise NotImplementedError

    def read_lsb(self, update: bool = False) -> int:
        """Read the least significant byte from the channel.

        Args:
            update (bool): Whether to update state before reading.

        Returns:
            int: Least significant byte value.

        """
        raise TypeError(
            "This channel does not support reading the least significant byte"
        )

    def read_msb(self, update: bool = False) -> int:
        """Read the most significant byte from the channel.

        Args:
            update (bool): Whether to update state before reading.

        Returns:
            int: Most significant byte value.

        """
        raise TypeError(
            "This channel does not support reading the most significant byte"
        )

    def write_lsb(self, value: int) -> None:
        """Write the least significant byte to the channel.

        Args:
            value (int): Value to write.

        """
        raise TypeError(
            "This channel does not support reading the most significant byte"
        )

    def write_msb(self, value: int) -> None:
        """Write the most significant byte to the channel.

        Args:
            value (int): Value to write.

        """
        raise TypeError(
            "This channel does not support writing the most significant byte"
        )

    @classmethod
    def create(
        cls,
        modbus_channel_type: ModbusChannelType,
        address: AddressDict,
        modbus_connection: ModbusConnection,
    ) -> Self:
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
                return subclass(
                    address=address.get(modbus_channel_type, 0),
                    modbus_connection=modbus_connection,
                )
        raise ValueError(
            f"Class for type {modbus_channel_type} not found in {cls.__name__}"
        )

    @classmethod
    def create_channels(
        cls,
        count: ModbusChannelSpec,
        address: AddressDict,
        modbus_connection: ModbusConnection,
    ) -> dict[ModbusChannelType, list[Self]]:
        """Create multiple ModbusChannel instances for the given spec and address mapping.

        Args:
            count (ModbusChannelSpec): Channel spec for counts.
            address (AddressDict): Address mapping.
            modbus_connection (ModbusConnection): The Modbus connection instance.

        Returns:
            dict[ModbusChannelType, list[Self]]: Mapping of channel types to lists of channels.

        """
        return {
            module_type: [
                cls.create(
                    module_type,
                    {k: v + i for k, v in address.items()},
                    modbus_connection,
                )
                for i in range(count)
            ]
            for module_type, count in count.items()
        }


class Coil(ModbusChannel):
    """Class for representing a Modbus coil."""

    channel_type: ClassVar[ModbusChannelType] = "coil"

    def read(self, update: bool = False) -> bool:
        """Read the state of the coil."""
        log.debug("Reading coil at address 0x%s", f"{self.address:04x}")
        return self.modbus_connection.read_coil(self.address, update)

    def write(self, value: bool) -> None:
        """Write the state of the coil."""
        log.debug(
            "Writing coil at address 0x%s Value: %s", f"{self.address:04x}", value
        )
        self.modbus_connection.write_coil(self.address, value)


class Discrete(ModbusChannel):
    """Class for representing a Modbus discrete input."""

    channel_type: ClassVar[ModbusChannelType] = "discrete"

    def read(self, update: bool = False) -> bool:
        """Read the state of the discrete input."""
        log.debug("Reading discrete input at address 0x%s", f"{self.address:04x}")
        return self.modbus_connection.read_discrete_input(self.address, update)

    def write(self, value: bool) -> None:
        """Write the state of the discrete input."""
        raise ValueError("Can not write to discrete channel")


class Holding(ModbusChannel):
    """Class for representing a Modbus holding register."""

    channel_type: ClassVar[ModbusChannelType] = "holding"

    def read(self, update: bool = False) -> int:
        """Read the state of the holding register."""
        log.debug("Reading holding register at address 0x%s", f"{self.address:04x}")
        return self.modbus_connection.read_holding_register(self.address, update)

    def read_lsb(self, update: bool = False) -> int:
        """Read the least significant byte of the input register."""
        log.debug(
            "Reading LSB of holding register at address 0x%s", f"{self.address:04x}"
        )
        return (
            int(self.modbus_connection.read_holding_register(self.address, update))
            & 0xFF
        )

    def read_msb(self, update: bool = False) -> int:
        """Read the most significant byte of the input register."""
        log.debug(
            "Reading MSB of holding register at address 0x%s", f"{self.address:04x}"
        )
        return (
            int(self.modbus_connection.read_holding_register(self.address, update))
            & 0xFF00
        ) >> 8

    def write(self, value: int) -> None:
        """Write the state of the holding register."""
        log.debug(
            "Writing holding register at address 0x%s Value: 0x%s(%s)",
            f"{self.address:04x}",
            f"{value:04x}",
            f"0b{value:016b}",
        )
        self.modbus_connection.write_registers(self.address, Words([value]))

    def write_lsb(self, value: int) -> None:
        """Write the least significant byte of the holding register."""
        log.debug(
            "Writing LSB of holding register at address 0x%s Value: 0x%s(%s)",
            f"{self.address:04x}",
            f"{value:02x}",
            f"0b{value:08b}",
        )
        msb = int(self.read_msb(update=True))
        self.modbus_connection.write_registers(
            self.address, Words([(msb << 8) | value])
        )

    def write_msb(self, value: int) -> None:
        """Write the most significant byte of the holding register."""
        lsb = int(self.read_lsb(update=True))
        log.debug(
            "Writing MSB of holding register at address 0x%s Value: 0x%s(%s)",
            f"{self.address:04x}",
            f"{value:02x}",
            f"0b{value:08b}",
        )
        self.modbus_connection.write_registers(
            self.address, Words([(value << 8) | lsb])
        )


class Input(ModbusChannel):
    """Class for representing a Modbus input register."""

    channel_type: ClassVar[ModbusChannelType] = "input"

    def read(self, update: bool = False) -> int:
        """Read the state of the input register."""
        log.debug("Reading input register at address 0x%s", f"{self.address:04x}")
        return self.modbus_connection.read_input_register(self.address, update)

    def write(self, value: int) -> None:
        """Write a value to the input register."""
        log.debug(
            "Writing input register at address 0x%s Value: 0x%s(%s)",
            f"{self.address:04x}",
            f"{value:04x}",
            f"0b{value:016b}",
        )
        raise ValueError("Can not write to input channel")

    def read_lsb(self, update: bool = False) -> int:
        """Read the least significant byte of the input register."""
        log.debug(
            "Reading LSB of input register at address 0x%s", f"{self.address:04x}"
        )
        return (
            int(self.modbus_connection.read_input_register(self.address, update)) & 0xFF
        )

    def read_msb(self, update: bool = False) -> int:
        """Read the most significant byte of the input register."""
        log.debug(
            "Reading MSB of input register at address 0x%s", f"{self.address:04x}"
        )
        return (
            int(self.modbus_connection.read_input_register(self.address, update))
            & 0xFF00
        ) >> 8


class AsyncModbusConnection:
    """Asynchronous Modbus connection for non-blocking operations.

    Args:
        modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
        bits_in_state (ModbusChannelSpec): Channel spec for state width.
        update_interval (int): Update interval in milliseconds.

    Attributes:
        modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
        bits_in_state (ModbusChannelSpec): Channel spec for state width.
        update_interval (int): Update interval in milliseconds.

    """

    def __init__(
        self,
        modbus_tcp_client: AsyncModbusTcpClient,
        bits_in_state: ModbusChannelSpec,
        update_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        """Initialize the AsyncModbusConnection.

        Args:
            modbus_tcp_client (AsyncModbusTcpClient): The async Modbus TCP client.
            bits_in_state (ModbusChannelSpec): Channel spec for state width.
            update_interval (int): Update interval in milliseconds.

        """
        self.modbus_tcp_client = modbus_tcp_client
        self.bits_in_state: ModbusChannelSpec = bits_in_state
        self.state: ModbusState = ModbusState(
            ModbusChannelSpec(
                coil=bits_in_state.get("coil", 0),
                discrete=bits_in_state.get("discrete", 0),
                input=bits_in_state.get("input", 0),
                holding=bits_in_state.get("holding", 0),
            )
        )
        self.update_interval = update_interval
        # Note: Do not implement threading/continuous update logic here

    async def reconnect(self) -> None:
        """Reconnect to the Modbus server asynchronously."""
        if hasattr(self.modbus_tcp_client, 'is_socket_open'):
            is_open = await self.modbus_tcp_client.is_socket_open()
        elif hasattr(self.modbus_tcp_client, 'is_connected'):
            is_open = await self.modbus_tcp_client.is_connected()
        else:
            # Fallback: always reconnect
            is_open = False
        if not is_open:
            await self.modbus_tcp_client.connect()

    async def read_input_registers(self, address: int, width: int) -> Words:
        """Asynchronously read multiple input register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.

        Returns:
            Words: Register values.

        """
        result = await self.modbus_tcp_client.read_input_registers(address, count=width)
        if hasattr(result, "registers"):
            return Words(result.registers)
        raise ModbusCommunicationError("Failed to read input registers")

    async def read_holding_registers(self, address: int, width: int) -> Words:
        """Asynchronously read multiple holding register values.

        Args:
            address (int): Start address.
            width (int): Number of registers to read.

        Returns:
            Words: Register values.

        """
        result = await self.modbus_tcp_client.read_holding_registers(address, count=width)
        if hasattr(result, "registers"):
            return Words(result.registers)
        raise ModbusCommunicationError("Failed to read holding registers")

    async def read_discrete_inputs(self, address: int, width: int) -> Bits:
        """Asynchronously read multiple discrete input values.

        Args:
            address (int): Start address.
            width (int): Number of inputs to read.

        Returns:
            Bits: Input values.

        """
        result = await self.modbus_tcp_client.read_discrete_inputs(address, count=width)
        if hasattr(result, "bits"):
            return Bits(result.bits, size=width)
        raise ModbusCommunicationError("Failed to read discrete inputs")

    async def read_coils(self, address: int, width: int) -> Bits:
        """Asynchronously read multiple coil values.

        Args:
            address (int): Start address.
            width (int): Number of coils to read.

        Returns:
            Bits: Coil values.

        """
        result = await self.modbus_tcp_client.read_coils(address, count=width)
        if hasattr(result, "bits"):
            return Bits(result.bits, size=width)
        raise ModbusCommunicationError("Failed to read coils")

    async def write_coil(self, address: int, value: bool) -> None:
        """Asynchronously write a single coil value.

        Args:
            address (int): Coil address.
            value (bool): Value to write.

        """
        result = await self.modbus_tcp_client.write_coil(address, value)
        if not result.isError():
            return
        raise ModbusCommunicationError("Failed to write coil")

    async def write_coils(self, address: int, bits: Bits) -> None:
        """Asynchronously write multiple coil values.

        Args:
            address (int): Start address.
            bits (Bits): Values to write.

        """
        result = await self.modbus_tcp_client.write_coils(address, bits.value.tolist())
        if not result.isError():
            return
        raise ModbusCommunicationError("Failed to write coils")

    async def write_register(self, address: int, value: int) -> None:
        """Asynchronously write a single holding register value.

        Args:
            address (int): Register address.
            value (int): Value to write.

        """
        result = await self.modbus_tcp_client.write_register(address, value)
        if not result.isError():
            return
        raise ModbusCommunicationError("Failed to write register")

    async def write_registers(self, address: int, registers: Words) -> None:
        """Asynchronously write multiple holding register values.

        Args:
            address (int): Start address.
            registers (Words): Values to write.

        """
        result = await self.modbus_tcp_client.write_registers(address, registers.value.tolist())
        if not result.isError():
            return
        raise ModbusCommunicationError("Failed to write registers")

    async def read_input_register(self, address: int) -> int:
        """Asynchronously read a single input register value.

        Args:
            address (int): Register address.

        Returns:
            int: Register value.

        """
        words = await self.read_input_registers(address, 1)
        return int(words[0])

    async def read_holding_register(self, address: int) -> int:
        """Asynchronously read a single holding register value.

        Args:
            address (int): Register address.

        Returns:
            int: Register value.

        """
        words = await self.read_holding_registers(address, 1)
        return int(words[0])

    async def read_discrete_input(self, address: int) -> bool:
        """Asynchronously read a single discrete input value.

        Args:
            address (int): Input address.

        Returns:
            bool: Input value.

        """
        return (await self.read_discrete_inputs(address, 1))[0]

    async def read_coil(self, address: int) -> bool:
        """Asynchronously read a single coil value.

        Args:
            address (int): Coil address.

        Returns:
            bool: Coil value.

        """
        return (await self.read_coils(address, 1))[0]
