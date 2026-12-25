"""Audit after scoring: does `no_usual_laps` ever mean something other than "too few earlier laps"? Changes no input and no score."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import features as F
from f1ri import gitstore as g
from f1ri import telemetry as tel

T = g.DATA / "tables"
d = pd.read_parquet(T / "found.parquet").dropna(subset="found").merge(pd.read_parquet(T / "features.parquet", columns=["id", "no_usual_laps"]), on="id")
d = d[d.no_usual_laps == 1].merge(tel.two_car_notes()[["id", "year", "lap"]], on="id")
scored = set(pd.read_parquet(T / "telemetry_test_rows.parquet", columns=["id"]).id)
group = pd.read_parquet(T / "incidents.parquet", columns=["id", "group"]).set_index("id").group
rows = []
for r in d.itertuples():
    z = np.load(tel.CACHE / f"{r.id}.npz")
    end = min(r.found + F.AROUND, r.note_s)
    cars = [z[k][z[k][:, 0] <= end] for k in ("car0", "car1")]
    reasons, laps = [], []
    for c in cars:
        a = F._track(c, max(min(x[0, 0] for x in cars), r.found - 1800), end)
        k = min(int(round((r.found - a[0, 0]) * F.HZ)), len(a) - 1)
        known = np.flatnonzero(np.isfinite(a[:, 1]))
        k = int(known[np.argmin(np.abs(known - k))])
        laps.append(int(c[np.searchsorted(c[:, 0], r.found) - 1, 1]))
        if F._against_usual(a, r.found) is None:
            n = len(F._earlier_passes(a, k))
            stops = bool(c[-1, 0] < end - 1)
            reasons.append("fewer than 2 earlier passes" if n < 2 else "readings stop" if stops else "earlier or current pass unusable")
    rows.append(dict(id=r.id, race_lap=max(laps), reasons=sorted(set(reasons)), scored=r.id in scored, group=group[r.id]))
q = pd.DataFrame(rows)
q["why"] = q.reasons.str.join(" and ")
q["early"] = q.race_lap <= 3
print(q[~q.early].drop(columns="reasons").to_string(max_colwidth=70))
out = dict(cases_with_flag=len(q), on_laps_1_to_3=int(q.early.sum()), later=int((~q.early).sum()), later_reasons=q[~q.early].why.value_counts().to_dict(),
           readings_stop=int(q.why.str.contains("readings stop").sum()), scored_later=q[~q.early & q.scored].group.value_counts().to_dict())
(g.ROOT / "results" / "no_usual_check.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
