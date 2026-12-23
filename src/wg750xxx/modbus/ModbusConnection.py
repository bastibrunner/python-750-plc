"""Implementation of ModbusConnection."""

from collections.abc import Callable
from functools import wraps
import logging
from threading import Thread
import time
from typing import TYPE_CHECKING, Any, Literal, Optional, cast

from pymodbus.client import ModbusTcpClient

from wg750xxx.modbus.Bits import Bits
from wg750xxx.modbus.constants import DEFAULT_SCAN_INTERVAL

if TYPE_CHECKING:
    from wg750xxx.modbus.ModbusChannel import ModbusChannel

from wg750xxx.modbus.ModbusChannelSpec import ModbusChannelSpec
from wg750xxx.modbus.ModbusCommunicationError import ModbusCommunicationError
from wg750xxx.modbus.ModbusState import ModbusState
from wg750xxx.modbus.Words import Words

log = logging.getLogger(__name__)
ModbusChannelType = Literal['coil', 'discrete', 'input', 'holding']

def auto_reconnect(func: Callable, retries: int=3) -> Callable:
    """Annotate the function to automatically reconnect to the Modbus server."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        for _ in range(retries):
            try:
                return func(*args, **kwargs)
            except BrokenPipeError as e:  # noqa: PERF203
                log.warning('Failed to execute %s: %s, reconnecting...', func.__name__, e)
                args[0].reconnect()
        raise ModbusCommunicationError(f'Failed to execute {func.__name__} after {retries} retries')
    return wrapper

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

    def __init__(self, modbus_tcp_client: ModbusTcpClient, bits_in_state: ModbusChannelSpec, update_interval: int=DEFAULT_SCAN_INTERVAL) -> None:
        """Initialize the ModbusConnection.

        Args:
            modbus_tcp_client (ModbusTcpClient): The Modbus TCP client to use for communication.
            bits_in_state (ModbusChannelSpec): Channel spec for state width.
            update_interval (int): Update interval in milliseconds.

        """
        self.modbus_tcp_client = modbus_tcp_client
        self.bits_in_state: ModbusChannelSpec = bits_in_state
        self.state: ModbusState = ModbusState(ModbusChannelSpec(input=self.bits_in_state.input // 16, holding=self.bits_in_state.holding // 16, discrete=self.bits_in_state.discrete, coil=self.bits_in_state.coil))
        self._update_thread: Thread | None = None
        self._watchdog_thread: Thread | None = None
        self._running = False
        self._update_intervals = {'input': update_interval, 'holding': update_interval, 'discrete': update_interval, 'coil': update_interval}
        self._last_updates = {'input': 0.0, 'holding': 0.0, 'discrete': 0.0, 'coil': 0.0}
        self._channel_registry: dict[ModbusChannelType, dict[int, list[Any]]] = {'input': {}, 'holding': {}, 'discrete': {}, 'coil': {}}

    def reconnect(self) -> None:
        """Reconnect to the Modbus server."""
        if not self.modbus_tcp_client.is_socket_open():
            self.modbus_tcp_client.connect()
        else:
            self.modbus_tcp_client.close()
            self.modbus_tcp_client.connect()

    @auto_reconnect
    def _update_input_state(self, address: Optional[int]=None, width: Optional[int]=None) -> None:
        """Update the state of the input registers.

        Args:
            address: The address of the first input register to update. Start address to read from.
            width: The number of input registers to update. Default is the entire input state.

        """
        if address is None:
            address = 0
        if width is None:
            width = self.bits_in_state['input'] // 16 - address
        registers = Words(self.modbus_tcp_client.read_input_registers(address, count=width).registers)
        log.debug('Updating input state from 0x%s - 0x%s with width %d', f'{address:04x}', f'{address + width:04x}', width)
        log.debug('Registers: %s', registers.to_hex())
        self.state.input[address:address + width] = registers

    @auto_reconnect
    def _update_holding_state(self, address: Optional[int]=None, width: Optional[int]=None) -> None:
        """Update the state of the holding registers.

        Args:
            address: The address of the first holding register to update.
            width: The number of holding registers to update.

        """
        if address is None:
            address = 512
        else:
            address = address + 512
        if width is None:
            width = self.bits_in_state['holding'] // 16 + 512 - address
        registers = Words(self.modbus_tcp_client.read_holding_registers(address, count=width).registers)
        log.debug('Updating holding state from 0x%s - 0x%s with width %d', f'{address:04x}', f'{address + width:04x}', width)
        log.debug('Registers: %s', registers.to_hex())
        self.state.holding[address - 512:address + width - 512] = registers

    @auto_reconnect
    def _update_discrete_state(self, address: Optional[int]=None, width: Optional[int]=None) -> None:
        """Update the state of the discrete inputs.

        Args:
            address: The address of the first discrete input to update.
            width: The number of discrete inputs to update.

        """
        if address is None:
            address = 0
        else:
            address = address + 0
        if width is None:
            width = self.bits_in_state['discrete'] + 0 - address
        bits = Bits(self.modbus_tcp_client.read_discrete_inputs(address, count=width).bits, size=width)
        log.debug('Updating discrete state from 0x%s - 0x%s with width %d', f'{address:04x}', f'{address + width:04x}', width)
        log.debug('Bits: %s', bits.to_bin())
        self.state.discrete[address:address + width] = bits

    @auto_reconnect
    def _update_coil_state(self, address: Optional[int]=None, width: Optional[int]=None) -> None:
        """Update the state of the coils.

        Args:
            address: The address of the first coil to update.
            width: The number of coils to update.

        """
        if address is None:
            address = 512
        else:
            address = address + 512
        if width is None:
            width = self.bits_in_state['coil'] + 512 - address
        bits = Bits(self.modbus_tcp_client.read_coils(address, count=width).bits, size=width)
        log.debug('Updating coil state from 0x%s - 0x%s with width %d', f'{address:04x}', f'{address + width:04x}', width)
        log.debug('Bits: %s', bits.to_bin())
        self.state.coil[address - 512:address + width - 512] = bits

    def update_state(self, states_to_update: list[ModbusChannelType] | ModbusChannelType | None=None) -> None:
        """Update the state of the ModbusConnection.

        Args:
            states_to_update (Optional[list[ModbusChannelType] | ModbusChannelType]): Channel types to update.

        """
        if states_to_update is None:
            states_to_update = ['coil', 'discrete', 'input', 'holding']
        if isinstance(states_to_update, str):
            states_to_update = [states_to_update]
        current_state = self.state.copy()
        for modbus_channel_type in states_to_update:
            if modbus_channel_type == 'input':
                self._update_input_state()
            elif modbus_channel_type == 'holding':
                self._update_holding_state()
            elif modbus_channel_type == 'discrete':
                self._update_discrete_state()
            elif modbus_channel_type == 'coil':
                self._update_coil_state()
            changed_addresses = self.state.get_changed_addresses(current_state, channel_types=[modbus_channel_type])
            self._notify_channels_of_changes(modbus_channel_type, changed_addresses[modbus_channel_type])
            self._flush_pending_changes(modbus_channel_type)

    def _notify_channels_of_changes(self, channel_type: ModbusChannelType, changed_addresses: set[int]) -> None:
        """Notify registered channels about changes in their addresses.

        Args:
            channel_type (ModbusChannelType): The channel type.
            changed_addresses (set[int]): Set of changed addresses.

        """
        for address in changed_addresses:
            if address in self._channel_registry[channel_type]:
                for channel in self._channel_registry[channel_type][address]:
                    if channel_type == 'input':
                        value = self.read_input_register(address)
                    elif channel_type == 'holding':
                        value = self.read_holding_register(address)
                    elif channel_type == 'discrete':
                        value = self.read_discrete_input(address)
                    elif channel_type == 'coil':
                        value = self.read_coil(address)
                    else:
                        continue
                    if hasattr(channel, 'notify_value_change'):
                        channel.notify_value_change(value)

    def _flush_pending_changes(self, channel_type: ModbusChannelType) -> None:
        """Let registered channels deliver changes held back by their update interval.

        Args:
            channel_type (ModbusChannelType): The channel type.

        """
        for channels in list(self._channel_registry[channel_type].values()):
            for channel in list(channels):
                if hasattr(channel, 'flush_pending_value_change'):
                    channel.flush_pending_value_change()

    def _continuous_update(self) -> None:
        """Continuously update the state of the Modbus connection in a separate thread.

        Each state type (input, holding, discrete, coil) is updated according to
        its own interval.
        """
        if not self._running:
            log.info('Starting continuous state update thread')
            self._running = True
        update_counter = dict.fromkeys(self._update_intervals, 0)
        last_log_time = time.time()
        while self._running:
            current_time = time.time()
            for state_type, interval in self._update_intervals.items():
                if current_time - self._last_updates[state_type] >= interval / 1000:
                    log.debug('Updating %s state', state_type)
                    update_counter[state_type] += 1
                    self.update_state(cast(ModbusChannelType, state_type))
                    self._last_updates[state_type] = current_time
            if current_time - last_log_time > 30:
                log.info('Updates in last 30 seconds: %s', str(update_counter))
                update_counter = dict.fromkeys(self._update_intervals, 0)
                last_log_time = current_time
            min_interval = min(self._update_intervals.values())
            time.sleep(min(min_interval / 1000, 0.01))

    def _watchdog(self) -> None:
        """Watchdog thread to ensure the update thread is running."""
        while self._running:
            if self._update_thread is None or not self._update_thread.is_alive():
                log.warning("Modbus polling thread died, restarting...")
                self._update_thread = Thread(target=self._continuous_update, daemon=True)
                self._update_thread.start()
            time.sleep(5)  # Check every 5 seconds

    def start_continuous_update(self, interval: int | None=None, input_interval: int | None=None, holding_interval: int | None=None, discrete_interval: int | None=None, coil_interval: int | None=None) -> None:
        """Start the continuous update of the state."""
        self.set_update_interval(interval, input_interval, holding_interval, discrete_interval, coil_interval)
        if not self._running or self._update_thread is None or not self._update_thread.is_alive():
            self._running = True
            self._update_thread = Thread(target=self._continuous_update, daemon=True)
            self._update_thread.start()
            if self._watchdog_thread is None or not self._watchdog_thread.is_alive():
                self._watchdog_thread = Thread(target=self._watchdog, daemon=True)
                self._watchdog_thread.start()

    def set_update_interval(self, interval: int | None=None, input_interval: int | None=None, holding_interval: int | None=None, discrete_interval: int | None=None, coil_interval: int | None=None) -> None:
        """Set the update interval for the continuous update thread.

        Args:
            interval (Optional[int]): Time in milliseconds between updates for all state types.
            input_interval (Optional[int]): Time in milliseconds between input register updates.
            holding_interval (Optional[int]): Time in milliseconds between holding register updates.
            discrete_interval (Optional[int]): Time in milliseconds between discrete input updates.
            coil_interval (Optional[int]): Time in milliseconds between coil updates.

        """
        if interval is not None:
            for state_type in self._update_intervals:
                self._update_intervals[state_type] = interval
            log.info('Setting update interval for all state types to %s seconds', interval)
        if input_interval is not None:
            self._update_intervals['input'] = input_interval
            log.info('Setting input state update interval to %s seconds', input_interval)
        if holding_interval is not None:
            self._update_intervals['holding'] = holding_interval
            log.info('Setting holding state update interval to %s seconds', holding_interval)
        if discrete_interval is not None:
            self._update_intervals['discrete'] = discrete_interval
            log.info('Setting discrete state update interval to %s seconds', discrete_interval)
        if coil_interval is not None:
            self._update_intervals['coil'] = coil_interval
            log.info('Setting coil state update interval to %s seconds', coil_interval)

    def stop_continuous_update(self) -> None:
        """Stop the continuous update thread."""
        log.info('Stopping continuous update thread')
        if self._update_thread is not None and self._update_thread.is_alive():
            self._update_thread.join(timeout=10 * min(self._update_intervals.values()) / 1000)
            self._update_thread = None

        if self._watchdog_thread is not None and self._watchdog_thread.is_alive():
            self._watchdog_thread.join(timeout=2)
            self._watchdog_thread = None

        self._running = False
        if self._update_thread is not None and self._update_thread.is_alive():
            log.warning('Continuous update thread did not terminate gracefully')
        if self._watchdog_thread is not None and self._watchdog_thread.is_alive():
            log.warning('Watchdog thread did not terminate gracefully')

    def read_input_register(self, address: int, update: bool=False) -> int:
        """Read a single input register value.

        Args:
            address (int): Register address.
            update (bool): Whether to update state before reading.

        Returns:
            int: Register value.

        """
        if update:
            self._update_input_state(address, 1)
        register_value = self.state['input'][address]
        if isinstance(register_value, (Words, Bits)):
            return register_value.to_int()
        return register_value

    def read_input_registers(self, address: int, width: int, update: bool=False) -> Words:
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
        registers = self.state['input'][address:address + width]
        if isinstance(registers, Words):
            return registers
        if isinstance(registers, Bits):
            return Words([registers.to_int()])
        return Words([registers])

    def read_holding_register(self, address: int, update: bool=False) -> int:
        """Read a single holding register value.

        Args:
            address (int): Register address.
            update (bool): Whether to update state before reading.

        Returns:
            int: Register value.

        """
        if update:
            self._update_holding_state(address, 1)
        register_value = self.state['holding'][address]
        if isinstance(register_value, (Words, Bits)):
            return register_value.to_int()
        return register_value

    def read_holding_registers(self, address: int, width: int, update: bool=False) -> Words:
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
        registers = self.state.holding[address:address + width]
        if isinstance(registers, Words):
            return registers
        if isinstance(registers, Bits):
            return Words([registers.to_int()])
        return Words([registers])

    def read_discrete_input(self, address: int, update: bool=False) -> bool:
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
            return bool(input_value.to_int())
        return bool(input_value)

    def read_discrete_inputs(self, address: int, width: int, update: bool=False) -> Bits:
        """Read multiple discrete input values.

        Args:
            address (int): Start address.
            width (int): Number of inputs to read.
            update (bool): Whether to update state before reading.

        Returns:
            Bits: Input values.

        """
        if update:
            log.debug('Updating discrete state from modbus')
            self._update_discrete_state(address, width)
        value = Bits(self.state.discrete[address:address + width])
        log.debug('Reading discrete inputs from 0x%s - 0x%s Value: %s', f'{address:04x}', f'{address + width:04x}', value.to_bin())
        return value

    def read_coil(self, address: int, update: bool=False) -> bool:
        """Read a single coil value.

        Args:
            address (int): Coil address.
            update (bool): Whether to update state before reading.

        Returns:
            bool: Coil value.

        """
        if update:
            self._update_coil_state(address, 1)
        coil_value = self.state['coil'][address]
        if isinstance(coil_value, Bits):
            return bool(coil_value.to_int())
        return bool(coil_value)

    def read_coils(self, address: int, width: int, update: bool=False) -> Bits:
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
        value = Bits(self.state.coil[address:address + width])
        log.debug('Reading coils from 0x%s - 0x%s Value: %s', f'{address:04x}', f'{address + width:04x}', value.to_bin())
        return value

    @auto_reconnect
    def write_coil(self, address: int, value: bool) -> None:
        """Write a single coil value.

        Args:
            address (int): Coil address.
            value (bool): Value to write.

        """
        log.debug('Writing coil 0x%s Value: %s', f'{address:04x}', value)
        self.modbus_tcp_client.write_coil(address, value)
        self._update_coil_state()

    @auto_reconnect
    def write_coils(self, address: int, bits: Bits) -> None:
        """Write multiple coil values.

        Args:
            address (int): Start address.
            bits (Bits): Values to write.

        """
        log.debug('Writing coils from 0x%s - 0x%s Value: %s', f'{address:04x}', f'{address + len(bits):04x}', bits.to_bin())
        self.modbus_tcp_client.write_coils(address, bits.value.tolist())
        self._update_coil_state()

    @auto_reconnect
    def write_register(self, address: int, value: int) -> None:
        """Write a single holding register value.

        Args:
            address (int): Register address.
            value (int): Value to write.

        """
        log.debug('Writing register 0x%s Value: 0x%s (%s)', f'{address:04x}', f'{value:04x}', f'0b{value:016b}')
        self.modbus_tcp_client.write_register(address, value)
        self._update_holding_state()

    @auto_reconnect
    def write_registers(self, address: int, registers: Words) -> None:
        """Write multiple holding register values.

        Args:
            address (int): Start address.
            registers (Words): Values to write.

        """
        log.debug('Writing registers from 0x%s - 0x%s Value: %s (%s)', f'{address:04x}', f'{address + len(registers):04x}', registers.to_hex(), registers.to_bin())
        self.modbus_tcp_client.write_registers(address, registers.value.tolist())
        self._update_holding_state()

    def register_channel_callback(self, modbus_channel: 'ModbusChannel', object: object) -> None:
        """Register a callback for a channel.

        Args:
            modbus_channel (ModbusChannel): The channel to register.
            object (object): The object to notify.

        """
        if modbus_channel.channel_type not in self._channel_registry:
            log.warning('Cannot register callback for unsupported channel type: %s', modbus_channel.channel_type)
            return
        if modbus_channel.address not in self._channel_registry[modbus_channel.channel_type]:
            self._channel_registry[modbus_channel.channel_type][modbus_channel.address] = []
        self._channel_registry[modbus_channel.channel_type][modbus_channel.address].append(object)

    def unregister_channel_callback(self, modbus_channel: 'ModbusChannel', object: Any) -> None:
        """Unregister a callback for a channel.

        Args:
            modbus_channel (ModbusChannel): The channel to unregister.
            object (object): The object to remove.

        """
        if modbus_channel.channel_type in self._channel_registry and modbus_channel.address in self._channel_registry[modbus_channel.channel_type]:
            channel_list = self._channel_registry[modbus_channel.channel_type][modbus_channel.address]
            if object in channel_list:
                channel_list.remove(object)
