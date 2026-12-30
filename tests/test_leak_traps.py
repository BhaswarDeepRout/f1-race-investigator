"""One test for each leak trap named in the plan for Milestone 2."""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from f1ri import features as F
from f1ri import gitstore as g
from f1ri import inputs as I
from f1ri import telemetry as tel

ROOT = Path(__file__).resolve().parents[1]
FOUND, NOTE = 900.0, 1080.0
STATUS = dict(Time=[0.0, 1200.0], Status=["1", "4"])
RAIN = [(0.0, False), (1100.0, True)]


def car(offset, slow_at=None):
    """A car on a circular 5 km track with a slow corner. It can also slow down once."""
    tm = np.arange(0, 1400, 0.25)
    v = np.full(len(tm), 55.0) - 25 * np.exp(-((((tm % 90) - 0) / 4) ** 2)) - 25 * np.exp(-((((tm % 90) - 90) / 4) ** 2))
    if slow_at:
        v = np.where((tm > slow_at) & (tm < slow_at + 10), v * 0.3, v)
    s = np.cumsum(v) * 0.25 * (5000 / (v[: 90 * 4].sum() * 0.25)) + offset
    ang, r = s / 5000 * 2 * np.pi, 5000 / (2 * np.pi)
    return np.column_stack([tm, tm // 90 + 1, 10 * r * np.cos(ang), 10 * r * np.sin(ang), v * 3.6, 100 + 0 * tm, (v < 45) * 1.0])


def raw_laps(**late):
    """Published lap file of both cars. `late` changes laps that end after the note."""
    rows = []
    for d, pos in (("AAA", 5), ("BBB", 6)):
        for lap in range(1, 16):
            end = lap * 90.0
            r = dict(drv=d, lap=lap, lST=end - 90, sesT=end, compound="HARD", life=lap, pos=pos, pin="None", pout="None",
                     pb=False, iacc=True, status="1", **{"del": False, "delR": "None"})
            rows.append(r | (late if end > NOTE else {}))
    return {k: [r[k] for r in rows] for k in rows[0]}


def measure(a=None, b=None, laps=None, status=STATUS, rain=RAIN):
    a, b = car(0, slow_at=FOUND) if a is None else a, car(20) if b is None else b
    return F.telemetry_features(a, b, FOUND, NOTE, tel.lap_table(laps or raw_laps()), ["AAA", "BBB"], status, rain, "Race")


def test_features_show_the_incident():
    f = measure()
    assert f["metres_lost_after_hi"] > 100 and f["no_usual_laps"] == 0 and f["tyre_age_hi"] in (10, 11)


def test_nothing_after_the_note_is_used():
    a, b = car(0, slow_at=FOUND), car(20)
    for x in (a, b):
        x[x[:, 0] > NOTE, 2:] = 12345
    changed = measure(a, b, status=dict(Time=[0.0, 1200.0], Status=["1", "5"]), rain=[(0.0, False), (1100.0, False)])
    assert changed == measure()


def test_trap_missing_telemetry_file():
    """Without the files of the laps after the incident, every input stays the same."""
    a, b = car(0, slow_at=FOUND), car(20)
    late = FOUND + F.AROUND
    assert measure(a[a[:, 0] <= late], b) == measure(a, b[b[:, 0] <= late]) == measure()
    # readings that stop early must not look like a parked car
    early = measure(a, b[b[:, 0] <= FOUND + 8])
    assert early["metres_lost_after_lo"] < 60


def test_trap_missing_file_as_an_input():
    ok = pd.DataFrame([measure()]).assign(id="x")
    I.check_features(ok)
    for name in ("file_missing", "fia_minute", "minutes_to_outcome", "status", "del", "n_later_messages"):
        with pytest.raises(I.LeakError):
            I.check_features(ok.assign(**{name: 1}))
    with pytest.raises(I.LeakError):
        I.check_features(ok.assign(closest_m=np.nan))


def test_trap_lap_columns_that_can_change_later():
    assert not {"del", "delR", "iacc", "pb", "status"} & set(tel.LAP_COLUMNS)
    raw = raw_laps()
    raw |= {"del": [True] * 30, "delR": ["TRACK LIMITS"] * 30, "iacc": [False] * 30, "pb": [True] * 30, "status": ["4"] * 30}
    assert not {"del", "delR", "iacc", "pb", "status"} & set(tel.lap_table(raw).columns)
    assert measure(laps=raw) == measure()


def test_trap_laps_that_ended_after_the_note():
    assert measure(laps=raw_laps(pos=20, sesT=9999.0)) == measure()
    before = raw_laps()
    before["pos"] = [9 if d == "AAA" and FOUND <= e <= NOTE else p for d, e, p in zip(before["drv"], before["sesT"], before["pos"])]
    assert measure(laps=before)["places_lost"] == 4  # a lap that ended before the note does count


def test_trap_document_times_later_messages_and_time_to_outcome():
    """The code that finds and measures incidents never mentions a column holding one of these."""
    words = r"incident_min|doc_path|doc_text|rcm_time|rcm_text|outcome_time|\.group\b|\"group\"|\"outcome\"|\"status\"\]|docs\.parquet"
    files = ["src/f1ri/telemetry.py", "src/f1ri/finder.py", "src/f1ri/features.py", "scripts/09_fetch_pairs.py", "scripts/10_find_incidents.py", "scripts/13_features.py"]
    for f in files:
        assert not re.search(words, (ROOT / f).read_text(encoding="utf-8")), f
    assert not {"outcome", "group", "status", "source", "rcm_time", "doc_path"} & set(tel.NOTE_COLUMNS)


def test_both_cars_are_treated_the_same():
    a, b = car(0, slow_at=FOUND), car(20)
    assert measure(a, b) == pytest.approx(measure(b, a))


saved = g.DATA / "tables" / "features.parquet"


@pytest.mark.skipif(not saved.exists(), reason="needs the local data, which is not in the repository")
def test_saved_features_are_clean():
    f = pd.read_parquet(saved)
    I.check_features(f)
    assert f.id.is_unique and set(f.id) <= set(tel.two_car_notes().id)
