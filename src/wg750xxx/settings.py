"""Settings for the Wago 750."""

from pydantic import BaseModel, Field

from .const import DEFAULT_SCAN_INTERVAL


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

    """

    name: str | None = Field(description="The name of the channel", default=None)
    type: str = Field(description="The type of the channel")
    platform: str | None = Field(
        description="The platform of the channel", default=None
    )
    # mapping: Optional[str] = Field(description='The mapping of the channel', default=None)
    # logic: Optional[list[str]] = Field(description='The logic of the channel', default=None)
    device_class: str | None = Field(
        description="The device class of the channel", default=None
    )
    unit_of_measurement: str | None = Field(
        description="The unit of measurement of the channel", default=None
    )
    icon: str | None = Field(description="The icon of the channel", default=None)
    value_template: str | None = Field(
        description="The value template of the channel", default=None
    )
    index: int | None = Field(description="The index of the channel", default=None)
    module_id: str | None = Field(description="The id of the module", default=None)
    update_interval: int | None = Field(
        description="The update interval of the module in milliseconds",
        default=DEFAULT_SCAN_INTERVAL,
    )

    @property
    def id(self) -> str:
        """Generate a unique id for the channel.

        Returns:
            str: The unique channel ID string.

        """

        return (
            f"{self.module_id}_{self.index}_{str(self.type).replace(' ', '_').lower()}"
        )


class ModuleConfig(BaseModel):
    """Configuration for a connected Wago module.

    Attributes:
        name (str): The name of the module.
        type (str): The type of the module.
        index (Optional[int]): The index/position of the module.
        update_interval (int): The update interval in milliseconds.
        channels (Optional[list[ChannelConfig]]): The channels of the module.

    """

    name: str = Field(description="The name of the module")
    type: str = Field(description="The type of the module")
    index: int | None = Field(
        description="The index/position of the module", default=None
    )
    update_interval: int = Field(
        description="The update interval of the module in milliseconds",
        default=DEFAULT_SCAN_INTERVAL,
    )
    channels: list[ChannelConfig] | None = Field(
        description="The channels of the module", default=None
    )

    @property
    def id(self) -> str:
        """Generate a unique id for the module.

        Returns:
            str: The unique module ID string.

        """

        return f"{self.index}_{str(self.type).replace(' ', '_').lower()}"


class HubConfig(BaseModel):
    """Configuration for the Wago Modbus TCP hub.

    Attributes:
        host (str): The hostname or IP address of the Wago Modbus TCP server.
        port (int): The port of the Wago Modbus TCP server.
        modules (list[ModuleConfig]): The modules of the hub.
        update_interval (int): The global update interval in milliseconds.

    """

    host: str = Field(
        description="The hostname or IP address of the Wago Modbus TCP server"
    )
    port: int = Field(description="The port of the Wago Modbus TCP server", default=502)
    modules: list[ModuleConfig] = Field(
        description="The modules of the hub", default=[]
    )
    update_interval: int = Field(
        description="The global update interval of the hub in milliseconds",
        default=DEFAULT_SCAN_INTERVAL,
    )


class ModbusSettings(BaseModel):
    """Settings for the Modbus server connection.

    Attributes:
        server (str): The hostname or IP address of the Wago Modbus TCP server.
        port (int): The port of the Wago Modbus TCP server.

    """

    server: str = Field(
        description="The hostname or IP address of the Wago Modbus TCP server"
    )
    port: int = Field(description="The port of the Wago Modbus TCP server", default=502)
