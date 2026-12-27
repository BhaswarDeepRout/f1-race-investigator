"""Round 2, part 3: one change for each of the 20 features without a second round.

    python scripts/130_round2_part3.py choose [feature ...]   on 2018 to 2023 only; writes results/round2_part3_choices.json
    python scripts/130_round2_part3.py look [feature ...]     2024 and 2025 without the app's three races, once; writes results/round2_part3_look.json

Every feature gives one table: a row for each case, with how far each way of doing it is off (smaller is better). The ways that are only there to be beaten are named beside it.
Overtakes, the replay, the race report, the perfect lap and the safety car are checked against the speed of the car in 131_round2_own_speed.py, the race simulation in web/tools/check-tyres.mjs.
"""

import importlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import chances as H
from f1ri import compare as C
from f1ri import following as F
from f1ri import forecast as W
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pace as P
from f1ri import pits as S
from f1ri import replay as R
from f1ri import safety as Z
from f1ri import similar as Q
from f1ri import text as t
from f1ri import windows as V

APP = {f"{r['year']} {t.event_key(r['year'], r['event'])}": r["id"] for r in L.races("replay_races")}
KEEP, ROUNDS, WORKERS = g.DATA / "shared", 10_000, int(os.environ.get("TASKS", 2))
GRID = L.GRID
BELIEVE = (0.0, 0.25, 0.5, 0.75, 1.0)


def table(name, years):
    d = pd.read_parquet(KEEP / f"{name}.parquet")
    d = d[d.year.isin(years)]
    assert d.year.max() <= g.LAST, "2026 is locked"
    return d


def ranged(v, digits=4, seed=0):
    """Average of one figure for each case, with a 95% range from drawing whole cases again."""
    v = np.asarray(v, float)
    s = v[np.random.default_rng(seed).integers(len(v), size=(ROUNDS, len(v)))].mean(1)
    return dict(value=round(float(v.mean()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)), digits), cases=len(v))


def pooled(f, items):
    with ProcessPoolExecutor(WORKERS) as ex:
        return [r for r in ex.map(f, items) if r is not None]


def files(years):
    return [(y, f.stem) for y in years for f in sorted((g.DATA / "points" / str(y)).glob("*.npz"))]


# --- Laps as evenly spaced speeds -------------------------------------------------------------------------------------------------

def of_points(y, e):
    """The saved laps of one race: their rows in the lap table and their speeds at the places of laps.GRID. At most 10% of a lap may be missing."""
    z = np.load(g.DATA / "points" / str(y) / f"{e}.npz")
    d = table("laps", [y])
    d = L.with_traffic(d[(d.session == "Race") & (d.event == e)]).set_index(["drv", "lap"])
    rows = d.loc[list(zip(z["driver"], z["lap"]))].reset_index()
    raw = V.unpack(z["points"])
    ok = (np.isnan(raw[:, :, 0]).mean(1) <= R.LIMIT) & rows[["s1", "s2", "s3", "time"]].notna().all(axis=1).to_numpy()
    v = Q.speeds(z["points"][ok])
    at = (np.arange(v.shape[1]) + 0.5) / v.shape[1]
    v = np.stack([np.interp(GRID, at, x) for x in v])
    return rows[ok].reset_index(drop=True), v, z


def ends(rows, v, most=150):
    """Where the sectors end: the middle place at which the fastest laps, by their own speed, reached their official sector times."""
    k = np.argsort(rows.time.to_numpy())[:most]
    w = [C.unpinned(v[i], rows.time[i]) for i in k]
    return [float(np.median([np.interp(x, q, GRID) for q, x in zip(w, a)])) for a in (rows.s1[k], (rows.s1 + rows.s2)[k])]


def stray(rows, v):
    return L.stray(v, np.stack([C.unpinned(x, s) for x, s in zip(v, rows.time)]))


def ghost_race(k):
    rows, v, _ = of_points(*k)
    good = ~stray(rows, v)
    rows, v = rows[good].reset_index(drop=True), v[good]
    if len(rows) < 50:
        return None
    a, b = ends(rows, v)
    usual, out = np.median(v, axis=0), []
    for i, r in enumerate(rows.itertuples()):
        own, field = (np.interp(b, GRID, C.unpinned(x, r.time, a, r.s1)) - r.s1 - r.s2 for x in (v[i], usual))
        out.append([abs(w * own + (1 - w) * field) for w in BELIEVE])
    return dict(zip(BELIEVE, np.mean(out, axis=0))) | dict(year=k[0], race=f"{k[0]} {k[1]}", laps=len(rows))


