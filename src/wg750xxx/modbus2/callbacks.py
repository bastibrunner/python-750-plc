"""Callback registry for Modbus register/address changes."""

from collections.abc import Callable
from typing import Any


class CallbackRegistry:
    """Registry for managing callbacks for Modbus register or address changes."""

    def __init__(self) -> None:
        """Initialize the callback registry.

        Creates an empty dictionary to store callbacks associated with keys.
        """
        self._callbacks: dict[Any, list[Callable[[Any, Any], None]]] = {}

    def register(self, key: Any, callback: Callable[[Any, Any], None]) -> None:
        """Register a callback function for a given key.

        Args:
            key: The key (e.g., register or address) to associate the callback with.
            callback: A function that takes (new, old) values and returns None.

        """
        if key not in self._callbacks:
            self._callbacks[key] = []
        self._callbacks[key].append(callback)

    def notify(self, key: Any, new: Any, old: Any) -> None:
        """Notify all registered callbacks for a given key, passing new and old values.

        Args:
            key: The key whose callbacks should be notified.
            new: The new value to pass to the callbacks.
            old: The old value to pass to the callbacks.

        """
        for cb in self._callbacks.get(key, []):
            cb(new, old)

    def clear(self) -> None:
        """Remove all registered callbacks from the registry."""
        self._callbacks.clear()
