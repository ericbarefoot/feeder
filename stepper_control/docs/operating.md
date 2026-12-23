# Operating the box

The display shows the mode in large text, then the speed (revolutions per second, rps), motor state, direction and who is in control.

## MANUAL and AUTO

| | MANUAL | AUTO |
|---|---|---|
| Who sets the speed | you, with the knob | the PC |
| Turn the knob | changes speed by 0.02 rps per click | **takes over**: back to MANUAL, motor stopped |
| Press the knob | motor start / stop | **takes over**: back to MANUAL, motor stopped |
| Button B | reverses direction | reverses direction |
| Button C | switch to AUTO, motor stopped | switch to MANUAL, motor stopped |

The box starts in MANUAL with the motor stopped.

## Safety behaviour

- **The motor always stops when the mode changes**, so nothing starts unexpectedly.
- **The operator wins.** If you touch the knob during a scheduled run, the box drops to MANUAL with the motor stopped, and the scheduler notices and exits instead of grabbing control back.
- **Link-loss watchdog.** In AUTO, every command from the PC counts as a heartbeat. If none arrives for 10 seconds the motor stops, the box returns to MANUAL and the display shows `LINK LOST - STOPPED`. Unplugging the USB cable therefore stops the feeder. The timeout is `AUTO_TIMEOUT_S` in `code.py`.
- **Speed limits.** The fastest speed is `MAX_RPS` (2.0 by default). The slowest the stepper can do is 10 Hz of step pulses: 0.025 rps at 400 steps/rev. Below that the knob jumps straight from 0 to the minimum, and the PC rejects rates between 0 and the minimum.

## Using the knob by itself

1. Turn the knob to set the speed.
2. Press it to start the motor, and press again to stop.
3. Use button B to reverse.

No PC is needed.
