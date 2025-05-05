"""Misc functions for DALI modules.

This module provides utility functions for bit manipulation, value range checking, and DALI response parsing.
"""

from collections.abc import Generator

from wg750xxx.modules.dali.dali_communication import DaliInputMessage


def iterate_bits(byte: int) -> Generator[tuple[bool, int]]:
    """Iterate over the bits of a byte.

    Args:
        byte (int): The byte to iterate over.

    Yields:
        tuple[bool, int]: A tuple of (bit value, bit index) for each bit in the byte.

    """
    for i in range(8):
        yield bool((byte >> i) & 1), i


def get_bit(byte: int, bit_index: int) -> bool:
    """Get the value of a bit in a byte.

    Args:
        byte (int): The byte to check.
        bit_index (int): The index of the bit to retrieve (0-7).

    Returns:
        bool: The value of the specified bit.

    """
    return bool((byte >> bit_index) & 1)


def check_value_range(value: int, min_value: int, max_value: int, name: str) -> None:
    """Check if a value is within a specified range.

    Args:
        value (int): The value to check.
        min_value (int): The minimum allowed value.
        max_value (int): The maximum allowed value.
        name (str): The name of the value (for error messages).

    Raises:
        ValueError: If the value is not within the specified range.

    """
    if not min_value <= value <= max_value:
        raise ValueError(f"{name} must be between {min_value} and {max_value}")


def dali_response_to_channel_list(
    response: DaliInputMessage | None, offset: int = 0
) -> list[int]:
    """Convert a DALI response to a list of channel indices.

    Args:
        response (DaliInputMessage | None): The DALI response message.
        offset (int, optional): The offset to add to each channel index. Defaults to 0.

    Returns:
        list[int]: The list of channel indices indicated by the response.

    """
    channels: list[int] = []
    if response is None:
        return channels
    channels.extend(
        [offset + i for bit, i in iterate_bits(response.dali_response) if bit]
    )
    channels.extend(
        [offset + 8 + i for bit, i in iterate_bits(response.message_3) if bit]
    )
    channels.extend(
        [offset + 16 + i for bit, i in iterate_bits(response.message_2) if bit]
    )
    channels.extend(
        [offset + 24 + i for bit, i in iterate_bits(response.message_1) if bit]
    )
    return channels
