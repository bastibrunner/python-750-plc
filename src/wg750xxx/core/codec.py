"""Conversion between 16 bit words of the process image and values."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Codec:
    """Integer stored in one or more words, the least significant word first."""

    words: int
    signed: bool = False

    @property
    def minimum(self) -> int:
        """Smallest value that can be stored."""
        return -(1 << (16 * self.words - 1)) if self.signed else 0

    @property
    def maximum(self) -> int:
        """Largest value that can be stored."""
        return (1 << (16 * self.words - self.signed)) - 1

    def decode(self, words: Sequence[int]) -> int:
        """Convert words to a value."""
        if len(words) != self.words:
            raise ValueError(f'Expected {self.words} words, got {len(words)}')
        value = sum(word << (16 * index) for index, word in enumerate(words))
        return value - (1 << (16 * self.words)) if value > self.maximum else value

    def encode(self, value: int) -> list[int]:
        """Convert a value to words."""
        if not self.minimum <= value <= self.maximum:
            raise ValueError(f'Value must be between {self.minimum} and {self.maximum}, got {value}')
        return [value >> (16 * index) & 0xFFFF for index in range(self.words)]


UINT16 = Codec(words=1)
INT16 = Codec(words=1, signed=True)
UINT32_LOW_FIRST = Codec(words=2)
INT32_LOW_FIRST = Codec(words=2, signed=True)


def get_byte(word: int, *, high: bool) -> int:
    """Return the high or low byte of a word."""
    return word >> 8 & 0xFF if high else word & 0xFF


def set_byte(word: int, value: int, *, high: bool) -> int:
    """Return the word with its high or low byte replaced."""
    if not 0 <= value <= 0xFF:
        raise ValueError(f'Value must be between 0 and 255, got {value}')
    return word & 0x00FF | value << 8 if high else word & 0xFF00 | value
