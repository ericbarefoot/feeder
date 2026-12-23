# Scheduling

A schedule is a TOML file listing **segments**. Each segment holds a constant feed rate or a sine-wave fluctuation about a mean rate. The PC runs it and sends the rate to the Pico, which does the stepping.

```bash
cd stepper_control/host
python -m feeder_host check schedule.example.toml     # validate and print the plan, no hardware needed
python -m feeder_host run   schedule.example.toml --port /dev/serial/by-id/<your-pico>-if02 --csv ~/feed-log.csv
```

## A complete example

```toml
[calibration]
grams_per_rev = 3.2          # grams of material per auger revolution (required)

[[segment]]
label = "steady"
duration = "1h30m"
rate_g_per_min = 12.0        # or rate_rps = 0.0625

[[segment]]
label = "pause"
duration = "5m"
rate_rps = 0                 # 0 stops the motor

[[segment]]
label = "pulsing"
duration = "2h"
mean_g_per_min = 12.0
amplitude_g_per_min = 4.0    # swings between 8 and 16 g/min
period = "10m"

[repeat]
count = 1                    # how many times to run the segment list; 0 = until stopped
```

Segments run in order. `[repeat]` is optional and defaults to one pass.

## Rates and units

Give each rate either in **revolutions per second** (`rate_rps`, `mean_rps`, `amplitude_rps`) or **grams per minute** (`rate_g_per_min`, `mean_g_per_min`, `amplitude_g_per_min`). Grams are converted with the calibration:

```
rps = g_per_min / 60 / grams_per_rev
```

Never give both forms for the same quantity. `grams_per_rev` is required in every file, because the run printout shows both units. See [Calibration](calibration.md) for how to measure it.

Durations accept seconds (`90`, `"90"`), or `"30s"`, `"10m"`, `"2h"`, `"1d"`, and combinations such as `"1h30m"`.

## Constant segments

```toml
[[segment]]
duration = "20m"
rate_g_per_min = 12.0
```

## Fluctuating (sine-wave) segments

```toml
[[segment]]
duration = "2h"
mean_g_per_min = 12.0       # or mean_rps
amplitude_g_per_min = 4.0   # or amplitude_rps; the peak deviation from the mean
period = "10m"              # or frequency_hz = 0.001667
phase_deg = 0               # optional
```

The commanded rate is

```
rate(t) = mean + amplitude * sin(2*pi*t/period + phase)
```

with `t` counted from the start of the segment. It swings between `mean - amplitude` and `mean + amplitude`.

| Setting | Meaning |
|---|---|
| `mean_*` | the average rate, which the wave oscillates around |
| `amplitude_*` | the **peak** deviation (so 12 +/- 4 g/min means 8 to 16 g/min) |
| `period` or `frequency_hz` | give exactly one. Period takes the duration forms above |
| `phase_deg` | where in the cycle to start. `0` (default) starts at the mean and rises; `90` starts at the peak; `-90` at the trough |

Rules, checked when the file loads:

- **The amplitude cannot exceed the mean.** The feeder cannot run backwards, so a swing that would go negative is rejected. An amplitude equal to the mean is fine and touches zero once per cycle.
- **`mean + amplitude` must not exceed `--max-rps`** (default 2.0).
- A segment is either constant (`rate_*`) or fluctuating (`mean_*`, `amplitude_*`, period); mixing them is an error.

The phase restarts at 0 with every segment and every repeat, so a wave is not continuous across segment boundaries.

### Behaviour near zero

The stepper has a slowest speed (10 Hz of step pulses, 0.025 rps at 400 steps/rev), and the Pico rejects rates between 0 and that. The scheduler therefore snaps setpoints: to the slowest speed if the target is above half of it, otherwise to a stop. A wave that dips close to zero will make the motor pause briefly at the bottom of each cycle instead of following the curve exactly. Set the floor with `--min-rps` (default 0.025) if your microstepping differs.

### Update rate

A fluctuating segment is sent as a sequence of setpoints, about 20 per period, at most one per second and at least one per 0.2 s. A 20 s period gives roughly 17 updates per cycle on a Raspberry Pi. Very short periods (a few seconds) are rendered coarsely.

## Running a schedule

1. Check the file: `python -m feeder_host check my.toml`. It prints each segment with rps and g/min, and the total time.
2. Run it: `python -m feeder_host run my.toml --port <data port> --csv ~/feed-log.csv`.
3. The box switches to AUTO and prints one line per second:

   ```
   00:01:05 seg 2/3 steady     cmd 0.0625 rps (12.000 g/min) | pico AUTO running 0.0625 rps
   ```

   `cmd` is what the PC asked for. The `pico` values echo the setpoint the Pico accepted; they are not a measurement of the motor.
4. At the end, or on `Ctrl-C`, it sends `rate=0` and `mode=manual`, handing control back to the knob with the motor stopped.

The run ends early if you take over at the box (it reports this and exits) or if the link is lost (the Pico's watchdog then stops the motor).

### Options

| Option | Default | Meaning |
|---|---|---|
| `--port` | required | the Pico's **data** serial port |
| `--csv FILE` | none | append a log: time, segment, commanded and reported rate, mode |
| `--max-rps` | 2.0 | reject schedules whose rate exceeds this |
| `--min-rps` | 0.025 | slowest rate the stepper can do (see above) |

The CSV records the commanded rate each time it is sent, with a `unix_time` column you can line up against other logs, such as the scale log in [Calibration](calibration.md).

## Running at boot (Raspberry Pi)

`host/feeder-scheduler.service` is a `systemd` template. Edit the user, paths and by-id port, then:

```bash
sudo cp feeder-scheduler.service /etc/systemd/system/
sudo systemctl enable --now feeder-scheduler
```

Use the stable `/dev/serial/by-id/...-if02` name, not `ttyACM1`.
