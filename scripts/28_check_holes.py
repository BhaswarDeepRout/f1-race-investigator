"""How well are missing speeds rebuilt? Hide real readings in the fastest laps, fill the hole both ways, and compare with the truth."""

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

laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
rng, rows = np.random.default_rng(0), []
for race in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
    data = dict(list(pd.read_parquet(g.DATA / "races" / f"{race['id']}.parquet").groupby(["drv", "lap"])))
    line = np.load(g.DATA / "circuits" / f"{race['id']}.npy")
    official = json.loads((g.ROOT / "web" / "public" / "data" / "circuits" / f"{race['id']}.json").read_text(encoding="utf-8"))["length"]
    mine = laps[(laps.year == race["year"]) & (laps.event == t.event_key(race["year"], race["event"])) & (laps.session == "Race") & laps.clean].nsmallest(300, "time")
    for r in mine.itertuples():
        q = data.get((r.drv, r.lap))
        if q is None or q.x.isna().any():
            continue
        when, xy = q.t.to_numpy(), q[["x", "y"]].to_numpy(float)
        v, real = R.without_frozen(*(q[c].to_numpy(float) for c in ("t", "speed", "rpm", "throttle", "brake")))
        metres = np.maximum.accumulate(R.progress(C.project(line, xy / 10)[0], 1, 0, when, r.time)) * official
        measured = (np.abs(xy - np.round(xy)) < 1e-3).all(axis=1)
        there = R.holes(when, real)
        at = np.flatnonzero(real)
        for seconds in (0.8, 1.2, 1.6, 2, 2.5, 3, 4):
            a = rng.choice(at[at < np.searchsorted(when, when[-1] - seconds - 1)])
            b = at[np.searchsorted(when[at], when[a] + seconds)]
            if b - a < 4 or any(when[x] < when[b] and when[y] > when[a] for x, y, *_ in there):
                continue  # the truth is not known here
            h = np.arange(a + 1, b)
            straight, left = v.copy(), real.copy()
            straight[h] = np.interp(when[h], [when[a], when[b]], [v[a], v[b]])
            left[h] = False
            built = R.rebuild(when, straight, left, metres, measured, longest=0.5)

            def lost(y, a=a, b=b, v=v, when=when):
                far = np.sum((y[a + 1 : b + 1] + y[a:b]) / 2 * np.diff(when[a : b + 1])) - np.sum((v[a + 1 : b + 1] + v[a:b]) / 2 * np.diff(when[a : b + 1]))
                return abs(far) / v[a : b + 1].mean()

            rows.append(dict(seconds=seconds, falling=bool(v[a] - v[b] >= R.FALLING), straight=np.abs(straight[h] - v[h]).mean(),
                             rebuilt=np.abs(built[h] - v[h]).mean(), straight_time=lost(straight), rebuilt_time=lost(built)))
d = pd.DataFrame(rows).groupby(["falling", "seconds"]).agg(cases=("straight", "size"), straight_kmh=("straight", "mean"), rebuilt_kmh=("rebuilt", "mean"),
                                              straight_time_s=("straight_time", "mean"), rebuilt_time_s=("rebuilt_time", "mean")).round(3)
d.reset_index().to_json(g.ROOT / "results" / "speed_holes.json", orient="records", indent=1)
print(d.to_string())
