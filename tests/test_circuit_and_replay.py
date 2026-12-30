import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from f1ri import circuit as C
from f1ri import replay as R

ROOT = Path(__file__).resolve().parents[1]
ang = np.linspace(0, 2 * np.pi, 400, endpoint=False)
RING = np.column_stack([500 * np.cos(ang), 500 * np.sin(ang)])


def test_project_and_corners():
    share, off = C.project(RING, np.array([[0, 510.0], [-500, 0]]))
    assert share == pytest.approx([0.25, 0.5], abs=0.002) and off == pytest.approx([10, 0], abs=0.1)
    good, bad = C.corners_on(RING, dict(CornerNumber=[1, 2], X=[0, 0], Y=[5000, 9000]))
    assert [c["name"] for c in good] == ["1"] and [c["name"] for c in bad] == ["2"]


def test_official_length_needs_five_drivers_who_agree():
    ok = [dict(laptime="1:30.000", speed=str(5000 / 90 * 3.6))] * 5
    wrong = [dict(laptime="1:30.000", speed="150")]
    assert C.lap_length(ok + wrong) == pytest.approx(5000)
    assert C.lap_length(ok[:4] + wrong) is None


def test_corner_times_add_up_to_the_lap():
    t = np.linspace(0, 90, 700)
    rows = C.corner_times(t / 90, t, 200 - 100 * np.exp(-(((t - 45) / 5) ** 2)), [dict(name="1", at=0.2), dict(name="2", at=0.5), dict(name="3", at=0.9)], 90.0)
    assert sum(r["seconds"] for r in rows) == pytest.approx(90)
    assert [round(r["seconds"], 1) for r in rows] == [31.5, 31.5, 27.0] and rows[1]["slowest"] == pytest.approx(100, abs=1)


def test_progress_over_the_line_and_packing():
    p = R.progress(np.array([0.99, 0.01, 0.5, 0.99, 0.01]), 3, 0, np.array([0, 1, 45, 89, 90.0]), 90)
    assert p == pytest.approx([1.99, 2.01, 2.5, 2.99, 3.01])
    done = np.concatenate([np.linspace(-0.05, 3, 500), np.full(50, 3.0), np.linspace(3, 3.4, 50)])
    start, text = R.pack(done, 4300)
    assert np.abs(R.unpack(start, text, 4300) - done).max() * 4300 < 0.3


def test_car_never_moves_backwards_and_waits_without_readings():
    q = R.on_grid(np.array([0, 10, 12, 20.0]), np.array([0, 0.5, 0.4, 1.0]), np.arange(0, 40, 0.5), 0, 20)
    assert (np.diff(q) >= 0).all() and q[-1] == 1.0


FILES = sorted((ROOT / "web" / "public" / "data" / "circuits").glob("*.json"))


def farthest(p, q):
    """The largest distance in metres from the points of one outline to the other one."""
    q = np.concatenate([a + (b - a) * np.linspace(0, 1, 10, endpoint=False)[:, None] for a, b in zip(q, np.roll(q, -1, axis=0))])
    return max(np.hypot(*(q - x).T).min() for x in p)


def others(d):
    for f in FILES:
        o = json.loads(f.read_text(encoding="utf-8"))
        q = np.array(o["points"]).reshape(-1, 2)
        if o["event"] == d["event"] and o["year"] != d["year"] and o["length"] == d["length"] and abs(C.closed_length(q) / o["length"] - 1) < 0.02:
            yield q


@pytest.mark.parametrize("f", FILES, ids=lambda f: f.stem)
def test_every_circuit_has_the_official_length_and_corners_on_the_line(f):
    d = json.loads(f.read_text(encoding="utf-8"))
    p = np.array(d["points"]).reshape(-1, 2)
    if abs(C.closed_length(p) / d["length"] - 1) >= 0.02:  # cars cut corners. Then it must lie on the outline of another year with the same official length that is under the limit
        assert min(farthest(p, q) for q in others(d)) < 6
    rows = {r["id"]: r for r in json.loads((ROOT / "results" / "circuits.json").read_text())}
    more = json.loads((ROOT / "results" / "site_races.json").read_text(encoding="utf-8"))
    row = rows.get(d["id"]) or more["races"].get(d["id"]) or more["circuits"][d["id"]]  # circuits that came with a race only the website shows, or for the home page
    assert row["worst_corner_m"] <= C.CORNER_NEAR and len(d["corners"]) == row["corners"] and row["corners"] >= 9
    assert d["year"] <= 2026


def test_speed_trace_keeps_official_sector_times_and_small_steps():
    t = np.linspace(0, 80, 640)
    v = 200 + 90 * np.sin(t / 5)
    places = R.lap_places(t, v, 80.0)
    assert places[0] == 0 and places[-1] == pytest.approx(1)
    pinned = R.pin(places, t, [25.0, 60.0], [np.interp(25.0, t, places) + 0.004, np.interp(60.0, t, places) - 0.003])
    assert np.interp(25.0, t, pinned) == pytest.approx(np.interp(25.0, t, places) + 0.004, abs=1e-4)
    assert R.pin(places, t, [25.0, 60.0], [0.9, 0.95]) is places  # a sector line that is far off is not trusted
    assert len(R.trace(pinned, v)) == R.SAMPLES


def test_packed_speeds_keep_hard_braking():
    v = np.array([311, 147, 0, 6553.5])
    assert R.pack_speed(v) == "Jgy+BQAA//8="  # web/src/lib/traces.test.ts reads the same text
    noisy = np.random.default_rng(0).uniform(0, 370, 512)
    assert np.abs(R.unpack_speed(R.pack_speed(noisy)) - noisy).max() <= R.STEP / 2 + 1e-9
    with pytest.raises(ValueError):
        R.pack_speed(np.array([100, 7000.0]))


