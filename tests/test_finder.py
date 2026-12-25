import numpy as np

from f1ri import finder

NOTE = "TURN 5 INCIDENT INVOLVING CARS 1 (VER) AND 4 (NOR) NOTED"
END = 1500.0


def car(offset=0.0, lap_s=90.0, end=END, shift=None):
    """A car on a circular track of 5 km, `offset` metres ahead. `shift(time)` adds metres."""
    tm = np.arange(0, end, 0.25)
    s = tm / lap_s * 5000 + offset + (shift(tm) if shift else 0)
    ang = s / 5000 * 2 * np.pi
    r = 5000 / (2 * np.pi)
    ones = np.ones_like(tm)
    return np.column_stack([tm, tm // lap_s + 1, 10 * r * np.cos(ang), 10 * r * np.sin(ang), 200 * ones, 100 * ones, 0 * ones])


TURN = [(5000 / (2 * np.pi), 0.0)]  # passed at 0, 90, 180 ... seconds


def side_by_side_at(when):
    return lambda tm: -40 * np.exp(-(((tm - when) / 8) ** 2))


def test_finds_the_side_by_side_pass_not_the_last_one():
    r = finder.find(car(), car(40, shift=side_by_side_at(900)), END, TURN, NOTE)
    assert abs(r["found"] - 900) < 10 and r["distance"] < 10


def test_ignores_everything_after_the_note():
    a, b = car(), car(40, shift=lambda tm: side_by_side_at(900)(tm) + side_by_side_at(1350)(tm))
    cut = finder.find(a[a[:, 0] <= 1200], b[b[:, 0] <= 1200], 1200.0, TURN, NOTE)
    assert finder.find(a, b, 1200.0, TURN, NOTE) == cut
    assert abs(cut["found"] - 900) < 10


def test_not_found_when_never_close_or_no_telemetry():
    assert finder.find(car(), car(900), END, TURN, NOTE)["found"] is None
    assert finder.find(car(), car()[:0], END, TURN, NOTE)["found"] is None


def test_stated_lap_is_respected():
    b = car(40, shift=lambda tm: side_by_side_at(90)(tm) + side_by_side_at(900)(tm))
    r = finder.find(car(), b, END, TURN, "LAP 2 " + NOTE)
    assert abs(r["found"] - 90) < 15
