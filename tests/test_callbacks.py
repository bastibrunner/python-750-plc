"""Test the CallbackRegistry class."""

from typing import Any

from src.wg750xxx.modbus2.callbacks import CallbackRegistry


def test_register_and_notify() -> None:
    """Test that a callback is registered and notified with correct arguments."""
    reg = CallbackRegistry()
    called: list[tuple[Any, Any]] = []

    def cb(new: Any, old: Any) -> None:
        called.append((new, old))

    reg.register("key", cb)
    reg.notify("key", 1, 0)
    assert called == [(1, 0)]


def test_multiple_callbacks() -> None:
    """Test that multiple callbacks registered to the same key are all called with correct arguments."""
    reg = CallbackRegistry()
    called: list[tuple[str, Any, Any]] = []
    reg.register("key", lambda n, o: called.append(("a", n, o)))
    reg.register("key", lambda n, o: called.append(("b", n, o)))
    reg.notify("key", 2, 1)
    assert ("a", 2, 1) in called and ("b", 2, 1) in called


def test_clear() -> None:
    """Test that clearing the registry removes all callbacks and none are called after clear."""
    reg = CallbackRegistry()
    called: list[tuple[Any, Any]] = []
    reg.register("key", lambda n, o: called.append((n, o)))
    reg.clear()
    reg.notify("key", 3, 2)
    assert called == []
