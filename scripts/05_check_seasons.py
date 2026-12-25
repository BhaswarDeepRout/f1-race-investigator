"""Do early seasons use the same wording and have usable telemetry? Samples 20 two-car incidents per season."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import text as t

df = pd.read_parquet(g.DATA / "tables" / "incidents.parquet")
two = df[df.noted & (df.n_cars == 2) & df.session.isin(["Race", "Sprint"]) & ~df.note_has_outcome]


def files_for(r, tree):
    """Telemetry of both cars on the lap of the note and the one before."""
    out = []
    for _, code in t.CAR.findall(r.note):
        for lap in (r.lap, r.lap - 1):
            if lap >= 1:
                p = f"{r.event}/{r.session}/{code}/{int(lap)}_tel.json"
                out.append((p, tree.get(p)))
    return out


def season(y):
    tree = g.tree(str(y))
    rows = two[(two.year == y) & two.lap.notna()]
    have = [all(b for _, b in files_for(r, tree)) for r in rows.itertuples()]
    pick = rows[have].sample(min(20, sum(have)), random_state=0)
    want = {p: b for r in pick.itertuples() for p, b in files_for(r, tree)}
    g.fetch(str(y), list(want.values()))
    tel, keys = {}, set()
    for p, body in g.read_many(str(y), want):
        d = json.loads(body)
        d = d.get("tel", d)
        tel[p] = d
        keys |= set(d)
    rate, frozen, sane = [], [], []
    for r in pick.itertuples():
        for p, _ in files_for(r, tree):
            d = tel[p]
            tm = np.array(pd.to_numeric(pd.Series(d["time"]), errors="coerce"), float)
            sp = np.array(pd.to_numeric(pd.Series(d["speed"]), errors="coerce"), float)
            x, yy = (np.array(pd.to_numeric(pd.Series(d[k]), errors="coerce"), float) for k in ("x", "y"))
            rate.append(len(tm) / max(tm[-1] - tm[0], 1))
            sane.append(np.nanmax(sp) < 380 and np.isfinite(sp).mean() > 0.98 and np.isfinite(x).mean() > 0.98)
            frozen.append(np.mean((np.diff(x) == 0) & (np.diff(yy) == 0) & (sp[1:] > 50)))
    return y, dict(notes=int((df.noted & (df.year == y)).sum()), two_car_race_notes=int((two.year == y).sum()),
                   lap_known=float(two[two.year == y].lap.notna().mean()), files_present=float(np.mean(have)), sampled_incidents=len(pick),
                   sampled_laps=len(want), readings_per_s=float(np.median(rate)), sane_laps=float(np.mean(sane)),
                   frozen_position=float(np.mean(frozen))), sorted(keys)


g.check_disk(0.3)
with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(season, range(2018, 2026)))
n = df[df.noted]
word = n.groupby("year").agg(offence_stated=("offence_text", lambda s: float((s != "").mean())),
                             outcome_inside_note=("note_has_outcome", "mean"), linked=("group", lambda s: float(s.notna().mean())),
                             penalty_share=("group", lambda s: float((s == "penalty").sum() / s.notna().sum())))
tab = pd.DataFrame({y: r for y, r, _ in res}).T.join(word)
tab.index.name = "year"
tab.round(3).to_csv(g.ROOT / "results" / "season_check.csv")
print(tab.round(3).T.to_string())
print({y: k for y, _, k in res if y in (2018, 2025)})
print("same fields every season:", len({tuple(k) for *_, k in res}) == 1)
print(f"f1data {g.data_size_gb():.2f} GB")
