"""Modules."""

from .analog import (
    Float16InChannel,
    Float16OutChannel,
    Int16InChannel,
    Int16OutChannel,
    Wg750AnalogIn1Ch,
    Wg750AnalogIn2Ch,
    Wg750AnalogIn4Ch,
    Wg750AnalogIn8Ch,
    Wg750AnalogOut2Ch,
    Wg750AnalogOut4Ch,
)
from .ChannelConfig import ChannelConfig
from .controller import Wg750FeldbuskopplerEthernet
from .counter import Counter32BitChannel, Wg750Counter
from .dali import DaliChannel, Wg750DaliMaster
from .digital import (
    DigitalInChannel,
    DigitalOutChannel,
    EventButtonChannel,
    Wg750DigitalIn,
    Wg750DigitalOut,
)
from .ModuleIdentifier import ModuleIdentifier
from .WagoChannel import WagoChannel
from .WagoChannelType import WagoChannelType
from .WagoModule import WagoModule

__all__ = [
    "ChannelConfig",
    "Counter32BitChannel",
    "DaliChannel",
    "DigitalInChannel",
    "DigitalOutChannel",
    "EventButtonChannel",
    "Float16InChannel",
    "Float16OutChannel",
    "Int16InChannel",
    "Int16OutChannel",
    "ModuleConfig",
    "ModuleIdentifier",
    "WagoChannel",
    "WagoChannelType",
    "WagoModule",
    "Wg750AnalogIn1Ch",
    "Wg750AnalogIn2Ch",
    "Wg750AnalogIn4Ch",
    "Wg750AnalogIn8Ch",
    "Wg750AnalogOut2Ch",
    "Wg750AnalogOut4Ch",
    "Wg750Counter",
    "Wg750DaliMaster",
    "Wg750DigitalIn",
    "Wg750DigitalOut",
    "Wg750FeldbuskopplerEthernet",
]
