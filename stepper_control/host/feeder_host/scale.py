"""Log a serial laboratory scale next to a feeder run.

    python -m feeder_host.scale --port /dev/serial/by-id/<scale> --csv ~/scale.csv

Each line the scale sends is parsed for its first number and unit (g, mg or kg;
a bare number is taken as grams) and appended to a CSV with a Unix timestamp. The
feeder log (`run --csv`) uses the same clock, so the two files line up on `unix_time`.

Use --raw first to see exactly what your scale sends. Scales that only answer when
asked can be polled: --poll "SI" (or "P", "W", ...) sends that command every interval.
"""

import argparse
import csv
import re
import sys
import time

_NUMBER = re.compile(r"([-+]?\d+(?:\.\d+)?)\s*(mg|kg|g)?\b", re.IGNORECASE)
_TO_GRAMS = {None: 1.0, "g": 1.0, "mg": 1e-3, "kg": 1e3}


def parse_line(text):
    """'ST,GS,  12.34 g' -> 12.34; '0.5 kg' -> 500.0; no number -> None."""
    m = _NUMBER.search(text)
    if not m:
        return None
    unit = m.group(2).lower() if m.group(2) else None
    return float(m.group(1)) * _TO_GRAMS[unit]


def main(argv=None):
    p = argparse.ArgumentParser(prog="feeder_host.scale")
    p.add_argument("--port", required=True, help="scale serial port")
    p.add_argument("--baud", type=int, default=9600)
    p.add_argument("--csv", help="append unix_time,grams,raw here")
    p.add_argument("--poll", help="command to send each interval for scales that need asking")
    p.add_argument("--interval", type=float, default=0.5, help="poll interval, seconds")
    p.add_argument("--eol", default="\\r\\n", help="line ending for --poll (default \\r\\n)")
    p.add_argument("--raw", action="store_true", help="just print what the scale sends")
    args = p.parse_args(argv)

    import serial  # pyserial, imported late so parse_line is testable without it
    port = serial.Serial(args.port, args.baud, timeout=0.2)
    out = log = None
    if args.csv and not args.raw:
        out = open(args.csv, "a", newline="")
        log = csv.writer(out)
        if out.tell() == 0:
            log.writerow(["unix_time", "grams", "raw"])
    eol = args.eol.encode().decode("unicode_escape").encode()
    next_poll = 0.0
    skipped = 0
    try:
        while True:
            now = time.time()
            if args.poll and now >= next_poll:
                port.write(args.poll.encode() + eol)
                next_poll = now + args.interval
            line = port.readline()
            if not line:
                continue
            stamp = time.time()
            text = line.decode("ascii", "replace").strip()
            if args.raw:
                print(repr(text))
                continue
            grams = parse_line(text)
            if grams is None:
                skipped += 1
                if skipped <= 3:
                    print("no number in %r (use --raw to inspect)" % text, file=sys.stderr)
                continue
            print("%.3f  %9.3f g" % (stamp, grams))
            if log:
                log.writerow(["%.3f" % stamp, "%.4f" % grams, text])
                out.flush()
    except KeyboardInterrupt:
        pass
    finally:
        port.close()
        if out:
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
