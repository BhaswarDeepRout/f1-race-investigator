"""Compare the finder with the incident times in FIA documents. The times are used here and nowhere else. Outcomes are not loaded."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import telemetry as tel

T = g.DATA / "tables"
n = tel.two_car_notes().merge(pd.read_parquet(T / "found.parquet"), on="id")
n = n.merge(pd.read_parquet(T / "incidents.parquet", columns=["id", "doc_path"]), on="id")
n = n.merge(pd.read_parquet(T / "docs.parquet", columns=["path", "incident_min"]).rename(columns={"path": "doc_path"}), on="doc_path", how="left")
n = n.merge(pd.read_parquet(T / "sessions.parquet", columns=["year", "event", "session", "offset_h"]), on=["year", "event", "session"])
n = n[n.incident_min.notna()]
local = n.note_time + pd.to_timedelta(n.offset_h, unit="h")
second = local.dt.hour * 3600 + local.dt.minute * 60 + local.dt.second
fia_s = n.note_s - (second - n.incident_min * 60)


def summary(found, ref):
    e = (found - ref).to_numpy(float)
    ok = np.isfinite(e)
    return dict(checked=len(e), found=int(ok.sum()), within_1_min=int((np.abs(e[ok]) <= 60).sum()),
                share_of_all=float((np.abs(e[ok]) <= 60).sum() / len(e)), share_of_found=float((np.abs(e[ok]) <= 60).mean()) if ok.any() else None,
                too_late=int((e[ok] > 60).sum()), too_early=int((e[ok] < -60).sum()))


delay = (n.note_s - fia_s) / 60
blind = n.why == "telemetry missing at the incident"
out = dict(finder=summary(n.found, fia_s), rejected_because_telemetry_was_missing=summary(n.candidate[blind], fia_s[blind]),
           by_kind={k: summary(n.found[m], fia_s[m]) for k, m in dict(turn_given=n.turns.map(len) > 0, no_turn=n.turns.map(len) == 0).items()},
           note_delay_minutes={str(q): round(float(np.percentile(delay, q)), 1) for q in (25, 50, 75, 100)})
if len(sys.argv) < 2:
    (g.ROOT / "results" / "finder_check.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
