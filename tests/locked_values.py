"""What the locked test itself computed for some races of 2026, worked out again from its own tables, for test_season_2026.py. It only reads them.

    python tests/locked_values.py 2026-miami ...        with the settings that 140_locked_test.py uses for its folder
"""

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
IDS, sys.argv = sys.argv[1:], [sys.argv[0], "check"]

import pandas as pd  # noqa: E402

from f1ri import chances as C  # noqa: E402
from f1ri import gitstore as g  # noqa: E402
from f1ri import steward as S  # noqa: E402

Y, EVENTS, L = 2026, {f"{i[5:]}-grand-prix": i for i in IDS}, importlib.import_module("140_locked_test")
out = {i: {} for i in IDS}

rows = L.part3().table("chain_pass", range(2019, Y + 1))
q = C.counted(rows[rows.year == Y])
q = q.assign(p=C.Passing(rows, Y).chance(q))
for e, d in q[q.event.isin(EVENTS)].groupby("event"):
    out[EVENTS[e]]["overtake"] = {f"{int(r.lap)} {r.front} {r.back}": float(r.p) for r in d.itertuples()}

rows = pd.read_parquet(g.DATA / "shared" / "chain_win.parquet")
now = rows[(rows.year == Y) & rows.event.isin(EVENTS)].reset_index(drop=True)
for e, d in now.assign(p=C.Winning(rows, Y).chance(now)).groupby("event"):
    out[EVENTS[e]]["turning"] = {c: v.sort_values("lap").p.astype(float).tolist() for c, v in d.groupby("drv")}

x = S.table(*(pd.read_parquet(g.DATA / "tables" / f"{n}.parquet") for n in ("incidents", "features")))
now = x[x.year == Y]
for r in now.assign(p=S.usual(x[x.year < Y], now.offence)[0]).itertuples():
    out.get(EVENTS.get(r.weekend.split(" ", 1)[-1], ""), {}).setdefault("stewards", {})[r.id] = float(r.p)

B = L.round2(Y)
s = B.settled("fit")
m = B.forecast_check("fit", dict(fit=s["setting"], without_circuit=s["without_circuit"]))[0].reset_index(names=["year", "event"])
for r in m[m.event.isin(EVENTS)].itertuples():
    out[EVENTS[r.event]]["fit"] = float(r.without_circuit)

T = importlib.import_module("56_tyres")
rows = pd.read_parquet(g.DATA / "shared" / "forecast_rows.parquet")
before, now = rows[rows.year < Y], rows[(rows.year == Y) & rows.event.isin(EVENTS)].reset_index(drop=True)
for e, d in now.assign(by=T.guess(T.learn(before), now)["no_tyres"]).groupby("event"):
    out[EVENTS[e]]["forecast"] = {f"{r.drv} {int(r.lap)} {int(r.h)}": float(r.by - r.last) for r in d.itertuples()}

print(json.dumps(out))
