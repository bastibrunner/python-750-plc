"""Modules on the bus and their place in the process image."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Self

from wg750xxx.modules.ModuleConfig import ModuleConfig

from .channel import (
    AnalogInput,
    AnalogOutput,
    Channel,
    DigitalInput,
    DigitalOutput,
    UnipolarAnalogOutput,
)
from .counter import Counter
from .image import Area, Slot

# Item numbers with the same number of input and output words
_WORDS: dict[tuple[int, int], tuple[int, ...]] = {
    (1, 0): (491,),
    (2, 0): (452, 454, 456, 461, 462, 465, 466, 467, 469, 472, 474, 475, 476, 477, 478, 479, 480, 481, 483, 485, 492),
    (4, 0): (450, 453, 455, 457, 459, 460, 468, 471),
    (8, 0): (451,),
    (0, 2): (550, 552, 554, 556, 560, 562, 563, 585),
    (0, 4): (553, 555, 557, 559),
    (3, 3): (404, 641),
}
WORDS = {item: words for words, items in _WORDS.items() for item in items}

_COUNTER = '404'
_DALI = '641'

# Output modules for 0-10 V, 0-20 mA or 4-20 mA
_UNIPOLAR_OUTPUTS = {'550', '552', '553', '554', '555', '559'}

# Other names that may be used in the configuration; the controller does not report variants
_ALIASES = {_COUNTER: {'404_001', '404_004'}, 'DI': {'400', '401', '405', '406', '410', '411', '412', '427', '438'}}


@dataclass(frozen=True)
class ModuleType:
    """What the controller reports about a module."""

    name: str
    sizes: dict[Area, int]
    known: bool = True

    @classmethod
    def from_identifier(cls, identifier: int, *, coupler: bool = False) -> Self:
        """Interpret the identifier: an item number, or a bit pattern for digital modules."""
        if coupler:
            return cls(str(identifier), {})
        if identifier & 0x8000:
            count = identifier >> 8 & 0x7F
            sizes = {}
            if identifier & 1:
                sizes[Area.DISCRETE] = count
            if identifier & 2:
                sizes[Area.COIL] = count
            name = 'D' + 'I' * bool(identifier & 1) + 'O' * bool(identifier & 2)
            return cls(name, sizes, known=bool(sizes))
        if identifier in WORDS:
            inputs, outputs = WORDS[identifier]
            sizes = {area: size for area, size in ((Area.INPUT, inputs), (Area.HOLDING, outputs)) if size}
            return cls(str(identifier), sizes)
        return cls(str(identifier), {}, known=False)

    def channel_classes(self) -> dict[Area, type[Channel]]:
        """Return the class of the channels for every area the module uses."""
        if self.name == _COUNTER:
            return {Area.INPUT: Counter}
        if self.is_dali:
            return {}
        classes = {
            Area.DISCRETE: DigitalInput,
            Area.COIL: DigitalOutput,
            Area.INPUT: AnalogInput,
            Area.HOLDING: UnipolarAnalogOutput if self.name in _UNIPOLAR_OUTPUTS else AnalogOutput,
        }
        return {area: classes[area] for area in self.sizes}

    @property
    def is_dali(self) -> bool:
        """Whether this is a DALI master."""
        return self.name == _DALI

    def matches(self, configured: str) -> bool:
        """Whether a module type in the configuration fits this module."""
        return configured == self.name or configured in _ALIASES.get(self.name, ())


@dataclass
class Module:
    """A module with its slots and channels."""

    type: ModuleType
    config: ModuleConfig
    slots: dict[Area, Slot]
    channels: list[Channel] = field(default_factory=list)

    @property
    def index(self) -> int:
        """Position on the bus; the coupler is 0."""
        assert self.config.index is not None
        return self.config.index

    @property
    def name(self) -> str:
        """Name from the configuration or the type."""
        return self.config.name

    @property
    def id(self) -> str:
        """Unique id within the hub."""
        return self.config.id


def assign_slots(types: Iterable[ModuleType]) -> list[dict[Area, Slot]]:
    """Assign addresses: in every area the modules follow each other in bus order."""
    position = dict.fromkeys(Area, 0)
    result = []
    for module_type in types:
        slots = {}
        for area, size in module_type.sizes.items():
            slots[area] = Slot(area, position[area], size)
            position[area] += size
        result.append(slots)
    return result
