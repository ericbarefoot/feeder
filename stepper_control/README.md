# Stepper-motor feeder control

Firmware and PC software to run the sediment feeder's stepper motor at a controlled feed rate:

- **By hand**: a rotary encoder and buttons on the control box set the speed and direction.
- **On a schedule**: a Raspberry Pi (or any PC) connected over USB runs a feed-rate schedule, including a **periodic fluctuation about a mean rate** (mean, amplitude and period) for experiments with pulsed sediment supply.

A Raspberry Pi Pico inside the box drives the motor and always keeps the final say: turning the knob takes control back, and if the PC goes quiet or the cable is unplugged, the motor stops.

> Wiring, pin numbers and library versions in these docs came from the author's build. Check them against your own hardware before relying on them.

## Contents

| Guide | Read it to |
|---|---|
| [Setup](docs/setup.md) | wire the box, put the firmware on the Pico, set up the PC |
| [Operating the box](docs/operating.md) | use the knob, buttons and display; understand MANUAL vs AUTO |
| [Scheduling](docs/scheduling.md) | write a schedule (constant steps and sine waves) and run it |
| [Calibration and checking with a scale](docs/calibration.md) | convert revolutions to grams and verify the delivered rate |
| [Troubleshooting](docs/troubleshooting.md) | fix common problems |
| [Reference](docs/reference.md) | serial protocol, files, settings, running the tests |

## Quick start

1. Wire the hardware and install the firmware on the Pico ([Setup](docs/setup.md)).
2. On the PC, from this folder:

   ```bash
   pip install -r host/requirements.txt
   cd host
   python -m feeder_host check schedule.example.toml
   python -m feeder_host run schedule.example.toml \
       --port /dev/serial/by-id/<your-pico>-if02 --csv ~/feed-log.csv
   ```

3. The box switches to AUTO and follows the schedule. Turn the knob at any time to take over; `Ctrl-C` stops the run and hands control back with the motor stopped.

A minimal schedule that pulses the feed rate between 0.1 and 0.3 revolutions per second every 20 seconds:

```toml
[calibration]
grams_per_rev = 1.3          # measure this for your material; see docs/calibration.md

[[segment]]
duration = "10m"
mean_rps = 0.2
amplitude_rps = 0.1
period = "20s"
```

## License

MIT License. Eric Barefoot, 2025. Encoder example adapted from Adafruit (John Furcean, 2021, MIT).