def ghost(years):
    return pd.DataFrame(pooled(ghost_race, files(years)))


def mates_race(k):
    rows, v, _ = of_points(*k)
    good = ~stray(rows, v)
    rows, v = rows[good].reset_index(drop=True), v[good]
    if len(rows) < 50:
        return None
    out = []
    for team, q in rows.groupby("team"):
        crew = sorted(q.drv.unique())
        if len(crew) != 2:
            continue
        m = q[q.drv == crew[0]].reset_index().merge(q[q.drv == crew[1]].reset_index(), on=["lap", "compound"], suffixes=("_a", "_b"))
        others = (rows.team != team).to_numpy()
        place = ends(rows[others].reset_index(drop=True), v[others]) if len(m) else []  # the sector ends come from the other teams' laps
        for i, j in zip(m.index_a, m.index_b):
            free = [C.unpinned(v[n], rows.time[n]) for n in (i, j)]
            for s, at in enumerate(place):
                real = [rows.s1[n] + (rows.s2[n] if s else 0) for n in (i, j)]
                told, even = np.interp(at, GRID, free[1]) - np.interp(at, GRID, free[0]), (rows.time[j] - rows.time[i]) * at
                out.append({w: abs(w * told + (1 - w) * even - (real[1] - real[0])) for w in BELIEVE} | dict(year=k[0], race=f"{k[0]} {k[1]}", pair=f"{k[0]} {' '.join(crew)}"))
    return pd.DataFrame(out) if out else None


