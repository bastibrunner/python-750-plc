"""Hub: finds the modules, keeps the process image up to date and reports changes."""

import asyncio
from collections.abc import Callable, Sequence
import contextlib
from dataclasses import dataclass
import inspect
import logging
from typing import Any, Protocol, Self

from wg750xxx.HubConfig import HubConfig
from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.ModuleConfig import ModuleConfig

from .button import ButtonInput
from .channel import Channel, DigitalInput
from .client import MAX_BITS, MAX_WORDS, ModbusClient
from .controller import ControllerInfo, read_controller_info
from .counter import Counter
from .dali import DaliModule
from .exceptions import DiscoveryError, ModbusError
from .image import Area, ProcessImage, Slot
from .module import Module, ModuleType, assign_slots

log = logging.getLogger(__name__)

# Seconds to wait for running commands when stopping
STOP_TIMEOUT = 2.0
# Seconds after writing in which outputs may still be read back with their old value;
# up to 15 ms were measured
READBACK_DELAY = 0.1

# Start and length of the blocks with the module identifiers; the first entry is the coupler
_IDENTIFIER_BLOCKS = ((0x2030, 65), (0x2031, 64), (0x2032, 64), (0x2033, 63))
# Registers with the size of the process image in bits
_SIZE_REGISTERS = {Area.HOLDING: 0x1022, Area.INPUT: 0x1023, Area.COIL: 0x1024, Area.DISCRETE: 0x1025}


@dataclass(frozen=True)
class _Layout:
    """Everything the addresses of the channels depend on."""

    identifiers: tuple[int, ...]
    sizes: tuple[int, ...]


class _Listener(Protocol):
    """Something that depends on the process image."""

    slot: Slot

    def refresh(self) -> None:
        """React to a change."""

    async def finish(self) -> None:
        """Complete running commands."""


