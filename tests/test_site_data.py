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
