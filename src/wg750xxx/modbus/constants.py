"""Constants used in the modbus package."""
from wg750xxx.modbus.Register import Register

test_constants = [
    Register(8192, [0]),
    Register(8193, [65535]),
    Register(8194, [4660]),
    Register(8195, [43690]),
    Register(8196, [21845]),
    Register(8197, [32767]),
    Register(8198, [32768]),
    Register(8199, [16383]),
    Register(8200, [16384])
    ]

DEFAULT_SCAN_INTERVAL = 1000 # milliseconds
