"""The files behind the five driver pages of batch 4: web/public/data/races/<race>-fingerprint.json, -similar.json, -perfect.json, -progress.json and -pressure.json."""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import fingerprint as P4
from f1ri import form as F
from f1ri import gitstore as g
from f1ri import levels as V
from f1ri import perfect as P
from f1ri import similar as Q
from f1ri import windows as W
from f1ri.laps import with_traffic

C, B = importlib.import_module("71_driver_checks"), importlib.import_module("111_round2_drivers")
write = importlib.import_module("66_incident_data").write
OUT = g.ROOT / "web" / "public" / "data" / "races"


def fingerprint(race, y, e):
    """The saved answers for every corner of this race: the three likeliest drivers, and one lap's speed and pedals for each driver and corner."""
    q, drivers, p = C.saved(y)
    rows = pd.read_parquet(g.DATA / "models" / f"corners-{y}.parquet")
    car = np.load(g.DATA / "models" / f"corners-{y}.npz")["car"]
    z = np.load(g.DATA / "points" / str(y) / f"{e}.npz")
    n, share = z["points"].shape[1], np.asarray(z["corners"], float)
    first = P4.corner_starts(z["corners"], n)
    at = [int(np.abs((share * n).astype(int) - (i + P4.BEFORE)).argmin()) for i in first]
    corners = [dict(name=str(z["names"][k]), at=float(share[k]), start=float(i / n), end=float((i + W.WINDOW) / n)) for k, i in zip(at, first)]
    here, answers = np.flatnonzero(q.event == e), {}
    for i in here:
        r, c = q.iloc[i], p["network"][i]
        top = c.argsort()[::-1][:3]
        answers.setdefault(r.driver, []).append([int(r.lap), int(r.corner), *(v for k in top for v in (drivers[k], round(float(c[k]), 3))), round(float(c[drivers.index(r.driver)]), 3)])
    traces, mine = {}, rows[rows.event == e]
    for (d, c), v in mine.groupby(["driver", "corner"]):
        i = v.index[len(v) // 2]
        x = car[i]
        traces.setdefault(d, {})[int(c)] = dict(lap=int(v.lap[i]), speed=[round(float(a)) for a in x[0]], throttle=[round(float(a)) for a in np.clip(x[1], 0, 100)], brake=[int(a > 0.5) for a in x[2]])
    write(race, "fingerprint", dict(learned=list(P4.SEASONS[y]), drivers=drivers, before=P4.BEFORE, step=W.STEP_M, corners=corners, answers=answers, traces=traces,
                                    new=sorted(set(mine.driver) - set(drivers))))
    return len(here)


def similar(race, y, e):
    v, info, _ = C.shown_laps(race)
    ok = Q.allowed(info)
    d = Q.distances(Q.without_field(v, info))
    m, out = Q.nearest(d, ok), {}
    for i, r in enumerate(info.itertuples()):
        if ok[i].sum() >= Q.LEAST:
            out.setdefault(r.drv, {})[int(r.lap)] = dict(usual=float(np.median(d[i][ok[i]])), of=int(ok[i].sum()), near=[[info.drv[k], int(info.lap[k]), round(float(d[i, k]), 2)] for k in m[i]])
    write(race, "similar", dict(around=Q.AROUND, laps=out), 2)
    same = sum(q["near"][0][1] == n for v in out.values() for n, q in v.items())
    return dict(laps=len(info), closest_on_the_same_lap=same)


def perfect(race, y, e):
    laps, out = P.on_track(C.race_table()), {}
    for session, d in (("Qualifying", P.session_laps(y, "Qualifying", [e])), ("Race", laps[(laps.year == y) & (laps.event == e)])):
        rows = []
        for c, q in d.groupby("drv"):
            b = P.best(q)
            if b:
                gone = q.set_index("lap").deleted.to_dict() if "deleted" in q else {}
                rows.append(dict(code=c, **b, deleted=[bool(gone.get(n, False) is True) for n in b["laps"]]))
        out[session] = sorted(rows, key=lambda r: r["real"])
    write(race, "perfect", dict(sectors=json.loads((OUT / f"{race}-traces.json").read_text(encoding="utf-8"))["sectors"], sessions=out))
    return {k: len(v) for k, v in out.items()}


DRAWS = 400


def expected(v, r, weight):
    """The gap to this season's teammates that the levels `v` say."""
    w = np.array([weight[r.drv, m] for m in r.mates], float)
    level = {c: x[-1] for c, x in v.items()}
    return level.get(r.drv, 0.0) - float(np.dot(w, [level.get(m, 0.0) for m in r.mates]) / w.sum())


def progress(race, y, e):
    """Two things from the model that was checked: each season as the seasons before it say, and the change of a driver's level, with a range from drawing whole races again."""
    pace = pd.read_parquet(g.DATA / "shared" / "form_pace.parquet")
    pace = pace[pace.year <= y]
    use = json.loads((g.ROOT / "results" / "round2_drivers_choice.json").read_text(encoding="utf-8"))["progress"]
    use, p, years = {k: use[k] for k in ("base", "drift", "noise")}, B.gaps(pace), sorted(int(v) for v in pace.year.unique())
    path, before = V.paths(p, years, **use), {t: V.paths(p, [v for v in years if v < t], **use) for t in years[1:]}
    rng, by, drawn = np.random.default_rng(0), {t: [q for _, q in v.groupby("event")] for t, v in pace[pace.drv < pace.mate].groupby("year")}, []
    for _ in range(DRAWS):
        drawn.append(V.paths(B.gaps(pd.concat([v[k] for v in by.values() for k in rng.integers(len(v), size=len(v))])), years, **use))
    weight = pace.groupby(["year", "drv", "mate"]).size()
    s, now, out = F.seasons(pace), pace[(pace.year == y) & (pace.event == e)], {}
    day = pace.date[(pace.year == y) & (pace.event == e)].iloc[0]
    for c in sorted(set(C.race_table().query("year == @y and event == @e").drv)):
        own = s[s.drv == c].sort_values("year")
        earlier = pace[(pace.year == y) & (pace.drv == c) & (pace.date < day)].groupby("mate").gap.median().to_dict()
        here = [dict(mate=r.mate, gap_s=r.gap_s, gap=r.gap, laps=r.laps, before=earlier.get(r.mate)) for r in now[now.drv == c].itertuples()]
        shown = [dict(year=int(r.year), gap=r.gap, low=r.low, high=r.high, races=int(r.races), mates=r.mates,
                      said=expected(before[r.year], r, weight[r.year]) if r.year in before and (own.year < r.year).sum() >= 3 else None) for r in own.itertuples()]
        change = None
        if len(own) >= 2 and own.year.iloc[-1] == y:
            a, b = (years.index(int(v)) for v in (own.year.iloc[0], own.year.iloc[-1]))
            v = [d[c][b] - d[c][a] for d in drawn if c in d]
            change = dict(since=years[a], value=path[c][b] - path[c][a], low=float(np.quantile(v, 0.025)), high=float(np.quantile(v, 0.975)))
        out[c] = dict(seasons=shown, change=change, here=here)
    write(race, "progress", dict(least=F.RACES, used=F.USED, drivers=out))
    return len(out)


def pressure(race, y, e):
    c = pd.read_parquet(g.DATA / "shared" / "form_change.parquet")
    c = c[c.year == y]
    d = C.race_table()
    d = d[(d.year == y) & (d.event == e)]
    road = with_traffic(d)
    road["chaser"], road["gap"] = road.drv.shift(-1), road.lST.shift(-1) - road.lST
    close = road[(road.gap < F.CLOSE) & road.clean]
    team, out = d.groupby("drv").team.first(), {}
    for k in team.index:
        kinds = {}
        for kind in F.KINDS:
            q = c[(c.drv == k) & (c.kind == kind)]
            here = q[q.event == e]
            season = q.groupby("event").change.mean()
            least = F.RAINY if kind == "rain" else F.RACES
            kinds[kind] = dict(here=float(here.change.mean()) if len(here) else None, laps=int(here.laps.sum()), races=len(season),
                               season=dict(zip(("change", "low", "high"), F.spread(season))) if len(season) >= least else None)
        out[k] = dict(mate=next((o for o in team.index if o != k and team[o] == team[k]), None), kinds=kinds,
                      close=[[int(r.lap), r.chaser, round(float(r.gap), 3), round(float(r.gap / r.time), 5)] for r in close[close.drv == k].itertuples()])
    field = {kind: dict(here=float(v.mean()) if len(v := c[(c.kind == kind) & (c.event == e)].change) else None,
                          season=float(c[c.kind == kind].groupby("event").change.mean().mean())) for kind in F.KINDS[:2]}
    write(race, "pressure", dict(close=F.CLOSE, last=F.LAST, such=F.SUCH, races=F.RACES, rainy=F.RAINY, field=field, drivers=out))
    return len(out)


if __name__ == "__main__":
    for race, (y, e) in C.APP.items():
        print(race, {f.__name__: f(race, y, e) for f in (fingerprint, similar, perfect, progress, pressure)})
