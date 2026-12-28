# State and command contract

The local transport remains newline delimited JSON on TCP. Python is the only
simulation clock. Unity, QML and future ROS 2 bridges are clients of this same
contract.

## Commands

| Command | Required fields | Meaning |
| --- | --- | --- |
| `load` | `world` | Load a JSON world and increment `generation` |
| `pause` | `value` | Pause or resume the fixed step loop |
| `step` | none | Advance one 50 Hz step while paused |
| `stop` | none | Reload the current world and pause |
| `drive` | `id`, `speed`, `heading` | Manual platform setpoint, optional `down` |
| `waypoint` | `id`, `north`, `east` | Create a single vehicle mission |
| `sensor` | `id`, `sensor`, `enabled`, `generation` | Enable or disable sampling |
| `environment` | `values` | Update bounded wind, wave, current and visibility values |
| `mode` | `value` | `simulation` or `hybrid` synchronization mode |
| `control_mode` | `value` | `manual`, `autonomous` or `px4` authority |
| `time_scale` | `value` | `0.5`, `1`, `2` or `5` |
| `algorithm` | `action` | `load`, `start` or `stop` a plug-in |

State frames include a six degree of freedom `dynamics` object for every
entity. `eta` is position and roll, pitch, yaw. `nu` is body linear and angular
velocity. The USV currently integrates the Fossen model. UAV and UUV expose the
same state contract while their platform integrators are being upgraded.
