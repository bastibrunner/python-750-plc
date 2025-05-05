"""Counter channels.

This module defines channel classes for counter modules, including 32-bit counter integration and control methods.
"""

from typing import Any

from wg750xxx.modules.channel import WagoChannel

from .counter_communication import CounterCommunicationRegister


class Counter32Bit(WagoChannel):
    """32-bit counter channel for Wago modules.

    Provides read, write, reset, lock, and unlock operations for a 32-bit counter via a communication register.

    Args:
        communication_register (CounterCommunicationRegister): The communication register for counter operations.
        *args: Additional positional arguments for WagoChannel.
        **kwargs: Additional keyword arguments for WagoChannel.

    """

    platform: str = "number"
    device_class: str = "counter"
    unit_of_measurement: str = ""
    icon: str = "mdi:counter"
    value_template: str = "{{ value | int }}"

    def __init__(
        self,
        communication_register: CounterCommunicationRegister,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Initialize the Counter32Bit channel.

        Args:
            communication_register (CounterCommunicationRegister): The communication register for counter operations.
            *args: Additional positional arguments for WagoChannel.
            **kwargs: Additional keyword arguments for WagoChannel.

        """
        self.communication_register: CounterCommunicationRegister = (
            communication_register
        )
        super().__init__("Counter 32Bit", *args, **kwargs)

    def read(self) -> int:
        """Read the current value of the counter.

        Returns:
            int: The current counter value.

        """
        return self.communication_register.value

    def write(self, value: int) -> None:
        """Write a value to the counter.

        Args:
            value (int): The value to set the counter to.

        """
        self.communication_register.value = value

    def reset(self) -> None:
        """Reset the counter to zero."""
        self.communication_register.reset()

    def lock(self) -> None:
        """Lock the counter to prevent changes."""
        self.communication_register.lock()

    def unlock(self) -> None:
        """Unlock the counter to allow changes."""
        self.communication_register.unlock()
