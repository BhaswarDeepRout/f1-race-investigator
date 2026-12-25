import json
from pathlib import Path

import numpy as np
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


@pytest.mark.parametrize("f", FILES, ids=lambda f: f.stem)
def test_every_circuit_has_the_official_length_and_corners_on_the_line(f):
    d = json.loads(f.read_text(encoding="utf-8"))
    p = np.array(d["points"]).reshape(-1, 2)
    assert abs(C.closed_length(p) / d["length"] - 1) < 0.02
    row = next(r for r in json.loads((ROOT / "results" / "circuits.json").read_text()) if r["id"] == d["id"])
    assert row["worst_corner_m"] <= C.CORNER_NEAR and len(d["corners"]) == row["corners"] and row["corners"] >= 9
    assert d["year"] <= 2025
