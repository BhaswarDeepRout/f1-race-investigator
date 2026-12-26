"""Work out the telemetry of every lap in the trace files again from the source, without packing it, so that the website's own code can be compared with it.

The result stays outside the repo. `web/src/lib/traces.test.ts` and `web/tools/check-traces.mjs` read it. For each of the points in a trace it holds the speed that should
have been saved, the raw reading of the source where nothing was missing there (else null), and the time since the start of the lap.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import gitstore as g
from f1ri import replay as R
from f1ri import text as t

RACES = g.ROOT / "web" / "public" / "data" / "races"
OUT = g.DATA / "shared" / "trace-source"
OUT.mkdir(exist_ok=True)
laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
app = json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8"))
for race in app + json.loads((g.ROOT / "configs" / "check_races.json").read_text(encoding="utf-8"))["races"]:
    if race in app:
        saved = json.loads((RACES / f"{race['id']}-traces.json").read_text(encoding="utf-8"))
    else:  # the ghosts from the other season
        saved = json.loads((RACES.parent / "ghosts" / f"{race['same_circuit_as']}.json").read_text(encoding="utf-8"))["then"]
        saved["laps"] = {c: [x] for c, x in saved["laps"].items()}
    official = json.loads((RACES.parent / "circuits" / f"{race['id']}.json").read_text(encoding="utf-8"))["length"]
    mine = laps[(laps.year == race["year"]) & (laps.event == t.event_key(race["year"], race["event"])) & (laps.session == "Race")].set_index(["drv", "lap"])
    line = np.load(g.DATA / "circuits" / f"{race['id']}.npy")
    want = pd.MultiIndex.from_tuples([(d, r["lap"]) for d, rows in saved["laps"].items() for r in rows])
    data = pd.read_parquet(g.DATA / "races" / f"{race['id']}.parquet").set_index(["drv", "lap"])
    data = data[data.index.isin(want) & data.x.notna() & data.y.notna()]
    out, grid = {}, np.arange(R.SAMPLES) / (R.SAMPLES - 1)
    for (drv, lap), d in data.groupby(level=[0, 1]):
        q = R.lap_trace(d, C.project(line, d[["x", "y"]].to_numpy(float) / 10)[0], mine.loc[(drv, lap)], saved["sectors"], official)
        p, raw = q["places"], d.speed.to_numpy(float)
        keep = np.r_[True, np.diff(p) > 0]
        same = np.interp(grid, p[keep], (np.abs(q["filled"] - raw) > 1e-6).astype(float)[keep]) == 0
        plain = np.interp(grid, p[keep], raw[keep])
        out[f"{drv} {lap}"] = dict(speed=np.round(q["speed"], 3).tolist(), raw=[round(float(a), 3) if s else None for a, s in zip(plain, same)],
                                   time=np.round(np.interp(grid, p[keep], d.t.to_numpy()[keep]), 4).tolist())
    assert len(out) == len(want)
    (OUT / f"{race['id']}.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(race["id"], len(out), "laps")