def teammates(years):
    """One case is a pair of teammates in a season."""
    d = pd.concat(pooled(mates_race, files(years)), ignore_index=True)
    d = d[~d.race.isin(APP)]  # the app's races have their own figures in compare_checks.json
    n = d.groupby("pair").size()
    d = d[d.pair.map(n) >= 10]
    return d.groupby(["year", "pair"])[list(BELIEVE)].mean().reset_index().assign(laps=n[n >= 10].reindex(sorted(n[n >= 10].index)).to_numpy() // 2)


HALF = 5  # clear laps a team needs in each half of a race: together the ten that the page asks for


class Points:
    """A race from the saved laps, in the form that `compare.strengths` reads."""

    def __init__(self, k):
        rows, v, z = of_points(*k)
        good = ~stray(rows, v)
        self.table, self.speed = rows[good].reset_index(drop=True), v[good]
        self.table["usable"], self.table["clear"] = True, self.table.ahead_s > L.CLEAR
        a, b = ends(self.table, self.speed)
        self.time = np.stack([C.unpinned(x, r.time) for x, r in zip(self.speed, self.table.itertuples())])
        for i, r in enumerate(self.table.itertuples()):  # as on the page: the time runs through the official sector times
            at = np.interp([a, b], GRID, self.time[i])
            self.time[i] = np.interp(self.time[i], [0, *at, r.time], [0, r.s1, r.s1 + r.s2, r.time])
        self.length, self.corners = float(z["length"]), [dict(name=str(n), at=float(x)) for n, x in zip(z["names"], z["corners"])]


def strengths_race(k):
    r = Points(k)
    C.TEAM_LAPS = HALF
    use = (r.table.clean & r.table.clear).to_numpy()
    if use.sum() < 60:
        return None
    half = r.table.lap.to_numpy() <= np.median(r.table.lap[use])
    a, b = (C.strengths(r, only=m, ranges=False) for m in (half, ~half))
    kinds, share = {s["kind"] for s in a["sections"]}, np.array(a["share"])
    first, second, out = a["teams"], b["teams"], []
    for n in first:
        if "seconds" in first[n] and "seconds" in second.get(n, {}):
            x, y = np.array(first[n]["seconds"]), np.array(second[n]["seconds"])
            for i, c in enumerate(C.KINDS):
                if c in kinds:
                    even = x.sum() * share[i]
                    out.append({w: abs(even + w * (x[i] - even) - y[i]) for w in BELIEVE} | dict(average=abs(y[i])))
    return None if not out else pd.DataFrame(out).mean().to_dict() | dict(year=k[0], race=f"{k[0]} {k[1]}", values=len(out))


def strengths(years):
    return pd.DataFrame(pooled(strengths_race, files(years)))


ALIKE = [(way, n) for way in ("speed", "time") for n in (1, 3, 6)]


def similar_race(k):
    y, e = k
    z = np.load(g.DATA / "points" / str(y) / f"{e}.npz")
    d = table("laps", [y])
    d = d[(d.session == "Race") & (d.event == e)][["drv", "lap", "s1", "s2", "s3", "compound", "clean", "flag", "in_lap", "out_lap"]]
    info = pd.DataFrame(dict(drv=z["driver"], team=z["team"], lap=z["lap"].astype(int))).merge(d, on=["drv", "lap"], how="left")
    info["wet"] = info.compound.isin(Q.WET)
    keep = (info.clean & (info.flag == "clear") & ~info.in_lap & ~info.out_lap).to_numpy(bool)
    v, info, _ = Q.race_laps(z["points"][keep], info[keep].reset_index(drop=True))
    s = Q.without_field(info[["s1", "s2", "s3"]].to_numpy(float), info)
    ok, balance, total = Q.allowed(info), s - s.mean(1, keepdims=True), s.sum(1)
    use = np.flatnonzero(ok.sum(1) >= Q.LEAST)
    if len(use) < 10:
        return None
    rng = np.random.default_rng(0)
    picks = dict(same_lap_time=Q.nearest(np.abs(total[:, None] - total[None]), ok)[use], random=np.stack([rng.choice(np.flatnonzero(ok[a]), Q.NEAREST, False) for a in use]))
    for way, n in ALIKE:
        x = v if way == "speed" else 3600 / np.maximum(v, 20)  # seconds for a kilometre: a km/h counts more in a slow corner, as it does for the lap time
        picks[f"{way} {n}"] = Q.nearest(Q.distances(Q.without_field(x, info, n)), ok)[use]
    return {a: float(np.abs(balance[use][:, None] - balance[m]).mean()) for a, m in picks.items()} | dict(year=y, race=f"{y} {e}", laps=len(use))


def similar(years):
    return pd.DataFrame(pooled(similar_race, files(years)))


# --- Lap times, stops and forecasts ----------------------------------------------------------------------------------------------

PARTS = {"all three": (), "without tyres": ("tyre",), "without fuel and track": ("lap",), "without traffic": ("traffic",), "only fuel and track": ("tyre", "traffic"), "only tyres": ("lap", "traffic")}
WHOLE_PARTS = P.parts


def pace_race(a):
    k, d = a
    out = {}
    for name, gone in PARTS.items():
        P.parts = lambda *q, gone=gone: {c: x * 0 if c in gone else x for c, x in WHOLE_PARTS(*q).items()}
        q = P.left_out_stints(d, **P.SETTINGS)
        if q.empty:
            return None
        out[name] = float((q.model - q.real).abs().mean())
    return out | dict(plain=float((q.plain - q.real).abs().mean()), moved=float((q.moved - q.real).abs().mean()), year=k[0], race=f"{k[0]} {k[1]}", stints=len(q))


def pace(years):
    d = table("laps", years)
    return pd.DataFrame(pooled(pace_race, [(k, q.reset_index(drop=True)) for k, q in d[d.session == "Race"].groupby(["year", "event"])]))


LAST = (0.0, 0.25, 0.5, 1.0)  # how much a stop of last season counts beside one of this season


def crew(name):
    return F.SAME.get(name, name)


def pits(years):
    """A team's middle stop of the season so far, at least five as on the page, against its next race. `x`: the stops of last season count x each."""
    d = pd.read_parquet(KEEP / "normal_stops.parquet")
    d = d[d.over.notna() & (d.year <= max(years))].assign(crew=lambda x: x.team.map(crew))
    rows = []
    for (y, c), q in d[d.year.isin(years)].groupby(["year", "crew"]):
        old = d.over[(d.year == y - 1) & (d.crew == c)].to_numpy()
        for n, now in q.groupby("round"):
            past, real = q.over[q["round"] < n].to_numpy(), float(now.over.median())
            if len(past) < S.ENOUGH:
                continue
            row = dict(year=y, race=f"{y} {now.event.iloc[0]}", average=abs(real), has_last=len(old) > 0)
            for x in LAST:
                v, w = np.r_[past, old], np.r_[np.ones(len(past)), np.full(len(old), x)]
                i = np.argsort(v)
                v, w = v[i], w[i]
                middle = float(np.interp(0.5, (np.cumsum(w) - w / 2) / w.sum(), v)) if x else float(np.median(past))
                row[f"last season counts {x:g}"] = abs(middle * w.sum() / (w.sum() + S.HOLD) - real)
            rows.append(row)
    d = pd.DataFrame(rows)
    return d.groupby(["year", "race"]).mean().reset_index().assign(teams=d.groupby(["year", "race"]).size().to_numpy())


TYRES = {"all": (), "without the kind": ("kind", "h_soft", "h_medium", "h_hard"), "without tyres": ("kind", "h_soft", "h_medium", "h_hard", "h_wear_before", "h_age", "age", "wear_before")}
COLUMNS = [*W.INPUTS, "h", "age", "slope", "field", "near", "wear_before", "fuel_before", "soft", "hard", "lap"]
GROUP = dict(soft="kind", hard="kind")


def forecast(years):
    """The trees of the page, learned from the other seasons (choosing) or from the seasons before (looking), with and without what they know about tyres."""
    T = importlib.import_module("56_tyres")
    rows = table("forecast_rows", [y for y in range(2022, g.LAST + 1) if y <= max(years)])
    out = []
    for y in years:
        learn, now = rows[rows.year != y] if max(years) <= 2023 else rows[rows.year < y], rows[rows.year == y]
        if now.empty:
            continue
        miss = dict(same=(now["last"] - now.real).abs(), line=(now.line - now.real).abs())
        for name, gone in TYRES.items():
            use = [i for i, c in enumerate(COLUMNS) if c not in gone and GROUP.get(c) not in gone]
            m = T.lgb.LGBMRegressor(**T.TREES).fit(T.table(learn).iloc[:, use], learn.real - learn["last"])
            miss[name] = (now["last"] + m.predict(T.table(now).iloc[:, use]) - now.real).abs()
        out.append(pd.DataFrame(miss).groupby([now.year, now.event]).mean().reset_index().assign(race=lambda x: x.year.astype(str) + " " + x.event))
    return pd.concat(out, ignore_index=True).drop(columns="event")


# --- Cars close together ---------------------------------------------------------------------------------------------------------

def following(years):
    """The loss of an average team behind another car. `air`: a fixed loss. `pace ahead`: what having to drive the pace of the slower car ahead explains. `both`: the two weighted."""
    rows = table("chain_follow", range(2019, max(years) + 1))
    b = F.by_race(rows[~rows.wet])
    d = b[b.kind == "close"].groupby(["year", "event"])[["lost", "held"]].mean().reset_index()
    out = []
    for r in d[d.year.isin(years)].itertuples():
        old = d[d.year != r.year] if max(years) <= 2023 else d[d.year < r.year]
        x = np.column_stack([np.ones(len(old)), old.held])
        a, k = np.linalg.lstsq(x, old.lost.to_numpy(), rcond=None)[0]
        out.append({"year": r.year, "race": f"{r.year} {r.event}", "no loss": abs(r.lost), "air": abs(r.lost - old.lost.mean()), "pace ahead": abs(r.lost - r.held),
                    "pace ahead in part": abs(r.lost - (old.lost * old.held).sum() / (old.held**2).sum() * r.held), "both": abs(r.lost - a - k * r.held), "lost": r.lost, "held": r.held})
    return pd.DataFrame(out)


INPUT = dict(circuit_and_gap=[0], pace=[1, 2], gap=[3], tyres=[4, 5], queue=[6], first_laps=[7], wet=[8])
WAYS = {"all": tuple(INPUT), **{f"only {k}": (k,) for k in ("pace", "gap", "tyres", "queue")}, **{f"without {k}": tuple(c for c in INPUT if c != k) for k in INPUT}}


def overtake(years):
    rows, out = table("chain_pass", range(2019, max(years) + 1)), []
    from sklearn.linear_model import LogisticRegression
    for y in years:
        if y < 2021:  # two seasons to learn from
            continue
        m, now = H.Passing(rows, y), H.counted(rows[rows.year == y])
        inside = np.empty(len(m.old))
        for q in m.old.year.unique():
            here = (m.old.year == q).to_numpy()
            inside[here] = H.usual_rate(m.old[~here].reset_index(drop=True), m.old[here])
        x, z, real = (H.pass_inputs(m.old, inside) - m.middle) / m.scale, (H.pass_inputs(now, m.usual(now)) - m.middle) / m.scale, now.passed.to_numpy(bool)
        loss = {"usual": H.log_loss(m.usual(now), real)}
        for name, kept in WAYS.items():
            use = [i for k in kept for i in INPUT[k]]
            f = LogisticRegression(C=1.0, max_iter=2000).fit(x[:, use], m.old.passed)
            loss[name] = H.log_loss(f.predict_proba(z[:, use])[:, 1], real)
        out.append(pd.DataFrame(loss).groupby([now.year, now.event]).mean().reset_index().assign(race=lambda d: d.year.astype(str) + " " + d.event).drop(columns="event"))
    return pd.concat(out, ignore_index=True)


def stops_of(years):
    """Every stop that cost time: how many places it cost, and what the track was doing."""
    laps, tyres, rows = table("laps", years), table("pit_stops", years), []
    for (y, e), d in laps[laps.session == "Race"].groupby(["year", "event"]):
        s = tyres[(tyres.year == y) & (tyres.event == e) & (tyres.session == "Race")]
        found, flag = Z.periods(d), d[d.finished].groupby("lap").flag.agg(lambda q: q.mode().iloc[0])
        for r in s[s.changed & (s.kind == "stop") & (s.lap >= 3)].itertuples():
            n = int(r.lap)
            under = any(p["first"] <= n <= p["last"] for p in found)
            what = flag.get(n) if under else "clear" if all(flag.get(k) == "clear" for k in (n - 1, n, n + 1)) else None
            v = Z.cost(d, r.drv, n) if what in ("clear", "safety car", "virtual safety car") else None
            if v is not None:
                rows.append(dict(year=y, race=f"{y} {e}", what=what, cost=v))
    return pd.DataFrame(rows)


def safety(years):
    """The places that a stop under a safety car costs, foretold from other races. `clear`: as on a clear track. `one`: one figure for all. `each`: its own figure for a virtual safety car."""
    d, out = stops_of(range(2018, max(years) + 1)), []
    for r, q in d[d.year.isin(years) & (d.what != "clear")].groupby("race"):
        y = q.year.iloc[0]
        old = d[d.year != y] if max(years) <= 2023 else d[d.year < y]
        under, mean = old[old.what != "clear"], old.groupby("what").cost.mean()
        out.append(dict(year=y, race=r, clear=float((q.cost - mean["clear"]).abs().mean()), one=float((q.cost - under.cost.mean()).abs().mean()), each=float((q.cost - q.what.map(mean)).abs().mean()),
                        stops=len(q), virtual=int((q.what == "virtual safety car").sum()), cost=float(q.cost.mean())))
    return pd.DataFrame(out)


# --- The driver behind a corner --------------------------------------------------------------------------------------------------

MIX = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.0)  # share of the hand-made features


