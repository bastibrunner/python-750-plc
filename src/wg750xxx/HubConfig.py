"""Implementation of HubConfig."""

from pydantic import BaseModel, Field

from wg750xxx.modules.constants import DEFAULT_SCAN_INTERVAL
from wg750xxx.modules.ModuleConfig import ModuleConfig


class HubConfig(BaseModel):
    """Configuration for the Wago Modbus TCP hub.

    Attributes:
        host (str): The hostname or IP address of the Wago Modbus TCP server.
        port (int): The port of the Wago Modbus TCP server.
        modules (list[ModuleConfig]): The modules of the hub.
        update_interval (int): The global update interval in milliseconds.

    """

    host: str = Field(description='The hostname or IP address of the Wago Modbus TCP server')
    port: int = Field(description='The port of the Wago Modbus TCP server', default=502)
    modules: list[ModuleConfig] = Field(description='The modules of the hub', default=[])
    update_interval: int = Field(description='The global update interval of the hub in milliseconds', default=DEFAULT_SCAN_INTERVAL)
