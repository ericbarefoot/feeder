# Calibration and checking with a scale

Schedules command the motor in revolutions per second. To work in grams per minute, the software needs `grams_per_rev`: how many grams of material one auger revolution delivers. This depends on the material, grain size, hopper fill level and auger, so measure it for your own setup. The value in `schedule.example.toml` (3.2) is only a placeholder. In one test with a sand-like material it came out near 1.3 g/rev.

A wrong calibration does not affect `rate_rps` or `mean_rps` schedules. It scales every g/min figure, in the schedule file and in the printout.

## Measure `grams_per_rev`

1. Put a container on a scale and tare it.
2. Run a short constant-rate schedule long enough to deliver at least 20 grams, for example:

   ```toml
   [calibration]
   grams_per_rev = 1.0            # placeholder; irrelevant here

   [[segment]]
   duration = "2m"
   rate_rps = 0.2                 # 24 revolutions
   ```

3. Wait for the material to stop falling, then read the final mass.
4. `grams_per_rev = mass_in_grams / (rate_rps x seconds)`. With the example, 28.4 g delivered over 24 revolutions is 1.18 g/rev.

Material takes several seconds to travel from the auger to the scale, so short runs read low. For a better number, run longer, or fit the slope of mass against time and ignore the first 10 to 15 seconds. Repeat at the speeds you plan to use, since delivery per revolution can change with speed.

## Log the scale automatically

`feeder_host.scale` records a serial scale to a CSV with the same Unix timestamps as the feeder log, so the two line up.

```bash
cd stepper_control/host

# 1. See what your scale sends
python -m feeder_host.scale --port /dev/serial/by-id/<scale> --baud 9600 --raw

# 2. Log it (leave running in its own terminal)
python -m feeder_host.scale --port /dev/serial/by-id/<scale> --baud 9600 --csv ~/scale.csv
```

- It reads the first number on each line, with its unit (`g`, `mg` or `kg`; a bare number is taken as grams), and appends `unix_time,grams,raw` to the file.
- Scales that only answer when asked can be polled: add `--poll P` (or `SI`, `W`, whichever command your scale uses) and `--interval 0.5`.
- If `--raw` shows garbage, try another `--baud`. Turn off any auto-off or "stable only" output setting on the scale, because a silent scale looks like a dead logger.
- Start the scale log before the feeder run and stop it after the last material has landed.

## Check a pulsed run against the scale

Run a fluctuating segment with the scale logging, then compare the two files on `unix_time`:

1. Take the run's start as the first row of the feeder CSV (`elapsed_s` = 0).
2. Look at the mass over time. The slope is the delivered rate; the wave shows as a periodic wobble on a rising line.
3. Fit `mass(t) = c0 + c1*t + a*sin(w*t) + b*cos(w*t)` with `w = 2*pi/period`, starting 15 to 25 seconds in to skip the start-up delay. Then `c1` is the mean rate in g/s, and the rate amplitude is `w*sqrt(a^2 + b^2)`.

In the author's test (mean 0.2 rps, amplitude 0.1 rps, period 20 s) the fitted fluctuation depth was 0.47 to 0.49 against 0.50 commanded, with under one second of lag.

A calibration command that does this fit for you is not built yet.