def test_first_lap_is_never_a_best_lap():
    laps = pd.DataFrame(dict(lap=[1, 2, 3, 4], finished=True, time=[70.0, 95.0, 96.0, 90.0]))
    assert R.best_laps(laps) == ([2, 4], [])


def lap_with(speed, rpm=None, throttle=100.0, brake=0.0):
    """One reading every 0.24 s with the source's straight lines in between."""
    n = len(speed)
    t = np.arange(2 * n - 1) * 0.12
    at = t[::2]
    full = lambda x: np.interp(t, at, np.broadcast_to(np.asarray(x, float), n))  # noqa: E731
    return t, full(speed), full(np.arange(n) * 7 + 9000 if rpm is None else rpm), full(throttle), full(brake)


def test_frozen_speed_is_found_when_the_car_slows_down():
    # like ANT, lap 6 in Abu Dhabi: 311 km/h all through the braking zone, then 147
    lap = lap_with([300, 305, 311, 311, 311, 311, 311, 147, 150, 160], throttle=[100, 100, 100, 0, 0, 0, 0, 0, 40, 60], brake=[0, 0, 0, 1, 1, 1, 1, 1, 0, 0])
    stuck = R.frozen(*lap)
    assert not stuck[:5].any() and stuck[5:13].all() and not stuck[14:].any()
    v, real = R.without_frozen(*lap)
    assert (np.diff(v[4:15]) < 0).all() and real[4] and real[14] and not real[5:14].any()
    assert [(a, b) for a, b, *_ in R.holes(lap[0], real)] == [(4, 14)]


def test_repeated_messages_are_found_but_steady_speeds_are_kept():
    steady = [310, 312, 312, 312, 312, 312, 312, 313, 313, 312]
    assert not R.frozen(*lap_with(steady)).any()  # flat out at top speed
    assert not R.frozen(*lap_with([80] * 20, throttle=30)).any()  # pit lane
    assert not R.frozen(*lap_with([120, 95, 95, 95, 95, 96, 99, 110], throttle=0)).any()  # the slowest part of a corner
    assert not R.frozen(*lap_with([310, 312, 312, 312, 290, 250], throttle=[100, 100, 100, 100, 0, 0])).any()  # steady, then normal braking
    assert not R.frozen(*lap_with(steady, rpm=[1, 2, 5, 5, 5, 5, 5, 6, 7, 8])).any()  # a repeated message, but the next one agrees
    assert R.frozen(*lap_with([200, 230, 230, 230, 256, 262], rpm=[1, 2, 2, 2, 3, 4])).any()  # a repeated message, and the car was speeding up
    assert R.frozen(*lap_with([250, 245, 245, 245, 245, 180], throttle=[100, 104, 104, 104, 104, 90])).any()  # the source had no data
    assert R.frozen(*lap_with([250, 260, 260, 260, 180, 170])).any()  # more than any car can brake


def test_every_driver_and_team_in_the_app_has_an_entry():
    grid = json.loads((ROOT / "web" / "src" / "lib" / "grid.json").read_text(encoding="utf-8"))
    data = ROOT / "web" / "public" / "data"
    shown = [r["id"] for r in json.loads((ROOT / "web" / "src" / "lib" / "races.json").read_text(encoding="utf-8"))]
    seen = [(d["year"], x["code"], x["team"], int(x["number"])) for f in (data / "races" / f"{i}.json" for i in shown)
            for d in [json.loads(f.read_text(encoding="utf-8"))] for x in d["drivers"]]
    only_a_map = {r["circuit"] for r in json.loads((data / "rain.json").read_text(encoding="utf-8"))["races"]} - set(shown)  # the rain page shows no driver of these
    seen += [(d["year"], d["lap"]["driver"], d["lap"]["team"], None) for f in FILES if f.stem not in only_a_map for d in [json.loads(f.read_text(encoding="utf-8"))]]
    assert len(seen) > 80
    for y, code, team, number in seen:
        season = grid[str(y)]
        assert team in season["teams"], (y, team)
        assert season["drivers"][code]["name"] and number in (None, season["drivers"][code].get("with", {}).get(team, season["drivers"][code]["number"]))
    for y, season in grid.items():
        codes = [x["code"] for x in season["teams"].values()]
        assert len(set(codes)) == len(codes) and all(len(c) <= 3 for c in codes), y


def test_holes_in_the_speed_are_found_and_rebuilt_from_positions():
    t = np.arange(0, 20, 0.12)
    true = np.round(200 + 90 * np.sin(t / 2))
    metres = np.concatenate([[0], np.cumsum((true[1:] + true[:-1]) / 2 * np.diff(t))]) / 3.6
    given = true.copy()
    hole = (t > 6) & (t < 8.5)
    a, b = np.flatnonzero(hole)[[0, -1]]
    given[a : b + 1] = np.interp(t[a : b + 1], [t[a - 1], t[b + 1]], [true[a - 1], true[b + 1]]) + 0.013
    start = t < 2.2  # no reading at the start of the lap either
    given[start] = np.linspace(120.4, true[~start][0], start.sum() + 1)[:-1] + 0.007
    real = ~hole & ~start
    found = R.holes(t, real)
    assert [(x, y) for *_, x, y in found] == [(False, True), (True, True)]
    back = R.rebuild(t, given, real, metres, np.arange(len(t)) % 2 == 0)
    assert np.array_equal(back[~hole & ~start], given[~hole & ~start])
    for part in (hole, start):
        assert np.abs(back[part] - true[part]).mean() < 0.35 * np.abs(given[part] - true[part]).mean()