def fingerprint(years):
    """Share of corners with the wrong driver, by race weekend. Choosing: 2023 learned from 2022, one run. Looking: the average of the three saved runs, as on the page."""
    out = []
    for y in years:
        if y < 2023:
            continue
        if y == 2023:
            K = importlib.import_module("43_fingerprint")
            d = K.load(2023, [2022])
            q, true, p = d["q"], d["yq"], {}
            for k, f, n in (("network", "1-2023-1-0-4-8-16", "16"), ("lightgbm", "0-2023-1-0-100-200-400-800", "200")):
                p[k] = np.load(g.DATA / "models" / "fingerprint" / f"{f}.npz")[n]
        else:
            q, drivers, p = importlib.import_module("71_driver_checks").saved(y)
            true = q.driver.map({c: i for i, c in enumerate(drivers)}).to_numpy()
        row, who = np.arange(len(q)), [q.event, q.driver, q.lap]
        miss = dict(chance=np.full(len(q), 1 - 1 / p["network"].shape[1]))
        for s in MIX:
            m = (1 - s) * p["network"] + s * p["lightgbm"]
            miss[f"mix {s:g}"] = (m.argmax(1) != true).astype(float)
            if s in (0.0, 0.3):  # every corner of the lap together
                whole = pd.DataFrame(np.log(m + 1e-6)).groupby([k.to_numpy() for k in who]).transform("sum").to_numpy()
                miss[f"whole lap {s:g}"] = (whole.argmax(1) != true).astype(float)
        assert len(row) == len(true)
        out.append(pd.DataFrame(miss).groupby(q.event.to_numpy()).mean().rename_axis("event").reset_index().assign(year=y, race=lambda x, y=y: f"{y} " + x.event).drop(columns="event"))
    return pd.concat(out, ignore_index=True)


