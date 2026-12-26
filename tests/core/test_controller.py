"""Test what is known about the coupler itself."""

from wg750xxx.core import ControllerInfo, Hub

from .simulator import DI4, WagoSimulator
from .test_hub import config


async def test_info() -> None:
    """Texts and the MAC address are decoded."""
    async with WagoSimulator.with_modules(DI4) as plc:
        hub = Hub(config(plc))
        assert hub.info == ControllerInfo()
        async with hub:
            assert hub.info == ControllerInfo(
                series=750,
                item=352,
                description="WAGO 750-352 FC ETHERNET",
                revision=10,
                firmware_version="1.8",
                firmware_date="Nov 22 2016 09:27:10",
                mac_address="00:30:de:12:34:56",
            )


async def test_missing_registers() -> None:
    """Other devices may not have all registers; the hub works nevertheless."""
    async with WagoSimulator.with_modules(DI4) as plc:
        for address in (0x1031, 0x2014, 0x2020, 0x2022):
            del plc.special[address]
        async with Hub(config(plc)) as hub:
            assert hub.info == ControllerInfo(
                series=750, item=352, revision=10, firmware_date="09:27:10"
            )
            assert len(hub.channels) == 4
