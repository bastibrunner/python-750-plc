"""Implementation of ControllerInfo."""

from pydantic import BaseModel


class ControllerInfo(BaseModel):
    """Controller information for a Wago 750 device.

    Attributes:
        REVISION (int): Hardware or firmware revision number.
        SERIES (int): Series identifier for the controller.
        ITEM (int): Item or model number of the controller.
        FW_VERS (str): Firmware version string.
        FW_TIMESTAMP (str): Firmware build timestamp.
        FW_INFO (str): Additional firmware information or notes.

    """

    REVISION: int
    SERIES: int
    ITEM: int
    FW_VERS: str
    FW_TIMESTAMP: str
    FW_INFO: str
