# Python module for WAGO 750 couplers

Reads and controls the modules of a WAGO 750 coupler or controller over Modbus TCP. It finds the modules on its own, keeps track of all values and reports changes. Everything is async.

Version 0.3.0 replaces the interface of 0.2 completely: `PLCHub` is now `Hub`, and all methods that use the network have to be awaited.

## Installation

```bash
pip install python-750-plc
```

Python 3.13 or newer is needed.

## Usage

```python
import asyncio

from wg750xxx import Hub, HubConfig


def show(channel, new, old):
    print(channel.id, old, "->", new)


async def main():
    async with Hub(HubConfig(host="192.168.1.100", update_interval=100)) as hub:
        print(hub.info.description, hub.info.firmware_version)
        for module in hub.modules:
            print(module.index, module.name, [channel.value for channel in module.channels])
        for channel in hub.channels:
            channel.subscribe(show)
        await asyncio.sleep(60)


asyncio.run(main())
```

- `channel.value` is the last known value and needs no network.
- `await channel.write(value)` writes an output and returns when the coupler has confirmed it.
- `channel.subscribe(callback)` reports changes and returns a function that ends this.
- `hub.available` and `hub.subscribe_available()` tell whether the coupler can be reached. The hub reconnects on its own, but never repeats old commands.

The hub writes nothing on its own. `example/monitor.py` shows all modules and changes without writing:

```bash
python example/monitor.py 192.168.1.100
```

## Supported modules

| Module                    | Channels                                           |
| ------------------------- | -------------------------------------------------- |
| Digital inputs            | `DigitalInput`, or `ButtonInput` for buttons       |
| Digital outputs           | `DigitalOutput`                                    |
| Analog inputs and outputs | `AnalogInput`, `AnalogOutput` with raw values      |
| Counter 750-404           | `Counter`, also `reset()`, `lock()` and `unlock()` |
| DALI master 750-641       | `hub.dali`, see below                              |

Unknown modules without process data are ignored. If an unknown module has process data, `start()` raises a `DiscoveryError`, as the addresses of all following modules would be wrong.

## Configuration

All modules are found without configuration. To set names or options, pass the modules in the order they are plugged in, beginning with the coupler:

```python
from wg750xxx import ChannelConfig, HubConfig, ModuleConfig

config = HubConfig(
    host="192.168.1.100",
    update_interval=100,
    modules=[
        ModuleConfig(name="Coupler", type="352"),
        ModuleConfig(
            name="Buttons",
            type="DI",
            channels=[
                ChannelConfig(
                    name="Kitchen", type="Digital In", device_class="event_button"
                ),
                ChannelConfig(name="Door", type="Digital In", inverted=True),
            ],
        ),
    ],
)
```

`hub.config` returns the configuration completed with everything that was found. With `device_class="event_button"` a digital input becomes a `ButtonInput`. Buttons report `ButtonEvent` values such as `PRESSED`, `DOUBLE_TAP` and `HOLD_START`.

## DALI

Only one program at a time may use the DALI master. Nothing is sent to it before `start()`:

```python
dali = hub.dali[0]
await dali.start()

lamp = dali.lamps[14]
await lamp.set_level(180)  # 0 to 254
await lamp.setup.set_fade_time(2.0)

kitchen = dali.groups[2]
await kitchen.set_members([11, 12, 13])
await kitchen.turn_on()

evening = dali.scenes[0]
await evening.store({14: 80, 15: 0})
await evening.recall()

await dali.setup.assign_new_lamps()
```

Groups and scenes are stored in the lamps, which all react at the same time. Functions that delete settings or numbers of lamps need `confirm=True`.

## Development

```bash
pip install -e ".[test]"
pytest
```

The tests use a simulated coupler. A test with a real one only reads and has to be started explicitly:

```bash
WAGO750_HOST=192.168.1.100 pytest -m hardware
```

Design notes are in [docs](docs) (in German).

## License

MIT License
