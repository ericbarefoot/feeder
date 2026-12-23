# Reference

## Files

| Path | Purpose |
|---|---|
| `boot.py` | runs at power-on; turns on the second USB serial port |
| `stepper.py` | `Stepper` class: motor control with PWM and GPIO |
| `controller.py` | hardware-free logic: modes, speed setpoint, serial protocol, link-loss watchdog |
| `code.py` | main program: encoder, buttons, display and serial, glue to `controller.py` |
| `host/feeder_host/` | PC software: `schedule.py` (file parsing and time lookup), `runner.py` (run, heartbeat, CSV), `link.py` (serial), `scale.py` (scale logger), `cli.py` |
| `host/schedule.example.toml` | example schedule |
| `host/feeder-scheduler.service` | `systemd` template |
| `tests/` | `pytest` tests for the controller, schedule parsing and an end-to-end run |

## Firmware settings (`code.py`)

| Setting | Default | Meaning |
|---|---|---|
| `STEPS_PER_REV` | 400 | must match the driver's microstepping |
| `MAX_RPS` | 2.0 | hard speed ceiling for the knob and the PC |
| `AUTO_TIMEOUT_S` | 10.0 | PC silence before the motor is stopped |

The slowest speed is `10 Hz / STEPS_PER_REV` revolutions per second.

## Serial protocol (USB data port)

One ASCII line in, one reply line out, at 115200 baud, on the **data** port.

| Command | Reply | Notes |
|---|---|---|
| `ping`, `hb` | `ok` | link check and heartbeat |
| `mode=auto`, `mode=manual` | `ok mode=...` | motor stops on every switch |
| `rate=<rps>` | `ok` | AUTO only; `0` stops; `err range` outside [minimum, maximum] |
| `get:status` | `status mode=AUTO running=1 rps=0.2500 dir=-1 link=ok` | |
| `speed=<rps>`, `toggle` | `ok` | MANUAL only |
| `switch_direction` | `ok` | |
| `get:speed`, `get:direction`, `get:running`, `get:mode` | value | |
| `stop` | `bye` | stop the motor and exit the program |

Errors reply `err <reason>`: `empty`, `unknown`, `bad_number`, `bad_mode`, `range`, `not_auto`, `not_manual`. In AUTO, any command counts as a heartbeat.

## The `Stepper` class

`stepper.py` can be used in any CircuitPython project:

```python
from stepper import Stepper
import board

s = Stepper(step_pin=board.GP18, dir_pin=board.GP19, ena_pin=board.GP22,
            steps_per_rev=400, speed_sps=800)
s.start()              # begin stepping
s.speed_rps(0.5)       # change to 0.5 rps
s.change_direction()   # reverse
s.stop()               # halt and disable
```

`steps_per_rev` should match the driver's microstepping setting (400 for half-step, 1600 for 1/8, 3200 for 1/16).

## Tests

From the **repository root**:

```bash
pip install pytest pyserial
python -m pytest stepper_control/tests
```

The runner tests drive the real `controller.py` through a fake serial link on a simulated clock, so no hardware is needed.
