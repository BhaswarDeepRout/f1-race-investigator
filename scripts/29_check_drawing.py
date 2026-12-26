"""How much does smoothing change the drawn cars? The speed at which a car is drawn against the speed it really had, with and without smoothing."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import replay as R
from f1ri import text as t

RACES = g.ROOT / "web" / "public" / "data" / "races"
laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")


def smooth(a):
    b = a.copy()
    b[2:-2] = (a[:-4] + 2 * a[1:-3] + 3 * a[2:-2] + 2 * a[3:-1] + a[4:]) / 9
    return b


def curve(a, x):
    """The same curve as `drawn` in web/src/lib/replay.ts."""
    i = np.clip(np.floor(x).astype(int), 1, len(a) - 3)
    f, p0, p1, p2, p3 = x - i, a[i - 1], a[i], a[i + 1], a[i + 2]
    m1, m2 = np.minimum((p2 - p0) / 2, 3 * np.minimum(p1 - p0, p2 - p1)), np.minimum((p3 - p1) / 2, 3 * np.minimum(p2 - p1, p3 - p2))
    return (2 * f**3 - 3 * f**2 + 1) * p1 + (f**3 - 2 * f**2 + f) * m1 + (3 * f**2 - 2 * f**3) * p2 + (f**3 - f**2) * m2


out = {}
for race in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
    file = json.loads((RACES / f"{race['id']}.json").read_text(encoding="utf-8"))
    data = pd.read_parquet(g.DATA / "races" / f"{race['id']}.parquet")
    mine = laps[(laps.year == race["year"]) & (laps.event == t.event_key(race["year"], race["event"])) & (laps.session == "Race")]
    t0, plain, soft, moved = mine[mine.lap == 1].lST.min(), [], [], []
    for c in file["drivers"]:
        a = R.unpack(c["start"], c["moves"], file["length"]) * file["length"]
        q = data[data.drv == c["code"]].merge(mine[mine.drv == c["code"]][["lap", "lST", "pin", "pout"]], on="lap")
        q = q[q.pin.isna() & q.pout.isna() & (q.lap > 1)]
        if len(q) < 1000:
            continue
        when = (q.lST + q.t - t0).to_numpy()
        order = np.argsort(when)
        when, v = when[order], q.speed.to_numpy(float)[order]
        x = np.arange(200, min(c["until"] - 5, 3000), 1 / 30)
        x = x[np.abs(when[np.clip(np.searchsorted(when, x), 0, len(when) - 1)] - x) < 0.5]
        real, b = np.interp(x, when, v), smooth(a)
        line = np.arange(len(a)) / R.HZ
        plain.append(np.sqrt(np.mean(((np.interp(x + 1 / 60, line, a) - np.interp(x - 1 / 60, line, a)) * 30 * 3.6 - real) ** 2)))
        soft.append(np.sqrt(np.mean(((curve(b, (x + 1 / 60) * R.HZ) - curve(b, (x - 1 / 60) * R.HZ)) * 30 * 3.6 - real) ** 2)))
        moved.append(np.mean(np.abs(curve(b, x * R.HZ) - np.interp(x, line, a))))
    out[race["id"]] = dict(drawn_speed_error_kmh=dict(straight_lines=round(float(np.mean(plain)), 1), smoothed=round(float(np.mean(soft)), 1)), moved_by_smoothing_m=round(float(np.mean(moved)), 1))
(g.ROOT / "results" / "drawing_checks.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
print(json.dumps(out))
