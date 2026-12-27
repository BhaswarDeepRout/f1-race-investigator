"""The checks of driver or car and of the rain switch point. Writes results/drivercar_check.json and results/rain_check.json.

    python scripts/98_driver_and_rain_checks.py dev [name]    the same code on older seasons, saved as results/<name>_dev.json
    python scripts/98_driver_and_rain_checks.py [name]        on 2024 and 2025
"""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small matrices: more threads only get in each other's way
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import drivercar as D
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import rain as R
from f1ri import text as t

APP = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
DEV = "dev" in sys.argv
ROUNDS = 4000
MONACO = "2025 monaco-grand-prix"


def ranged(v, digits=3):
    """One figure a case, with a 95% range from drawing whole cases again."""
    v = np.asarray(v, float)
    if not len(v):
        return None
    s = v[np.random.default_rng(0).integers(0, len(v), (ROUNDS, len(v)))].mean(1)
    return dict(value=round(float(v.mean()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)), digits))


def write(name, data):
    print(name, json.dumps(data, ensure_ascii=False, indent=1))
    (g.ROOT / "results" / f"{name}_{'dev' if DEV else 'check'}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def drivercar():
    years = range(2019, 2024) if DEV else range(2024, 2026)
    pace = pd.read_parquet(g.DATA / "shared" / "season_pace.parquet")
    assert pace.year.max() <= 2025, "2026 is locked"
    d = D.table(pace[pace.year <= max(years)])
    app = tuple(f"{y} {e}" for y, e in APP)

    def score(d):
        z = D.new_pairs(d, years, app)
        k = z[z.ok]
        miss = {c: (k.real - k[c]).abs() for c in ("says", "old")} | dict(equal=k.real.abs()) if len(k) else {}
        return z, dict(pairs=len(k), miss={c: round(float(v.mean()), 3) for c, v in miss.items()}, gain=ranged(miss["equal"] - miss["says"]) if len(k) else None,
                       gain_on_old=ranged(miss["old"] - miss["says"]) if len(k) else None,
                       list=[dict(a=r.a, b=r.b, year=int(r.year), team=r.team, races=int(r.races), real=round(r.real, 3), says=round(r.says, 3), old=round(r.old, 3)) for r in k.itertuples()])

    z, out = score(d)
    out["new_pairs_in_all"] = len(z)
    out["not_known"] = int(sum(min(x) < D.KNOWN for x in z.known))
    out["least"] = 10
    out["without_monaco_2025"] = {k: v for k, v in score(d[d.race != MONACO].reset_index(drop=True))[1].items() if k != "list"}
    # Every pair of teammates on the day, from the races before it. Most of them had raced together before.
    G, days, seen = D.gaps(d), {}, set()
    for race, q in G[G.year.isin(years)].groupby("race"):
        before = d[d.date < q.date.iloc[0]]
        f = D.parts(before)["driver"]
        q = q[q.a.isin(f) & q.b.isin(f)]
        says = q.a.map(f) - q.b.map(f)
        days[race] = dict(pairs=len(q), miss=float((q.gap - says).abs().mean()), equal=float(q.gap.abs().mean()))
        seen.add(race)
    unseen = [v for k, v in days.items() if k not in app]
    out["same_day"] = dict(races=len(unseen), pairs=sum(v["pairs"] for v in unseen), miss=round(np.mean([v["miss"] for v in unseen]), 3),
                           equal=round(np.mean([v["equal"] for v in unseen]), 3), gain=ranged([v["equal"] - v["miss"] for v in unseen]))
    out["app"] = {APP[k]: {a: round(b, 3) for a, b in days[f"{k[0]} {k[1]}"].items()} if f"{k[0]} {k[1]}" in days else dict(wet=True) for k in APP if not DEV}
    write("drivercar", out)


def rain():
    years = range(2018, 2024) if DEV else range(2024, 2026)
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.session == "Race") & laps.year.isin(years)]
    rows, app, changes = [], {}, []
    for (y, e), q in laps.groupby(["year", "event"]):
        q = q.reset_index(drop=True)
        if (R.tyre(q.compound) != "S").sum() < 20 and (y, e) not in APP:
            continue
        here = [R.switch(q, *c) for c in R.changes(q)]
        here = [dict(race=f"{y} {e}", **{k: c[k] for k in ("at", "old", "new", "point", "low", "high", "known", "why_not", "laps")}) for c in here]
        r = R.held_out(q)
        plain = R.held_out(q, driver=1e-6)
        one = dict(race=f"{y} {e}", changes=len(here), measured=int(r["at"].nunique()) if len(r) else 0, pairs=len(r))
        if len(r):
            one |= dict(right=round(float((r.says == r.real).mean()), 3), most=round(float((r.most == r.real).mean()), 3), driver_left_in=round(float((plain.says == plain.real).mean()), 3))
        if (y, e) in APP:
            app[APP[y, e]] = one | dict(list=here)
        else:
            rows.append(one)
            changes += here
    m = [r for r in rows if r["pairs"]]
    write("rain", dict(races=len(rows), changes=len(changes), races_measured=len(m), changes_measured=sum(r["measured"] for r in m), least=10, pairs=sum(r["pairs"] for r in m),
                       right=ranged([r["right"] for r in m]), most=ranged([r["most"] for r in m]), driver_left_in=ranged([r["driver_left_in"] for r in m]),
                       gain=ranged([r["right"] - r["most"] for r in m]),
                       with_switch_point=sum(c["why_not"] is None for c in changes), each=rows, list=changes, app=app))


for name, f in dict(drivercar=drivercar, rain=rain).items():
    if name in sys.argv or not {"drivercar", "rain"} & set(sys.argv):
        f()
