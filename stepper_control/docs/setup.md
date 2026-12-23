# Setup

You need a control box (Raspberry Pi Pico, motor driver, encoder, display, buttons) and a PC or Raspberry Pi to run schedules from. Manual control works without the PC.

## Parts

| Component | Notes |
|---|---|
| Raspberry Pi Pico | standard Pico (not Pico W) |
| Stepper motor and driver | A4988, DRV8825 or similar; needs STEP, DIR and ENA inputs. Tested at 400 steps/rev |
| [Adafruit I2C rotary encoder breakout](https://www.adafruit.com/product/4991) | product 4991, I2C address `0x36` |
| SSD1306 OLED display | 128x64, I2C address `0x3D` |
| Two push buttons (B and C) | wired between the pin and GND |

## Wiring

| Pico pin | Function |
|---|---|
| GP4 (SDA) | I2C data, shared by display and encoder |
| GP5 (SCL) | I2C clock, shared by display and encoder |
| GP8 | Button C: switch MANUAL / AUTO |
| GP9 | display reset |
| GP10 | Button B: reverse direction |
| GP15 | Button A: unused, may be left unwired |
| GP18 | stepper STEP |
| GP19 | stepper DIR |
| GP22 | stepper ENA |

The buttons connect between the pin and GND. The firmware turns on internal pull-downs, so a pin reads high when pressed.

`STEPS_PER_REV` in `code.py` must match your driver's microstepping setting (400 in the author's build).

## Put the firmware on the Pico

### 1. Install CircuitPython 9.2.x

1. Download the UF2 for the Raspberry Pi Pico from [circuitpython.org](https://circuitpython.org/board/raspberry_pi_pico/).
2. Hold **BOOTSEL**, plug the Pico in over USB, and copy the UF2 onto the `RPI-RP2` drive. It reboots as `CIRCUITPY`.

### 2. Copy the libraries

Copy these from the [Adafruit CircuitPython Bundle](https://circuitpython.org/libraries) into `lib/` on `CIRCUITPY`: `adafruit_seesaw`, `adafruit_displayio_ssd1306`, `adafruit_display_text`, `adafruit_bus_device`, `adafruit_motor`, `adafruit_pixelbuf` and `adafruit_ht16k33`. This repository's `lib/` folder already holds a working set.

### 3. Copy the firmware

Copy `boot.py`, `stepper.py`, `controller.py` and `code.py` from this folder to the root of `CIRCUITPY`.

### 4. Power-cycle the Pico

Unplug the USB cable and plug it back in. `boot.py` only takes effect after a full power cycle: it turns on a second USB serial port used by the PC software.

When it starts, the display shows:

```
MANUAL
speed: 0.080 rps
motor: OFF
dir: CW
knob control
```

### Updating the firmware later

Copy the changed files over and power-cycle. Some CircuitPython setups have auto-reload turned off; if the Pico seems to still run old code, power-cycle it.

On a headless Linux machine (such as a Pi over SSH) the drive is not mounted automatically:

```bash
lsblk -o NAME,SIZE,LABEL,FSTYPE            # find the small vfat device labelled CIRCUITPY
udisksctl mount -b /dev/disk/by-label/CIRCUITPY
cp boot.py stepper.py controller.py code.py /media/$USER/CIRCUITPY/
sync
udisksctl unmount -b /dev/disk/by-label/CIRCUITPY
```

If `udisksctl` is refused, mount it with `sudo mount`, or copy the files from another computer that mounts the drive automatically. Without sudo, ask an administrator for an `/etc/fstab` entry with the `user` option.

## Set up the PC

The PC software needs Python 3 and `pyserial` (Python before 3.11 also needs `tomli`; `requirements.txt` installs both). Use a virtual environment:

```bash
python3 -m venv feeder-env
source feeder-env/bin/activate            # Windows: feeder-env\Scripts\activate
pip install -r host/requirements.txt
```

### Find the Pico's serial ports

The Pico shows up as two serial ports: a console (debug output) and a data port (commands). Use the **data** port.

- **Linux:** `ls -l /dev/serial/by-id/`. The data port is the entry ending `-if02`; the console ends `-if00`. Use these stable names, because `ttyACM0` and `ttyACM1` can swap order. Your user needs to be in the `dialout` group to open them.
- **macOS:** `ls /dev/tty.usbmodem*`
- **Windows:** Device Manager, under *Ports (COM & LPT)*.

If only one port appears, `boot.py` is not active: copy it to the Pico and power-cycle.

## Check that it works

With the box connected, this talks to the Pico and flips it to AUTO and back. The motor stays stopped:

```bash
python3 - <<'PY'
import serial
d = serial.Serial("/dev/serial/by-id/<your-pico>-if02", 115200, timeout=1)
for cmd in ("ping", "get:status", "mode=auto", "get:status", "mode=manual"):
    d.write((cmd + "\n").encode())
    print("%-12s -> %s" % (cmd, d.readline().decode().strip()))
PY
```

You should see `ok`, a `status mode=MANUAL ...` line, `ok mode=AUTO`, a status line with `mode=AUTO`, and `ok mode=MANUAL`. No reply at all means the new firmware is not running; see [Troubleshooting](troubleshooting.md).
