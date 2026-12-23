import pytest
from feeder_host import schedule as S


def sample(**extra):
    d = {"calibration": {"grams_per_rev": 3.0},
         "segment": [{"duration": "10m", "rate_rps": 0.1, "label": "a"},
                     {"duration": "1m30s", "rate_g_per_min": 9.0},
                     {"duration": 60, "rate_rps": 0}]}
    d.update(extra)
    return d


def test_duration_parsing():
    assert S.parse_duration("30s") == 30
    assert S.parse_duration("1h30m") == 5400
    assert S.parse_duration("2.5m") == 150
    assert S.parse_duration(45) == 45
    for bad in ("", "abc", "-5", 0, "10x"):
        with pytest.raises(S.ScheduleError):
            S.parse_duration(bad)


def test_calibration_conversion_both_ways():
    s = S.from_dict(sample())
    assert s.segments[1].rps == pytest.approx(9.0 / 60 / 3.0)   # 0.05 rps
    assert s.rps_to_g_per_min(0.05) == pytest.approx(9.0)
    assert s.g_per_min_to_rps(9.0) == pytest.approx(0.05)


def test_calibration_required():
    d = sample()
    del d["calibration"]
    with pytest.raises(S.ScheduleError):
        S.from_dict(d)
    with pytest.raises(S.ScheduleError):
        S.from_dict(sample(calibration={"grams_per_rev": 0}))


def test_segment_needs_exactly_one_rate():
    base = {"calibration": {"grams_per_rev": 1}}
    for seg in ({"duration": 1}, {"duration": 1, "rate_rps": 1, "rate_g_per_min": 1}):
        with pytest.raises(S.ScheduleError):
            S.from_dict({**base, "segment": [seg]})


def test_max_rps_enforced():
    with pytest.raises(S.ScheduleError):
        S.from_dict(sample(), max_rps=0.05)


def test_lookup_single_pass():
    s = S.from_dict(sample())
    assert s.total == 600 + 90 + 60
    assert s.at(0)[0] == 0
    assert s.at(599.9)[0] == 0
    assert s.at(600)[0] == 1
    assert s.at(689.9)[0] == 1
    assert s.at(690)[0] == 2
    assert s.at(750) is None
    assert s.next_boundary(10) == 600


def test_lookup_repeat_and_forever():
    s = S.from_dict(sample(repeat={"count": 2}))
    assert s.total == 1500
    assert s.at(750 + 5)[0] == 0
    assert s.at(1500) is None
    f = S.from_dict(sample(repeat={"count": 0}))
    assert f.total is None
    assert f.at(10 * 750 + 650)[0] == 1


def test_example_file_loads():
    import os
    path = os.path.join(os.path.dirname(__file__), "..", "host", "schedule.example.toml")
    s = S.load(path, max_rps=2.0)
    assert len(s.segments) == 4 and s.grams_per_rev == 3.2


def sine(**kw):
    seg = {"duration": "1h", "mean_rps": 0.2, "amplitude_rps": 0.05, "period": "10m"}
    seg.update(kw)
    return {"calibration": {"grams_per_rev": 3.0}, "segment": [seg]}


def test_sine_rate_over_a_period():
    seg = S.from_dict(sine()).segments[0]
    assert seg.modulated and seg.period == 600
    assert seg.rate_at(0) == pytest.approx(0.2)
    assert seg.rate_at(150) == pytest.approx(0.25)     # quarter period: peak
    assert seg.rate_at(300) == pytest.approx(0.2)
    assert seg.rate_at(450) == pytest.approx(0.15)     # trough
    assert seg.rate_at(600 + 150) == pytest.approx(0.25)


def test_sine_units_frequency_and_phase():
    d = sine(period=None, frequency_hz=0.01, phase_deg=90)
    del d["segment"][0]["period"]
    seg = S.from_dict(d).segments[0]
    assert seg.period == pytest.approx(100)
    assert seg.rate_at(0) == pytest.approx(0.25)       # phase 90 deg starts at the peak
    g = sine()
    del g["segment"][0]["mean_rps"], g["segment"][0]["amplitude_rps"]
    g["segment"][0].update(mean_g_per_min=36.0, amplitude_g_per_min=9.0)
    seg = S.from_dict(g).segments[0]
    assert seg.rps == pytest.approx(0.2) and seg.amplitude_rps == pytest.approx(0.05)


def test_sine_validation():
    for bad in (dict(amplitude_rps=0.3),                 # would reverse
                dict(period=0), dict(period=None),       # no period / frequency
                dict(frequency_hz=0.01),                 # both period and frequency
                dict(rate_rps=0.1),                      # mixed with constant rate
                dict(amplitude_g_per_min=1.0)):          # both amplitude units
        d = sine(**bad)
        d["segment"][0] = {k: v for k, v in d["segment"][0].items() if v is not None}
        with pytest.raises(S.ScheduleError):
            S.from_dict(d)
    with pytest.raises(S.ScheduleError):                 # peak above max_rps
        S.from_dict(sine(), max_rps=0.24)
    S.from_dict(sine(amplitude_rps=0.2))                 # amplitude == mean is fine


def test_scale_line_parsing():
    from feeder_host.scale import parse_line
    assert parse_line("ST,GS,   12.34 g") == pytest.approx(12.34)
    assert parse_line("  -0.50 g  ") == pytest.approx(-0.5)
    assert parse_line("0.5 kg") == pytest.approx(500.0)
    assert parse_line("250 mg") == pytest.approx(0.25)
    assert parse_line("7.25") == pytest.approx(7.25)
    assert parse_line("Err") is None