# Each feature: its table, the ways to choose from, the way that the page uses now, the ways it has to beat, and the seasons it can be chosen on.
B = [f"mix {s:g}" for s in MIX]
FEATURES = {
    "fingerprint": (fingerprint, B[:-1], "mix 0", ["mix 1", "mix 0", "chance"], range(2023, 2024)),
    "teammates": (teammates, list(BELIEVE), 1.0, [0.0], range(2018, 2024)),
    "ghost": (ghost, list(BELIEVE), 1.0, [0.0], range(2018, 2024)),
    "strengths": (strengths, list(BELIEVE), 1.0, [0.0, "average"], range(2018, 2024)),
    "similar": (similar, [f"{a} {n}" for a, n in ALIKE], "speed 3", ["speed 3", "same_lap_time", "random"], range(2018, 2024)),
    "pace": (pace, list(PARTS), "all three", ["plain", "moved", *list(PARTS)[1:]], range(2018, 2024)),
    "pits": (pits, [f"last season counts {x:g}" for x in LAST], "last season counts 0", ["average", "last season counts 0"], range(2022, 2024)),
    "forecast": (forecast, list(TYRES), "all", ["same", "line", "without tyres"], range(2022, 2024)),
    "following": (following, ["air", "pace ahead", "pace ahead in part", "both"], "air", ["no loss", "air", "pace ahead", "pace ahead in part"], range(2019, 2024)),
    "overtake": (overtake, ["all", *[f"without {k}" for k in INPUT]], "all", ["usual", *[f"only {k}" for k in ("pace", "gap", "tyres", "queue")]], range(2021, 2024)),
    "safety": (safety, ["one", "each"], "one", ["clear", "one"], range(2018, 2024)),
}


