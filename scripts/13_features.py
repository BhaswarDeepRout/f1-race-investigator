"""Measure every incident that was found. No outcome is read."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import features as F
from f1ri import gitstore as g
from f1ri import telemetry as tel

T = g.DATA / "tables"
notes = tel.two_car_notes().merge(pd.read_parquet(T / "found.parquet", columns=["id", "found", "note_s"]), on="id")
notes = notes[notes.found.notna()]
rows = []
for y, grp in notes.groupby("year"):
    names = ("session_laptimes", "session_info", "weather")
    raw = tel.read_json(str(y), g.tree(str(y)), sorted({f"{r.event}/{r.session}/{k}.json" for r in grp.itertuples() for k in names}))
    laps = {}
    for r in grp.itertuples():
        w = f"{r.event}/{r.session}/"
        if w not in laps:
            laps[w] = tel.lap_table(raw[w + "session_laptimes.json"])
        weather = raw[w + "weather.json"]
        z = np.load(tel.CACHE / f"{r.id}.npz")
        rows.append(dict(id=r.id, **F.telemetry_features(z["car0"], z["car1"], r.found, r.note_s, laps[w], r.drivers, raw[w + "session_info.json"]["track_status"],
                                                         list(zip(weather["wT"], weather["wR"])), r.session)))
df = pd.DataFrame(rows)
assert not df.isna().any().any()
df.to_parquet(T / "features.parquet")
print(len(df), "incidents measured")
print(df.drop(columns="id").describe(percentiles=[0.1, 0.5, 0.9]).T.drop(columns="count").round(2).to_string())
