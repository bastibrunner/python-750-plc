"""Test the process image."""

import pytest

from wg750xxx.core import Area, ProcessImage, Slot


@pytest.fixture
def image() -> ProcessImage:
    """Create a small process image."""
    return ProcessImage({Area.COIL: 4, Area.INPUT: 3})


def test_initial_state(image: ProcessImage) -> None:
    """Values are False or 0; areas without a size are empty."""
    assert image.get(Slot(Area.COIL, 0, 4)) == [False] * 4
    assert image.get(Slot(Area.INPUT, 0, 3)) == [0, 0, 0]
    assert image.size(Area.HOLDING) == 0


def test_update_returns_previous_values(image: ProcessImage) -> None:
    """Only changed addresses are reported."""
    assert image.update(Area.INPUT, 1, [7, 0]) == {1: 0}
    assert image.update(Area.INPUT, 0, [5, 8, 0]) == {0: 0, 1: 7}
    assert image.update(Area.INPUT, 0, [5, 8, 0]) == {}
    assert image.get(Slot(Area.INPUT, 0, 2)) == [5, 8]


def test_bits_are_stored_as_bool(image: ProcessImage) -> None:
    """Any truthy value is a set bit."""
    assert image.update(Area.COIL, 1, [1]) == {1: False}
    assert image.get(Slot(Area.COIL, 1)) == [True]
    assert image.get(Slot(Area.COIL, 1))[0] is True


def test_get_returns_a_copy(image: ProcessImage) -> None:
    """Changing the result does not change the image."""
    image.get(Slot(Area.INPUT, 0, 3))[0] = 9
    assert image.get(Slot(Area.INPUT, 0)) == [0]


@pytest.mark.parametrize(("start", "count"), [(2, 2), (3, 1), (-1, 1)])
def test_out_of_range(image: ProcessImage, start: int, count: int) -> None:
    """Updates never grow the image."""
    with pytest.raises(IndexError):
        image.update(Area.INPUT, start, [1] * count)
    assert image.get(Slot(Area.INPUT, 0, 3)) == [0, 0, 0]


def test_invalid_values(image: ProcessImage) -> None:
    """A word has 16 bits; an invalid update changes nothing."""
    with pytest.raises(ValueError):
        image.update(Area.INPUT, 0, [1, 65536])
    assert image.get(Slot(Area.INPUT, 0)) == [0]
    with pytest.raises(IndexError):
        image.get(Slot(Area.INPUT, 2, 2))
    with pytest.raises(ValueError):
        Slot(Area.INPUT, -1)