def without_own_season(d, ways):
    """For each season the way that is best on the other ones, so that no season chooses for itself."""
    if d.year.nunique() < 2:
        return None
    out = pd.Series(index=d.index, dtype=float)
    for y in d.year.unique():
        out[d.year == y] = d.loc[d.year == y, d.loc[d.year != y, ways].mean().idxmin()]
    return out


def judge(d, way, beat):
    return {str(k): ranged(d[k] - d[way]) for k in beat if k != way}


def save(name, new):
    f = g.ROOT / "results" / name
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    f.write_text(json.dumps(old | new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    mode, names = sys.argv[1], sys.argv[2:] or list(FEATURES)
    for n in names:
        make, ways, now, beat, seasons = FEATURES[n]
        years = list(seasons) if mode == "choose" else [2024, 2025]
        d = make(years)
        assert set(d.year) <= set(years)
        if mode == "choose":
            free = without_own_season(d, ways)
            best = d[ways].mean().idxmin()
            out = dict(seasons=[int(d.year.min()), int(d.year.max())], cases=len(d), miss={str(k): round(float(d[k].mean()), 4) for k in dict.fromkeys([*ways, *beat])},
                       page_now=str(now), best=str(best), chosen=str(best), best_better_than=judge(d, best, beat))
            if free is not None:
                out["chosen_without_its_season_better_than"] = judge(d.assign(free=free), "free", beat)
            save("round2_part3_choices.json", {n: out})
        else:
            chosen = json.loads((g.ROOT / "results" / "round2_part3_choices.json").read_text(encoding="utf-8"))[n]["chosen"]
            way = next(k for k in ways if str(k) == chosen)
            own = d[d.race.isin(APP)] if "race" in d else d.iloc[:0]
            d = d[~d.race.isin(APP)] if "race" in d else d
            out = dict(chosen=chosen, cases=len(d), miss={str(k): round(float(d[k].mean()), 4) for k in dict.fromkeys([way, now, *beat])},
                       better_than=judge(d, way, dict.fromkeys([now, *beat])), page_before_better_than=judge(d, now, beat),
                       app_races={APP[r.race]: {str(k): round(float(own.loc[r.Index, k]), 4) for k in dict.fromkeys([way, *beat])} for r in own.itertuples()})
            save("round2_part3_look.json", {n: out})
        d.columns = d.columns.astype(str)
        d.to_parquet(KEEP / f"part3_{n}_{mode}.parquet")
        print(n, json.dumps(out, ensure_ascii=False), flush=True)
