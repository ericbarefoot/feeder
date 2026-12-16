"""Feed-rate schedule: parsing, calibration and time lookup (no I/O besides the file)."""

import math
import re

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    import tomli as tomllib

_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


class ScheduleError(ValueError):
    pass


def parse_duration(value):
    """'90', 90, '30s', '10m', '1h30m' -> seconds (float)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = float(value)
    else:
        text = str(value).strip().lower()
        if re.fullmatch(r"\d+(\.\d+)?", text):
            seconds = float(text)
        elif re.fullmatch(r"(\d+(\.\d+)?[smhd])+", text):
            seconds = sum(float(n) * _UNITS[u]
                          for n, u in re.findall(r"(\d+(?:\.\d+)?)([smhd])", text))
        else:
            raise ScheduleError("bad duration: %r" % (value,))
    if seconds <= 0:
        raise ScheduleError("duration must be > 0: %r" % (value,))
    return seconds


class Segment:
    """A stretch of constant feed rate, or of a sinusoidal fluctuation about a mean.

    ``rps`` is the constant rate, or the *mean* rate when ``amplitude_rps`` > 0:
        rate(t) = rps + amplitude_rps * sin(2*pi*t/period + phase)
    with ``t`` measured from the start of the segment.
    """

    def __init__(self, duration, rps, label="", amplitude_rps=0.0, period=None, phase=0.0):
        self.duration = duration
        self.rps = rps
        self.label = label
        self.amplitude_rps = amplitude_rps
        self.period = period          # seconds; None for a constant segment
        self.phase = phase            # radians

    @property
    def modulated(self):
        return self.amplitude_rps > 0 and self.period is not None

    @property
    def peak_rps(self):
        return self.rps + self.amplitude_rps

    def rate_at(self, into):
        """Commanded rate (rps) `into` seconds after the segment started."""
        if not self.modulated:
            return self.rps
        return max(0.0, self.rps + self.amplitude_rps
                   * math.sin(2 * math.pi * into / self.period + self.phase))

    def update_interval(self, default):
        """How often (s) a modulated segment needs a fresh setpoint: ~20 per period."""
        if not self.modulated:
            return default
        return max(0.2, min(default, self.period / 20.0))


class Schedule:
    def __init__(self, grams_per_rev, segments, repeat=1):
        if grams_per_rev <= 0:
            raise ScheduleError("calibration.grams_per_rev must be > 0")
        if not segments:
            raise ScheduleError("schedule has no segments")
        if repeat < 0:
            raise ScheduleError("repeat.count must be >= 0 (0 = forever)")
        self.grams_per_rev = grams_per_rev
        self.segments = segments
        self.repeat = repeat  # 0 = loop forever
        self.cycle = sum(s.duration for s in segments)

    # calibration ----------------------------------------------------------
    def rps_to_g_per_min(self, rps):
        return rps * 60.0 * self.grams_per_rev

    def g_per_min_to_rps(self, g_per_min):
        return g_per_min / 60.0 / self.grams_per_rev

    # time lookup ----------------------------------------------------------
    @property
    def total(self):
        """Total run time in seconds, or None if it loops forever."""
        return None if self.repeat == 0 else self.cycle * self.repeat

    def at(self, elapsed):
        """-> (index, segment, seconds_into_segment), or None once finished."""
        if elapsed < 0:
            elapsed = 0.0
        if self.total is not None and elapsed >= self.total:
            return None
        t = elapsed % self.cycle
        for i, seg in enumerate(self.segments):
            if t < seg.duration:
                return i, seg, t
            t -= seg.duration
        return len(self.segments) - 1, self.segments[-1], self.segments[-1].duration

    def next_boundary(self, elapsed):
        """Elapsed time at which the current segment ends."""
        hit = self.at(elapsed)
        if hit is None:
            return elapsed
        _, seg, into = hit
        return elapsed + (seg.duration - into)


def _rate(n, raw, name, gpr, required):
    """Read `<name>_rps` or `<name>_g_per_min` from a segment table -> rps (or None)."""
    k_rps, k_g = name + "_rps", name + "_g_per_min"
    has_rps, has_g = k_rps in raw, k_g in raw
    if has_rps and has_g:
        raise ScheduleError("segment %d: give only one of %s / %s" % (n, k_rps, k_g))
    if not (has_rps or has_g):
        if required:
            raise ScheduleError("segment %d: give one of %s / %s" % (n, k_rps, k_g))
        return None
    return float(raw[k_rps]) if has_rps else float(raw[k_g]) / 60.0 / gpr


def _segment_from_dict(n, raw, gpr, max_rps):
    label = str(raw.get("label", ""))
    duration = parse_duration(raw.get("duration"))
    if "rate_rps" in raw or "rate_g_per_min" in raw:      # constant rate
        for k in ("mean_rps", "mean_g_per_min", "amplitude_rps", "amplitude_g_per_min",
                  "period", "frequency_hz", "phase_deg"):
            if k in raw:
                raise ScheduleError("segment %d: %s only goes with mean_*/amplitude_*, "
                                    "not rate_*" % (n, k))
        rps = _rate(n, raw, "rate", gpr, True)
        if rps < 0:
            raise ScheduleError("segment %d: rate must be >= 0" % n)
        if max_rps is not None and rps > max_rps:
            raise ScheduleError("segment %d: %.3f rps exceeds max %.3f" % (n, rps, max_rps))
        return Segment(duration, rps, label)

    # sinusoidal fluctuation: mean + amplitude + (period | frequency_hz)
    mean = _rate(n, raw, "mean", gpr, True)
    amp = _rate(n, raw, "amplitude", gpr, True)
    if "period" in raw and "frequency_hz" in raw:
        raise ScheduleError("segment %d: give only one of period / frequency_hz" % n)
    if "period" in raw:
        period = parse_duration(raw["period"])
    elif "frequency_hz" in raw:
        freq = float(raw["frequency_hz"])
        if freq <= 0:
            raise ScheduleError("segment %d: frequency_hz must be > 0" % n)
        period = 1.0 / freq
    else:
        raise ScheduleError("segment %d: give period or frequency_hz" % n)
    if mean < 0 or amp < 0:
        raise ScheduleError("segment %d: mean and amplitude must be >= 0" % n)
    if amp > mean:
        raise ScheduleError(
            "segment %d: amplitude (%.4f rps) exceeds mean (%.4f rps); the feeder cannot "
            "reverse, so the rate would go negative" % (n, amp, mean))
    if max_rps is not None and mean + amp > max_rps:
        raise ScheduleError("segment %d: peak %.3f rps exceeds max %.3f"
                            % (n, mean + amp, max_rps))
    phase = math.radians(float(raw.get("phase_deg", 0.0)))
    return Segment(duration, mean, label, amplitude_rps=amp, period=period, phase=phase)


def from_dict(d, max_rps=None):
    cal = d.get("calibration")
    if not cal or "grams_per_rev" not in cal:
        raise ScheduleError("[calibration] grams_per_rev is required")
    gpr = float(cal["grams_per_rev"])
    if gpr <= 0:
        raise ScheduleError("calibration.grams_per_rev must be > 0")

    segments = []
    for n, raw in enumerate(d.get("segment", []), 1):
        segments.append(_segment_from_dict(n, raw, gpr, max_rps))
    repeat = int(d.get("repeat", {}).get("count", 1))
    return Schedule(gpr, segments, repeat)


def load(path, max_rps=None):
    with open(path, "rb") as f:
        return from_dict(tomllib.load(f), max_rps=max_rps)
