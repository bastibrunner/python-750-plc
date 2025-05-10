"""Implementation of ModbusSettings."""

from pydantic import BaseModel, Field


class ModbusSettings(BaseModel):
    """Settings for the Modbus server connection.

    Attributes:
        server (str): The hostname or IP address of the Wago Modbus TCP server.
        port (int): The port of the Wago Modbus TCP server.

    """

    server: str = Field(description='The hostname or IP address of the Wago Modbus TCP server')
    port: int = Field(description='The port of the Wago Modbus TCP server', default=502)
