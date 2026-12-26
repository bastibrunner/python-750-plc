"""Process image: the last known state of all inputs and outputs."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum


class Area(Enum):
    """The four areas of the process image."""

    COIL = 'coil'
    DISCRETE = 'discrete'
    INPUT = 'input'
    HOLDING = 'holding'

    @property
    def is_bit(self) -> bool:
        """Whether the area holds bits; the others hold 16 bit words."""
        return self in (Area.COIL, Area.DISCRETE)

    @property
    def is_output(self) -> bool:
        """Whether the area can be written."""
        return self in (Area.COIL, Area.HOLDING)


@dataclass(frozen=True)
class Slot:
    """The part of the process image that belongs to a channel or module."""

    area: Area
    address: int
    length: int = 1

    def __post_init__(self) -> None:
        """Reject slots that cannot exist."""
        if self.address < 0 or self.length < 1:
            raise ValueError(f'Invalid slot: {self}')


class ProcessImage:
    """Last known values of the four areas: bool for bits, int (0-65535) for words.

    The image does no I/O. Until the first update all values are False or 0.
    """

    def __init__(self, sizes: Mapping[Area, int]) -> None:
        """Create an image with the given number of bits or words per area."""
        self._values: dict[Area, list[int]] = {
            area: [False if area.is_bit else 0] * sizes.get(area, 0) for area in Area
        }

    def size(self, area: Area) -> int:
        """Return the number of bits or words of an area."""
        return len(self._values[area])

    def get(self, slot: Slot) -> list[int]:
        """Return a copy of the values of a slot."""
        self._check_range(slot.area, slot.address, slot.length)
        return self._values[slot.area][slot.address:slot.address + slot.length]

    def update(self, area: Area, start: int, values: Sequence[int]) -> dict[int, int]:
        """Store new values and return the previous value of every changed address."""
        self._check_range(area, start, len(values))
        if not area.is_bit and not all(0 <= value <= 0xFFFF for value in values):
            raise ValueError('Words must be between 0 and 65535')
        current = self._values[area]
        changed: dict[int, int] = {}
        for address, value in enumerate(values, start):
            new = bool(value) if area.is_bit else value
            if current[address] != new:
                changed[address] = current[address]
                current[address] = new
        return changed

    def _check_range(self, area: Area, start: int, length: int) -> None:
        """Raise an IndexError unless the range lies within the area."""
        if start < 0 or start + length > self.size(area):
            raise IndexError(f'{area.value} {start}-{start + length - 1} is outside the process image (size {self.size(area)})')
