"""Implementation of ModuleConfig."""

from pydantic import BaseModel, Field

from wg750xxx.modules.ChannelConfig import ChannelConfig
from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL


class ModuleConfig(BaseModel):
    """Configuration for a connected Wago module.

    Attributes:
        name (str): The name of the module.
        type (str): The type of the module.
        index (Optional[int]): The index/position of the module.
        update_interval (int): The update interval in milliseconds.
        channels (Optional[list[ChannelConfig]]): The channels of the module.

    """

    name: str = Field(description='The name of the module')
    type: str = Field(description='The type of the module')
    index: int | None = Field(description='The index/position of the module', default=None)
    update_interval: int = Field(description='The update interval of the module in milliseconds', default=DEFAULT_SCAN_INTERVAL)
    channels: list[ChannelConfig] | None = Field(description='The channels of the module', default=None)

    @property
    def id(self) -> str:
        """Generate a unique id for the module.

        Returns:
            str: The unique module ID string.

        """
        return f'{self.index}_{str(self.type).replace(' ', '_').lower()}'
