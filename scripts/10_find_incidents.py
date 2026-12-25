"""Find the moment of each two-car incident. No outcome, document or later message is read here."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import finder
from f1ri import gitstore as g
from f1ri import telemetry as tel

notes = tel.two_car_notes()
rows = []
for y, grp in notes.groupby("year"):
    paths = sorted({f"{r.event}/{r.session}/corners.json" for r in grp.itertuples()})
    corners = tel.read_json(str(y), g.tree(str(y)), paths)
    for r in grp.itertuples():
        z = np.load(tel.CACHE / f"{r.id}.npz")
        pts = finder.corner_points(corners.get(f"{r.event}/{r.session}/corners.json"), r.turns)
        rows.append(dict(id=r.id, note_s=float(z["note_s"]), **finder.find(z["car0"], z["car1"], float(z["note_s"]), pts, r.note)))
df = pd.DataFrame(rows)
df.to_parquet(g.DATA / "tables" / "found.parquet")
print(len(df), "notes,", int(df.found.notna().sum()), "found")
print(df.why[df.why != ""].value_counts().to_string())
