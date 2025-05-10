"""Implementation of MockModbusPDU."""

from pymodbus.pdu import ModbusPDU


class MockModbusPDU(ModbusPDU):
    """Concrete implementation of ModbusPDU for testing."""

    def encode(self) -> bytes:
        """Encode the data."""
        return b""

    def decode(self, data: bytes) -> None:
        """Decode the data."""