class Hub:
    """Connection to a controller.

    The hub never writes on its own, only when a channel is written or a DALI module is
    started. Use it as an async context manager or call start() and stop().
    """

    def __init__(self, config: HubConfig) -> None:
        """Create a hub; nothing is sent before start()."""
        if config.update_interval < 1:
            raise ValueError('update_interval must be at least 1 ms')
        self.modules: list[Module] = []
        # In bus order; their lamps are only found and controlled after their start()
        self.dali: list[DaliModule] = []
        # Read by start()
        self.info = ControllerInfo()
        self._config = config
        self._client = ModbusClient(config.host, config.port)
        self._image = ProcessImage({})
        self._listeners: dict[tuple[Area, int], _Listener] = {}
        # Outputs written just now, with the time from which they can be read back
        self._written: dict[tuple[Area, int], tuple[int, float]] = {}
        self._layout: _Layout | None = None
        self._verified_connection = 0
        self._available = False
        self._available_callbacks: dict[object, Callable[[bool], None]] = {}
        self._task: asyncio.Task[None] | None = None
        # Held while the process image is read or written including its update, so that
        # an older answer can not overwrite a newer value
        self._lock = asyncio.Lock()

    @property
    def available(self) -> bool:
        """Whether the last poll succeeded. If not, values are the last known ones."""
        return self._available

    def subscribe_available(self, callback: Callable[[bool], None]) -> Callable[[], None]:
        """Call the function when the connection is lost or restored; returns a function that ends this."""
        if inspect.iscoroutinefunction(callback):
            raise TypeError('Callbacks must be normal functions; use asyncio.create_task inside to start async work')
        key = object()
        self._available_callbacks[key] = callback

        def unsubscribe() -> None:
            self._available_callbacks.pop(key, None)

        return unsubscribe

    @property
    def config(self) -> HubConfig:
        """Configuration with all modules and channels found."""
        modules = [module.config.model_copy(update={'channels': [channel.config for channel in module.channels] or module.config.channels or []}) for module in self.modules]
        return self._config.model_copy(update={'modules': modules}, deep=True)

    @property
    def channels(self) -> list[Channel]:
        """Channels of all modules."""
        return [channel for module in self.modules for channel in module.channels]

    async def __aenter__(self) -> Self:
        """Start the hub."""
        await self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        """Stop the hub."""
        await self.stop()

    async def start(self) -> None:
        """Connect, find the modules, read all values and start polling."""
        if self._task is not None:
            raise RuntimeError('Hub is already running')
        try:
            async with self._lock:
                await self._client.connect()
                self._layout = await self._read_layout()
                self._verified_connection = self._client.connections
                self.info = await read_controller_info(self._client)
                types = self._module_types(self._layout)
                self._image = ProcessImage(dict(zip(Area, self._layout.sizes, strict=True)))
                self._listeners = {}
                self._written = {}
                for area in Area:
                    await self._read_area(area)
                self.modules = self._create_modules(types)
                self.dali = [self._create_dali(module) for module in self.modules if module.type.is_dali]
                listeners: list[_Listener] = [*self.channels, *self.dali]
                self._listeners = {(listener.slot.area, listener.slot.address + i): listener for listener in listeners for i in range(listener.slot.length)}
        except BaseException:
            self.modules = []
            self.dali = []
            await self._client.close()
            raise
        if self._config.update_interval > 100 and any(isinstance(channel, ButtonInput) for channel in self.channels):
            log.warning('Buttons are polled every %d ms only, short presses can be missed; use an update_interval of 100 ms or less', self._config.update_interval)
        self._available = True
        self._task = asyncio.create_task(self._poll(), name='wg750xxx poll')

    async def stop(self) -> None:
        """Complete running commands, stop polling and close the connection."""
        if self._task is not None:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(STOP_TIMEOUT):
                    for listener in set(self._listeners.values()):
                        await listener.finish()
        for dali in self.dali:
            await dali.stop()
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        async with self._lock:
            self._available = False
            for channel in self.channels:
                channel.close()
            await self._client.close()

    async def _poll(self) -> None:
        """Read all areas in a fixed rhythm. Errors never end the task."""
        loop = asyncio.get_running_loop()
        due = loop.time()
        while True:
            due = max(due + self._config.update_interval / 1000, loop.time())
            await asyncio.sleep(due - loop.time())
            try:
                for area in Area:
                    async with self._lock:
                        await self._verify_layout()
                        await self._read_area(area)
            except ModbusError as e:
                self._set_unavailable(e)
            except Exception as e:
                log.exception('Unexpected error while polling')
                self._set_unavailable(e)
            else:
                if not self._available:
                    log.info('Connection to %s restored', self._config.host)
                    self._available = True
                    self._notify_available()

    def _set_unavailable(self, error: Exception) -> None:
        """Remember and log the loss of the connection once."""
        if self._available:
            log.warning('Connection to %s lost: %s', self._config.host, error)
            self._available = False
            for channel in self.channels:
                channel.interrupt()
            self._notify_available()

    def _notify_available(self) -> None:
        """Call all subscribers; a failing one does not affect the others."""
        for callback in list(self._available_callbacks.values()):
            try:
                callback(self._available)
            except Exception:
                log.exception('Callback for the connection to %s failed', self._config.host)

    async def _read_area(self, area: Area) -> None:
        """Read an area and report changes. The lock must be held."""
        if size := self._image.size(area):
            await self._fetch(area, 0, size)

    async def _read(self, slot: Slot) -> list[int]:
        """Read a slot now, without waiting for the next poll."""
        async with self._lock:
            if self._task is None:
                raise RuntimeError('Hub is not running')
            await self._verify_layout()
            await self._fetch(slot.area, slot.address, slot.length)
            return self._image.get(slot)

    async def _write(self, slot: Slot, values: Sequence[int]) -> None:
        """Write a slot and report the change once the controller has confirmed it."""
        async with self._lock:
            if self._task is None:
                raise RuntimeError('Hub is not running')
            await self._verify_layout()
            await self._client.write(slot.area, slot.address, values)
            settled = asyncio.get_running_loop().time() + READBACK_DELAY
            for offset, value in enumerate(values):
                self._written[slot.area, slot.address + offset] = (value, settled)
            self._store(slot.area, slot.address, values)

    async def _fetch(self, area: Area, start: int, length: int) -> None:
        """Read values, except for outputs written just now, which are still read back with their old value."""
        now = asyncio.get_running_loop().time()
        values = list(await self._client.read(area, start, length))
        self._written = {key: entry for key, entry in self._written.items() if entry[1] > now}
        for (written_area, address), (value, _) in self._written.items():
            if written_area is area and start <= address < start + length:
                values[address - start] = value
        self._store(area, start, values)

    def _store(self, area: Area, start: int, values: Sequence[int]) -> None:
        """Update the process image and the affected channels."""
        for address in self._image.update(area, start, values):
            if listener := self._listeners.get((area, address)):
                listener.refresh()

    async def _verify_layout(self) -> None:
        """Make sure after a reconnect that all addresses still belong to the same modules.

        With a changed layout nothing is read or written, as it could switch the wrong output.
        """
        if self._client.connected and self._client.connections == self._verified_connection:
            return
        if await self._read_layout() != self._layout:
            raise DiscoveryError('The modules of the controller have changed; restart the hub')
        self._verified_connection = self._client.connections

    async def _read_layout(self) -> _Layout:
        """Read the module identifiers and the size of the process image."""
        identifiers: list[int] = []
        for start, length in _IDENTIFIER_BLOCKS:
            block = await self._client.read_special(start, length)
            used = block.index(0) if 0 in block else length
            identifiers += block[:used]
            if used < length:
                break
        sizes = []
        for area in Area:
            bits = (await self._client.read_special(_SIZE_REGISTERS[area]))[0]
            sizes.append(bits if area.is_bit else bits // 16)
        return _Layout(tuple(identifiers), tuple(sizes))

    @staticmethod
    def _module_types(layout: _Layout) -> list[ModuleType]:
        """Interpret the identifiers and compare them with the size of the process image."""
        types = [ModuleType.from_identifier(identifier, coupler=index == 0) for index, identifier in enumerate(layout.identifiers)]
        unknown = [f'{module_type.name} at position {index}' for index, module_type in enumerate(types) if not module_type.known]
        if unknown:
            log.warning('Unknown modules: %s', ', '.join(unknown))
        for area, size in zip(Area, layout.sizes, strict=True):
            expected = sum(module_type.sizes.get(area, 0) for module_type in types)
            if expected != size:
                raise DiscoveryError(f'The modules need {expected} {area.value} addresses, but the controller reports {size}. Unknown modules: {', '.join(unknown) or 'none'}')
            if size > (MAX_BITS if area.is_bit else MAX_WORDS):
                raise DiscoveryError(f'{size} {area.value} addresses are not supported')
        return types

    def _create_modules(self, types: list[ModuleType]) -> list[Module]:
        """Create all modules with their channels."""
        configs = self._config.modules
        if len(configs) > len(types):
            log.warning('%d modules are configured, but only %d were found', len(configs), len(types))
        modules = []
        for index, (module_type, slots) in enumerate(zip(types, assign_slots(types), strict=True)):
            if index < len(configs):
                config = configs[index].model_copy(update={'index': _checked_index(configs[index], index)})
                if not module_type.matches(config.type):
                    raise ValueError(f'Module {index} is configured as {config.type}, but the controller reports {module_type.name}')
            else:
                config = ModuleConfig(name=module_type.name, type=module_type.name, index=index, update_interval=self._config.update_interval)
            module = Module(module_type, config, slots)
            module.channels = self._create_channels(module)
            modules.append(module)
        return modules

    def _create_dali(self, module: Module) -> DaliModule:
        """Create a DALI module, whose lamps become channels when they are found."""
        dali = DaliModule(self._image, module.slots[Area.INPUT], module.slots[Area.HOLDING], self._read, self._write, module_id=module.id, configs=module.config.channels or [])
        dali.on_lamps_found = module.channels.extend
        return dali

    def _create_channels(self, module: Module) -> list[Channel]:
        """Create the channels of a module: one for a counter, otherwise one for every bit or word."""
        classes = module.type.channel_classes()
        extra: dict[str, Any] = {}
        if classes.get(Area.INPUT) is Counter:
            slots = [module.slots[Area.INPUT]]
            extra = {'output': module.slots[Area.HOLDING], 'read': self._read}
        else:
            slots = [Slot(area, slot.address + i) for area, slot in module.slots.items() if area in classes for i in range(slot.length)]
        configs = module.config.channels or []
        if slots and len(configs) > len(slots):
            raise ValueError(f'Module {module.index} has {len(slots)} channels, but {len(configs)} are configured')
        channels = []
        for index, slot in enumerate(slots):
            channel_class = classes[slot.area]
            update: dict[str, Any] = {'index': index, 'module_id': module.id}
            if index < len(configs):
                config = configs[index]
                _checked_index(config, index)
                if config.type != channel_class.channel_type:
                    raise ValueError(f'Channel {index} of module {module.index} is configured as {config.type}, but is {channel_class.channel_type}')
                if config.signed and channel_class is not Counter:
                    raise ValueError(f'Channel {index} of module {module.index}: signed is only available for counters')
                if slot.area is Area.DISCRETE and config.device_class == 'event_button':
                    channel_class = ButtonInput
                if config.inverted and not issubclass(channel_class, DigitalInput):
                    raise ValueError(f'Channel {index} of module {module.index}: inverted is only available for digital inputs')
                if not config.double_tap and channel_class is not ButtonInput:
                    raise ValueError(f'Channel {index} of module {module.index}: double_tap is only available for buttons')
            else:
                config = ChannelConfig(type=channel_class.channel_type)
            if 'update_interval' not in config.model_fields_set:
                update['update_interval'] = channel_class.default_update_interval
            update |= {key: value for key, value in channel_class.defaults.items() if getattr(config, key) is None}
            channels.append(channel_class(self._image, slot, config.model_copy(update=update), self._write, **extra))
        return channels


def _checked_index(config: ModuleConfig | ChannelConfig, index: int) -> int:
    """Return the index; an index in the configuration has to match the position."""
    if config.index not in (None, index):
        raise ValueError(f'{config.name} is configured with index {config.index}, but is at position {index}')
    return index
