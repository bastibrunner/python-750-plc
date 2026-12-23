"""Implementation of ChannelConfig."""

from pydantic import BaseModel, Field

from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL


class ChannelConfig(BaseModel):
    """Configuration for a single channel in a Wago module.

    Attributes:
        name (Optional[str]): The name of the channel.
        type (str): The type of the channel.
        platform (Optional[str]): The platform of the channel.
        device_class (Optional[str]): The device class of the channel.
        unit_of_measurement (Optional[str]): The unit of measurement.
        icon (Optional[str]): The icon for the channel.
        value_template (Optional[str]): The value template for the channel.
        index (Optional[int]): The index of the channel.
        module_id (Optional[str]): The ID of the parent module.
        update_interval (Optional[int]): The update interval in milliseconds.
        signed (bool): Show counter readings with a sign, for counters running backwards from 0 (only `wg750xxx.core`).

    """

    name: str | None = Field(description='The name of the channel', default=None)
    type: str = Field(description='The type of the channel')
    platform: str | None = Field(description='The platform of the channel', default=None)
    device_class: str | None = Field(description='The device class of the channel', default=None)
    unit_of_measurement: str | None = Field(description='The unit of measurement of the channel', default=None)
    icon: str | None = Field(description='The icon of the channel', default=None)
    value_template: str | None = Field(description='The value template of the channel', default=None)
    index: int | None = Field(description='The index of the channel', default=None)
    module_id: str | None = Field(description='The id of the module', default=None)
    update_interval: int | None = Field(description='The update interval of the module in milliseconds', default=DEFAULT_SCAN_INTERVAL)
    signed: bool = Field(description='Whether counter readings from 0x80000000 on are negative values', default=False)

    @property
    def id(self) -> str:
        """Generate a unique id for the channel.

        Returns:
            str: The unique channel ID string.

        """
        return f'{self.module_id}_{self.index}_{str(self.type).replace(' ', '_').lower()}'
