"""Pit crew and strategy: time in the pit lane by team, for normal stops only.

    python scripts/54_pit_lane.py settings   how strongly a team's average is pulled towards the field, on 2022 and 2023
    python scripts/54_pit_lane.py check      does a team's average so far this season predict its next race better than the field average? 2024 and 2025
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pits as S
from f1ri import text as t

OUT = g.DATA / "shared" / "normal_stops.parquet"


def build():
    stops, laps = (pd.read_parquet(g.DATA / "shared" / f"{n}.parquet") for n in ("pit_stops", "laps"))
    rcm, ses = S.with_keys(pd.read_parquet(g.DATA / "tables" / "rcm.parquet")), pd.read_parquet(g.DATA / "tables" / "sessions.parquet")
    zero = {(r.year, t.event_key(r.year, r.event)): pd.Timestamp(r.t0) for r in ses[ses.session == "Race"].itertuples()}
    first = laps[(laps.session == "Race") & (laps.year >= 2022)].groupby(["year", "event"]).lST.min()
    order = sorted(first.index, key=lambda k: (k[0], zero[k] + pd.Timedelta(seconds=float(first[k]))))
    out = [S.race_stops(y, e, stops, laps, rcm, zero).assign(round=n) for n, (y, e) in enumerate(order)]
    d = pd.concat(out, ignore_index=True)
    d.to_parquet(OUT)
    return d


def ahead(d, years, hold, leave=()):
    """Each team's middle stop of the season so far, against its next race."""
    rows = []
    good = d[d.over.notna() & d.year.isin(years)]
    for (y, team), q in good.groupby(["year", "team"]):
        for n, now in q.groupby("round"):
            past, event = q.over[q["round"] < n], now.event.iloc[0]
            if len(past) >= 4 and (y, event) not in leave:
                rows.append(dict(race=f"{y} {event}", team=team, real=float(now.over.median()), guess=S.pulled(past, hold), stops=len(now)))
    return pd.DataFrame(rows)


def ranged(v, race, rounds=10_000):
    m = v.groupby(race).mean().to_numpy()
    s = m[np.random.default_rng(0).integers(len(m), size=(rounds, len(m)))].mean(1)
    return dict(value=round(float(m.mean()), 3), low=round(float(np.quantile(s, 0.025)), 3), high=round(float(np.quantile(s, 0.975)), 3))


if __name__ == "__main__":
    d = build()
    if sys.argv[1] == "settings":
        q = d[d.year.isin([2022, 2023])]
        print(q.why_not.replace("", "normal").value_counts().to_string())
        for hold in (0, 2, 4, 8, 16, 32, 64):
            a = ahead(d, [2022, 2023], hold)
            print(hold, len(a), "miss", round((a.guess - a.real).abs().groupby(a.race).mean().mean(), 4), "field average", round(a.real.abs().groupby(a.race).mean().mean(), 4))
        print(q[q.over.notna()].groupby(["year", "team"]).over.agg(["mean", "median", "size"]).round(2).to_string())
    else:
        app = {(r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
        a = ahead(d, [2024, 2025], S.HOLD, app)
        q = d[d.year.isin([2024, 2025])]
        out = dict(races=int(a.race.nunique()), team_races=len(a), stops=int(a.stops.sum()), left_out=q.why_not[q.why_not != ""].value_counts().to_dict(), normal=int(q.over.notna().sum()),
                   miss_s=ranged((a.guess - a.real).abs(), a.race), miss_field_average_s=ranged(a.real.abs(), a.race), better_by_s=ranged(a.real.abs() - (a.guess - a.real).abs(), a.race))
        (g.ROOT / "results" / "pit_check.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(out, indent=1))
