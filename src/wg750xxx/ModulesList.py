"""Implementation of Modules."""

from collections.abc import Iterator
from typing import overload

from wg750xxx.modules.IOType import IOType
from wg750xxx.modules.WagoModule import WagoModule


class ModulesList:
    """Collection of WagoModule instances for a Wago 750 hub.

    Provides methods for managing, accessing, and querying modules attached to the hub.
    """

    def __init__(self) -> None:
        """Initialize the Modules collection."""
        self._modules: list[WagoModule] = []

    def append_module(self, module: WagoModule) -> None:
        """Append a module to the collection.

        Args:
            module (WagoModule): The module to append.

        """
        self._modules.append(module)

    def reset_modules(self) -> None:
        """Remove all modules from the collection, resetting it to empty."""
        self._modules = []

    def all(self) -> list[WagoModule]:
        """Get a list of all modules in the collection.

        Returns:
            list[WagoModule]: All modules currently in the collection.

        """
        return self._modules

    def get(self, select: IOType | str | None=None) -> list[WagoModule] | WagoModule:
        """Retrieve modules by IOType or string identifier.

        Args:
            select (IOType | str | None): IOType or string alias/module type to filter modules. If None, returns all modules.

        Returns:
            list[WagoModule] | WagoModule: Matching modules, or a single module if only one matches.

        """
        if isinstance(select, IOType):
            modules = [i for i in self._modules if i.spec.io_type == select]
        elif isinstance(select, str):
            modules = [i for i in self._modules if i.spec.module_type == select or select in i.aliases]
        else:
            modules = self._modules
        if len(modules) == 1:
            return modules[0]
        return modules

    def __len__(self) -> int:
        """Get the number of modules in the collection.

        Returns:
            int: The number of modules.

        """
        return len(self._modules)

    @overload
    def __getitem__(self, index: int) -> WagoModule:
        ...

    @overload
    def __getitem__(self, index: slice) -> list[WagoModule]:
        ...

    @overload
    def __getitem__(self, index: str) -> list[WagoModule] | WagoModule:
        ...

    def __getitem__(self, index: slice | int | str) -> list[WagoModule] | WagoModule:
        """Retrieve modules by index, slice, or string alias.

        Args:
            index (int | slice | str): Integer index, slice, or string alias.

        Returns:
            list[WagoModule] | WagoModule: The requested module(s).

        Raises:
            KeyError: If no module is found for a string alias.
            TypeError: If the index is not an int, slice, or str.

        """
        if isinstance(index, slice):
            return self._modules[index]
        if isinstance(index, int):
            return self._modules[index]
        if isinstance(index, str):
            modules = [m for m in self._modules if index in [*m.aliases, m.module_identifier]]
            if not modules:
                raise KeyError(f'No module found with alias {index}')
            return modules[0] if len(modules) == 1 else modules
        raise TypeError('Index must be integer, slice, or string')

    def __iter__(self) -> Iterator[WagoModule]:
        """Iterate over the modules in the collection.

        Returns:
            Iterator[WagoModule]: An iterator over the modules.

        """
        return iter(self._modules)

    def __str__(self) -> str:
        """Get the string representation of the modules collection.

        Returns:
            str: String representation of the modules list.

        """
        return str(self._modules)
