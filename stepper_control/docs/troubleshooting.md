# Troubleshooting

## Only one serial port appears (no `-if02`)

`boot.py` is not active. Copy `boot.py` to the root of `CIRCUITPY` and **unplug and replug the USB cable**. A soft reload is not enough.

## No reply to `ping` or `get:status`

The data port is open but the new firmware is not answering.

1. Check the files on `CIRCUITPY` match this folder (`diff` them). `controller.py` must be there.
2. Read the console port (`-if00`) for a traceback:

   ```bash
   timeout 3 cat /dev/serial/by-id/<your-pico>-if00
   ```

3. Reload the program. Send Ctrl-D to the console (`python3 -c "import serial; serial.Serial('<console port>',115200).write(b'\x04')"`) or power-cycle. With auto-reload off, CircuitPython keeps running the old code after you copy files.

## `Permission denied` opening the serial port

On Linux your user must be in the `dialout` group (`groups` shows it). An administrator adds it with `sudo usermod -aG dialout <user>`; log out and in afterwards.

## The scheduler says "Pico refused AUTO" or "no reply"

- Use the **data** port, not the console.
- Make sure nothing else has the port open (another scheduler run, a serial monitor).
- Check the firmware answers `ping` (see [Setup](setup.md)).

## "rate rejected: err range"

The rate is above `MAX_RPS` or between 0 and the stepper's minimum speed. The scheduler normally snaps small values for you; if you see this with a hand-written command, use 0 or at least 0.025 rps.

## The run stops by itself

- "Operator left AUTO mode" or "Operator took over": someone turned or pressed the knob, or pressed button C. It never takes control back on its own; start a new run.
- "link error ... link_lost": the Pi stopped getting replies for about five tries in a row. The Pico stops the motor on its own within 10 seconds. Check the cable and that nothing else is using the port.
- The display shows `LINK LOST - STOPPED`: the Pico heard nothing from the PC for 10 seconds.

## The motor stalls or grinds at high speed

The firmware has no acceleration ramp. Lower the peak rate (`mean + amplitude`), or cap it with `--max-rps` and a lower `MAX_RPS` in `code.py`. Also check the driver's current setting and microstepping match `STEPS_PER_REV`.

## The motor stops briefly at the bottom of each wave

The wave dips below the stepper's slowest speed, so the scheduler stops the motor. Raise the mean or lower the amplitude so `mean - amplitude` stays above 0.025 rps (see [Scheduling](scheduling.md)).

## g/min figures look too high or low

`grams_per_rev` is wrong for your material. See [Calibration](calibration.md).

## Running `pytest` fails with a `board` import error

Run it from the repository root. Inside `stepper_control/`, the firmware's `code.py` shadows Python's own `code` module.
