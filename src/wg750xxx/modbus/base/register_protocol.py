"""Protocol for Modbus register-like classes (Bits, Bytes, Words, Registers)."""
from typing import Any, Literal, Protocol, TypeVar, runtime_checkable

T = TypeVar('T', bound='RegisterProtocol')
Endianness = Literal['big', 'little']
@runtime_checkable
class RegisterProtocol(Protocol):
    """Protocol for Modbus register-like classes (Bits, Bytes, Words, Registers).

    Defines the common interface for conversion and value access.
    """

    @property
    def value(self) -> Any:
        """The value of the register."""

    @value.setter
    def value(self, v: Any) -> None:
        """Set the value of the register."""

    def to_bits(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Convert the value to a bits object."""

    def to_bytes(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Convert the value to a bytes object."""

    def to_words(self, wordorder: Endianness = 'big', byteorder: Endianness = 'big', bitorder: Endianness = 'big') -> Any:
        """Convert the value to a words object."""

    def to_int(self) -> int:
        """Convert the value to an integer."""

    def to_hex(self) -> str:
        """Convert the value to a hex string."""

    def to_bin(self) -> str:
        """Convert the value to a binary string."""

    def to_string(self) -> str:
        """Convert the value to a string."""

    @classmethod
    def _to_bits(cls, bit_list: list[bool] | None = None) -> Any:
        """Convert a list of bits to a bits object."""
        if bit_list is None:
            bit_list = []
        from src.wg750xxx.modbus.base.Bits import Bits  # absolute import
        return Bits(bit_list)

    @classmethod
    def _to_bytes(cls, byte_list: list[int] | None = None) -> Any:
        """Convert a list of bytes to a bytes object."""
        if byte_list is None:
            byte_list = []
        from src.wg750xxx.modbus.base.Bytes import Bytes  # absolute import
        return Bytes(byte_list)

    @classmethod
    def _to_words(cls, word_list: list[int] | None = None) -> Any:
        """Convert a list of words to a words object."""
        if word_list is None:
            word_list = []
        from src.wg750xxx.modbus.base.Words import Words  # absolute import
        return Words(word_list)
