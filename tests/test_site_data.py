"""The page data of every race in the app: a browser must be able to read each file, and no lap may be without a real speed."""

import base64
import json
from pathlib import Path

import numpy as np
import pytest

from f1ri.replay import STEP

DATA = Path(__file__).resolve().parents[1] / "web" / "public" / "data"
RACES = [r["id"] for r in json.loads((DATA.parents[1] / "src" / "lib" / "races.json").read_text(encoding="utf-8"))]


def refuse(word):
    raise ValueError(f"{word} is not allowed in JSON: a browser stops at it")


@pytest.mark.parametrize("race", RACES)
def test_every_file_of_a_race_can_be_read_by_a_browser(race):
    files = list(DATA.rglob(f"{race}*.json"))
    assert len(files) > 25
    for f in files:
        json.loads(f.read_text(encoding="utf-8"), parse_constant=refuse)


@pytest.mark.parametrize("race", RACES)
def test_every_lap_with_a_speed_line_has_real_speeds(race):
    laps = json.loads((DATA / "races" / f"{race}-traces.json").read_text(encoding="utf-8"))["laps"]
    for code, rows in laps.items():
        for lap in rows:
            speed = np.frombuffer(base64.b64decode(lap["speed"]), "<u2")
            assert speed.max() * STEP > 200 and (speed * STEP < 20).mean() < 0.02, f"{code} lap {lap['lap']}"


@pytest.mark.parametrize("race", RACES)
def test_a_race_without_a_measured_safety_car_period_really_has_none(race):
    """The page says: no period began after lap 2 and ended before the flag."""
    if json.loads((DATA / "races" / f"{race}-safety.json").read_text(encoding="utf-8"))["periods"]:
        return
    film = json.loads((DATA / "races" / f"{race}.json").read_text(encoding="utf-8"))
    laps = [min(d["laps"]["end"][k] for d in film["drivers"] if len(d["laps"]["end"]) > k) for k in range(film["total_laps"])]
    slow = [i for i, s in enumerate(film["status"]) if "safety car" in s["status"] and not (i and "safety car" in film["status"][i - 1]["status"])]
    for i in slow:
        after = film["status"][i + 1 :]
        green = next((s["at"] for s in after if s["status"] in ("clear", "yellow")), laps[-1])
        assert film["status"][i]["at"] < laps[2] or green > laps[-3], f"{race}: {film['status'][i]}"


@pytest.mark.parametrize("race", RACES)
def test_deleted_laps_are_those_of_formula_1_drivers(race):
    """After practice in Italy 2025 the messages went on with Formula 3."""
    lib = DATA.parents[1] / "src" / "lib"
    grid, names = (json.loads((lib / f).read_text(encoding="utf-8")) for f in ("grid.json", "last-names.json"))
    laps = json.loads((DATA / "races" / f"{race}-limits.json").read_text(encoding="utf-8"))["laps"]
    assert {x["code"] for x in laps if not x["session"].startswith("Practice")} <= set(grid[race[:4]]["drivers"])
    assert {x["code"] for x in laps} <= set(grid[race[:4]]["drivers"]) | set(names)  # some drove in practice only
