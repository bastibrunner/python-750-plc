"""Test the conversion between words and values."""

import pytest

from wg750xxx.core import INT16, UINT16, UINT32_LOW_FIRST, Codec, get_byte, set_byte


@pytest.mark.parametrize(
    ("codec", "words", "value"),
    [
        (UINT16, [0], 0),
        (UINT16, [0xFFFF], 65535),
        (INT16, [0x7FFF], 32767),
        (INT16, [0x8000], -32768),
        (INT16, [0xFFFF], -1),
        (UINT32_LOW_FIRST, [5, 0], 5),
        (UINT32_LOW_FIRST, [0x5678, 0x1234], 0x12345678),
        (UINT32_LOW_FIRST, [0xFFFF, 0xFFFF], 0xFFFFFFFF),
    ],
)
def test_round_trip(codec: Codec, words: list[int], value: int) -> None:
    """Values survive the conversion in both directions."""
    assert codec.decode(words) == value
    assert codec.encode(value) == words


@pytest.mark.parametrize(
    ("codec", "value"),
    [
        (UINT16, -1),
        (UINT16, 65536),
        (INT16, 32768),
        (INT16, -32769),
        (UINT32_LOW_FIRST, 1 << 32),
    ],
)
def test_value_out_of_range(codec: Codec, value: int) -> None:
    """Values that do not fit are rejected instead of being cut off."""
    with pytest.raises(ValueError):
        codec.encode(value)


def test_wrong_number_of_words() -> None:
    """The number of words has to match."""
    with pytest.raises(ValueError):
        UINT32_LOW_FIRST.decode([1])


def test_bytes() -> None:
    """Changing one byte keeps the other."""
    assert get_byte(0x12AB, high=True) == 0x12
    assert get_byte(0x12AB, high=False) == 0xAB
    assert set_byte(0x12AB, 0xFF, high=True) == 0xFFAB
    assert set_byte(0x12AB, 0, high=False) == 0x1200
    with pytest.raises(ValueError):
        set_byte(0, 256, high=False)
