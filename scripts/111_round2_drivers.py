"""Round 2 of tyre management, pressure and rain, and driver progress: the splits into levels, chosen on seasons up to 2023 and then scored once on 2024 and 2025.

    python scripts/111_round2_drivers.py old      wear of every stint from 2019 to 2021, which round 1 did not need
    python scripts/111_round2_drivers.py rain     gaps between teammates in qualifying, dry and wet
    python scripts/111_round2_drivers.py choose   reads nothing after 2023. Writes results/round2_drivers_choice.json
    python scripts/111_round2_drivers.py check    2024 and 2025 with those choices. Writes results/wear_check_2.json, pressure_check_2.json and progress_check_2.json
    python scripts/111_round2_drivers.py still    the check of driver progress again, with "no driver ever changes" and each pair once. Writes results/progress_check_3.json
    python scripts/111_round2_drivers.py pairs    the ranges of pressure and rain with each pair counted once. Writes results/pairs_once.json
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # the work is spread over processes instead

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import form as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import levels as V
from f1ri import perfect as P
from f1ri import season as N
from f1ri import text as t
from f1ri import wear as W
from f1ri.similar import WET

KEEP, RESULTS, CHOICE = g.DATA / "shared", g.ROOT / "results", "round2_drivers_choice.json"
APP = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
LAST_SEEN = 2023  # nothing later is read while choosing
KINDS = ("behind", "last", "rain")


def write(name, data):
    (RESULTS / name).write_text(json.dumps(data, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(name, json.dumps(data))


def ranged(v):
    """One figure for each race or driver, their average, and its 95% range."""
    return dict(zip(("value", "low", "high"), (round(x, 4) for x in F.spread(np.asarray(v, float)))))


def with_dates(d):
    """The day of each race, so that "before" is always before."""
    day = pd.read_parquet(KEEP / "form_pace.parquet", columns=["year", "event", "date"]).drop_duplicates(["year", "event"])
    return d.drop(columns="date", errors="ignore").merge(day, on=["year", "event"], how="left").dropna(subset=["date"])


def parts(d):
    return pd.DataFrame(dict(driver=d.drv, car=d.team + " " + d.year.astype(str), season=d.drv + " " + d.year.astype(str)), index=d.index)


def one_wear(a):
    k, d = a
    return W.stint_slopes(d.reset_index(drop=True)).assign(year=k[0], event=k[1])


def old():
    laps = pd.read_parquet(KEEP / "laps.parquet")
    laps = laps[(laps.session == "Race") & laps.year.between(2019, 2021)]
    with ProcessPoolExecutor(6) as ex:
        d = pd.concat(ex.map(one_wear, list(laps.groupby(["year", "event"]))), ignore_index=True)
    d.to_parquet(KEEP / "wear_2019_2021.parquet")
    print(len(d), "stints", d.groupby("year").size().to_dict())


# --- Tyre management

def stints():
    d = pd.concat([pd.read_parquet(KEEP / f"{n}.parquet") for n in ("wear_2019_2021", "wear")], ignore_index=True)
    assert d.year.max() <= g.LAST, "2026 is locked"
    return with_dates(d[d.error < 0.6]).sort_values("date", kind="stable", ignore_index=True)


def wear_ahead(d, years, spread, noise):
    """Each driver's wear in each race of these years, from every stint before it. The same rows as in round 1: at least four earlier stints in the season."""
    rows, p = [], parts(d)
    for (day, y, e), now in d[d.year.isin(years)].groupby(["date", "year", "event"]):
        past = d[d.date < day]
        m = V.learn(past.slope, past.error**2 + noise**2, p.loc[past.index], spread) if len(past) else None
        w = 1 / (past.error**2 + noise**2)
        common = float((w * past.slope).sum() / w.sum()) if len(past) else 0.0
        for c, q in now.groupby("drv"):
            n = int(((past.year == y) & (past.drv == c)).sum())
            if n >= 4:
                rows.append(dict(year=y, event=e, drv=c, guess=float(V.guess(m, p.loc[q.index[:1]])[0]), common=common, real=W.together(q.slope, q.error, 1e3)[0]))
    return pd.DataFrame(rows)


def by_race(d, v):
    return pd.Series(np.asarray(v, float)).groupby((d.year.astype(str) + " " + d.event).to_numpy()).mean()


def wear_try(a):
    d, years, spread, noise = a
    r = wear_ahead(d, years, spread, noise)
    return dict(spread=spread, noise=noise, miss=float(by_race(r, (r.guess - r.real).abs()).mean()), same_line=float(by_race(r, r.real.abs()).mean()), races=len(by_race(r, r.real)))


# --- Pressure and rain

def changes():
    """Every figure with its squared error. A figure from few laps counts less; `one` is what a single lap adds to the error."""
    d = pd.read_parquet(KEEP / "form_change.parquet")
    q = pd.read_parquet(KEEP / "rain_qualifying.parquet")
    assert max(d.year.max(), q.year.max()) <= g.LAST, "2026 is locked"
    d = pd.concat([d.assign(where="race"), q.assign(where="qualifying", kind="rain")], ignore_index=True)
    return with_dates(d).sort_values("date", kind="stable", ignore_index=True)


def change_ahead(q, years, spread, one, noise):
    """The change of each driver in each race of these years, from everything before it: the field's change plus the driver's, car's and season's own."""
    rows, p, error2, mean = [], parts(q), one**2 / q.laps + noise**2, q.groupby(["date", "year", "event"]).change.mean()
    for (day, y, e), now in q[q.year.isin(years)].groupby(["date", "year", "event"]):
        past, field = q.date < day, mean[mean.index.get_level_values(0) < day].mean()
        if not past.any():
            continue
        m = V.learn(q.change[past] - field, error2[past], p[past], spread)
        rows.append(pd.DataFrame(dict(year=y, event=e, own_laps=now.change.abs(), field=(now.change - field).abs(), driver=(now.change - field - V.guess(m, p.loc[now.index])).abs())))
    return pd.concat(rows, ignore_index=True)


def change_try(a):
    q, years, spread, one, noise = a
    r = change_ahead(q, years, spread, one, noise)
    return dict(spread=spread, one=one, noise=noise, **{k: float(by_race(r, r[k]).mean()) for k in ("driver", "field", "own_laps")}, races=len(by_race(r, r.field)))


def rain_job(y):
    """For each qualifying: every driver's gap to the teammate, best lap against best lap in the last part both reached, on wet or on dry tyres."""
    d, rows = P.session_laps(y, "Qualifying"), []
    if d.empty:
        return rows
    d = d[d.time.notna() & ~d.in_lap.astype(bool) & ~d.out_lap.astype(bool)]
    for e, q in d.groupby("event"):
        wet = bool(q.compound.isin(WET).mean() > 0.5)
        q = q[q.compound.isin(WET)] if wet else q[~q.compound.isin(WET)]
        best = q.groupby(["team", "drv"]).time.agg(["min", "size"]).reset_index()
        for _, pair in best.groupby("team"):
            if len(pair) == 2:
                (a, b) = pair.to_dict("records")
                for me, mate in ((a, b), (b, a)):
                    rows.append(dict(year=y, event=e, team=me["team"], drv=me["drv"], mate=mate["drv"], wet=wet, laps=int(min(a["size"], b["size"])),
                                     gap=100 * (me["min"] / mate["min"] - 1), base=mate["min"]))
    return rows


def rain():
    """The gap to the teammate in a wet qualifying minus the middle one of the dry qualifyings of that season, in seconds."""
    d = pd.DataFrame([r for y in range(2018, 2026) for r in rain_job(y)])
    dry = d[~d.wet].groupby(["year", "drv", "mate"]).gap.agg(["median", "size"])
    out = []
    for r in d[d.wet].itertuples():
        k = (r.year, r.drv, r.mate)
        if k in dry.index and dry["size"][k] >= F.RAINY and abs(r.gap) < 5:  # a gap over 5% is a lap that was given up
            out.append(dict(year=r.year, event=r.event, team=r.team, drv=r.drv, mate=r.mate, laps=5, change=(r.gap - dry["median"][k]) * r.base / 100))
    out = pd.DataFrame(out)
    out.to_parquet(KEEP / "rain_qualifying.parquet")
    print("up to 2023:", out[out.year <= LAST_SEEN].groupby("year").agg(races=("event", "nunique"), figures=("change", "size"), sd=("change", "std")).round(2).to_string())


# --- Driver progress

def gaps(pace):
    """One figure for each pair of teammates and season: the middle of their races, each pair once."""
    q = pace[pace.drv < pace.mate].groupby(["year", "drv", "mate"]).gap.agg(["median", "size"]).reset_index()
    return q.rename(columns={"median": "gap", "size": "races"})


def missed(now, weight, v):
    """How far the levels `v` miss each driver's season against the teammates of that season."""
    out = []
    for r in now:
        w = np.array([weight[r.drv, m] for m in r.mates], float)
        out.append(abs(v.get(r.drv, 0.0) - float(np.dot(w, [v.get(m, 0.0) for m in r.mates]) / w.sum()) - r.gap))
    return np.array(out)


def progress_ahead(s, pace, years, base, drift, noise, least=3):
    """Each driver's season against the teammates of that season, from the seasons before: in their real order, in other orders, and the plain average. The same rows as in round 1."""
    p, rows = gaps(pace), []
    for y in years:
        before = sorted(int(v) for v in p.year.unique() if v < y)
        now = [(r, s[(s.drv == r.drv) & (s.year < y)].gap) for r in s[s.year == y].itertuples()]
        now = [(r, old) for r, old in now if len(old) >= least]
        weight = {(c, m): n for c, m, n in pace[pace.year == y].groupby(["drv", "mate"]).size().reset_index().itertuples(index=False)}
        who = [r for r, _ in now]
        real = missed(who, weight, V.drivers(p, before, base, drift, noise))
        shuffled = [missed(who, weight, V.drivers(p, o, base, drift, noise)) for o in V.orders(before)] if drift > 0 else [real]
        rows += [dict(drv=r.drv, year=y, seasons=len(old), order=a, shuffled=b, average=abs(old.mean() - r.gap)) for (r, old), a, b in zip(now, real, np.mean(shuffled, axis=0))]
    return pd.DataFrame(rows)


def pairs_once(rows, pace):
    """One figure for each pair of teammates. Their gap is the same number with the other sign, so two teammates are one case. A driver with several teammates goes with the one of most races."""
    most = pace.groupby(["year", "drv", "mate"]).size().rename("n").reset_index().sort_values(["n", "mate"]).groupby(["year", "drv"]).mate.last()
    pair, use = [" ".join(sorted((d, most[y, d]))) for d, y in zip(rows.drv, rows.year)], [c for c in ("order", "still", "shuffled", "average") if c in rows]
    return rows.assign(pair=pair).groupby(["pair", "year"])[use].mean().groupby("pair").mean()


def still():
    """Added after the check of round 2: the same model in which no driver ever gets better or worse, and each pair counted once."""
    b, pace = json.loads((RESULTS / CHOICE).read_text(encoding="utf-8"))["progress"], pd.read_parquet(KEEP / "form_pace.parquet")
    assert pace.year.max() <= g.LAST, "2026 is locked"

    def score(p, years):
        s = F.seasons(p)
        d = progress_ahead(s, p, years, b["base"], b["drift"], b["noise"])
        d["still"] = progress_ahead(s, p, years, b["base"], 0.0, b["noise"]).order
        one, first = pairs_once(d, p), pairs_once(F.ahead(s, years), p)
        return dict(pairs=len(one), seasons_predicted=len(d), miss_percent={k: round(float(one[k].mean()), 4) for k in one},
                    better_than={k: ranged(one[k] - one.order) for k in ("still", "shuffled", "average")}, still_better_than_average=ranged(one.average - one.still),
                    first_version=dict(miss_percent={k: round(float(first[k].mean()), 4) for k in first}, better_than_shuffled=ranged(first.shuffled - first.order)))

    normal = pace[(pace.year != N.SLOWED[0]) | (pace.event != N.SLOWED[1])]
    write("progress_check_3.json", dict(settings={k: b[k] for k in ("base", "drift", "noise")}, still="the same model with drift 0",
                                        **score(pace, (2024, 2025)), without_monaco_2025=score(normal, (2024, 2025)),
                                        on_2020_to_2023=score(pace[pace.year <= LAST_SEEN], (2020, 2021, 2022, 2023))))


def pairs():
    """The other feature that lists both teammates with the same figure: rain. Its ranges draw whole races again, so the two rows of a pair always come together. This shows it."""
    c, pick, out = changes(), json.loads((RESULTS / CHOICE).read_text(encoding="utf-8"))["pressure"], {}
    for k in KINDS:
        q, b = c[c.kind == k].reset_index(drop=True), pick[k]
        r = change_ahead(q, (2024, 2025), b["spread"], b["one"], b["noise"])
        now = pd.concat([v for _, v in q[q.year.isin((2024, 2025))].groupby(["date", "year", "event"])], ignore_index=True)
        assert len(now) == len(r) and (now.event == r.event).all()
        r["pair"], r["change"] = [" ".join(sorted(x)) for x in zip(now.drv, now.team if k != "rain" else now.mate)], now.change
        r = r[~of_app(r)]
        two = r.groupby(["year", "event", "pair"]).change.agg(["size", "sum"])
        one = r.groupby(["year", "event", "pair"])[["own_laps", "field", "driver"]].mean().reset_index()
        out[k] = dict(rows=len(r), pairs_with_the_same_figure_twice=int(((two["size"] == 2) & (two["sum"].abs() < 0.02)).sum()), races=len(by_race(r, r.field)),
                      as_before={n: ranged(by_race(r, r[n] - r.driver)) for n in ("own_laps", "field")}, each_pair_once={n: ranged(by_race(one, one[n] - one.driver)) for n in ("own_laps", "field")})
    write("pairs_once.json", out)


def progress_try(a):
    s, pace, years, base, drift, noise = a
    by = progress_ahead(s, pace, years, base, drift, noise).groupby("drv")[["order", "shuffled", "average"]].mean()
    return dict(base=base, drift=drift, noise=noise, drivers=len(by), **{k: float(by[k].mean()) for k in by})


def best(rows, key):
    return min(rows, key=lambda r: r[key])


def tidy(r):
    return {k: tidy(v) if isinstance(v, dict) else round(v, 4) if isinstance(v, float) else v for k, v in r.items()}


def choose(only=("tyres", "pressure", "progress")):
    file = RESULTS / CHOICE
    out = json.loads(file.read_text(encoding="utf-8")) if file.exists() else dict(
        chosen_on="each race or season of 2021 to 2023 (progress: 2020 to 2023) from what came before it; nothing after 2023 was read")
    grids = {"tyres": [dict(driver=a, car=b, season=c) for a, b, c in product((0.0, 0.05, 0.1, 0.2), (0.0, 0.05, 0.1), (0.0, 0.05, 0.1))]}
    with ProcessPoolExecutor(5) as ex:
        if "tyres" in only:
            d = stints()
            d = d[d.year <= LAST_SEEN]
            rows = list(ex.map(wear_try, [(d, (2021, 2022, 2023), s, n) for s in grids["tyres"] for n in (0.2, 0.3, 0.5)]))
            b = best(rows, "miss")
            r = wear_ahead(d, (2021, 2022, 2023), b["spread"], b["noise"])
            out["tyres"] = tidy(b) | dict(better_by=ranged(by_race(r, r.real.abs() - (r.guess - r.real).abs())), common_line=round(float(by_race(r, (r.common - r.real).abs()).mean()), 4))
        if "pressure" in only:
            q = changes()
            q, out["pressure"] = q[q.year <= LAST_SEEN], {}
            for k in KINDS:
                sizes = (0.0, 0.05, 0.1, 0.2) if k != "rain" else (0.0, 0.1, 0.2, 0.4)
                jobs = [(q[q.kind == k], (2021, 2022, 2023), dict(driver=a, car=b, season=c), one, n)
                        for a, b, c in product(sizes, sizes[:3], sizes[:3]) for one, n in ((0.5, 0.2), (1.0, 0.1), (1.0, 0.3), (0.0, 0.3))]
                b = best(list(ex.map(change_try, jobs)), "driver")
                r = change_ahead(q[q.kind == k], (2021, 2022, 2023), b["spread"], b["one"], b["noise"])
                out["pressure"][k] = tidy(b) | dict(better_than_field=ranged(by_race(r, r.field - r.driver)), better_than_own_laps=ranged(by_race(r, r.own_laps - r.driver)))
        if "progress" in only:
            pace = pd.read_parquet(KEEP / "form_pace.parquet")
            pace = pace[pace.year <= LAST_SEEN]
            s = F.seasons(pace)
            jobs = [(s, pace, (2020, 2021, 2022, 2023), a, b, c)
                    for a, b, c in product((0.1, 0.2, 0.4), (0.0, 0.05, 0.1, 0.2), (0.5, 1.0))]
            rows = list(ex.map(progress_try, jobs))
            b = best(rows, "order")
            by = progress_ahead(s, pace, (2020, 2021, 2022, 2023), b["base"], b["drift"], b["noise"]).groupby("drv")[["order", "shuffled", "average"]].mean()
            out["progress"] = tidy(b) | dict(better_than_shuffled=ranged(by.shuffled - by.order), better_than_average=ranged(by.average - by.order),
                                             by_drift={str(v): round(best([r for r in rows if r["drift"] == v], "order")["order"], 4) for v in (0.0, 0.05, 0.1, 0.2)})
    write(CHOICE, out)


def of_app(d):
    return np.array([(y, e) in APP for y, e in zip(d.year, d.event)])


def check():
    """2024 and 2025 with the settings that were chosen before. The races of the app are reported alone."""
    pick, years = json.loads((RESULTS / CHOICE).read_text(encoding="utf-8")), (2024, 2025)
    b = pick["tyres"]
    r = wear_ahead(stints(), years, b["spread"], b["noise"])
    r["miss"], r["same"], r["shared"] = (r.guess - r.real).abs(), r.real.abs(), (r.common - r.real).abs()
    q = r[~of_app(r)]
    write("wear_check_2.json", dict(settings={k: b[k] for k in ("spread", "noise")}, races=len(by_race(q, q.miss)),
        drivers_and_races=len(q), miss_s_for_10_laps=ranged(by_race(q, q.miss)), miss_same_line=ranged(by_race(q, q.same)),
                                    better_by=ranged(by_race(q, q.same - q.miss)), better_than_a_shared_line=ranged(by_race(q, q.shared - q.miss)),
                                    app_races={i: dict(drivers=len(v), miss_s_for_10_laps=round(float(v.miss.mean()), 3), same_line=round(float(v.same.mean()), 3))
                                               for (y, e), i in APP.items() if len(v := r[(r.year == y) & (r.event == e)])}))
    c, out = changes(), dict(kinds={}, app_races={i: {} for i in APP.values()})
    for k in KINDS:
        b = pick["pressure"][k]
        r = change_ahead(c[c.kind == k], years, b["spread"], b["one"], b["noise"])
        q = r[~of_app(r)]
        gain = {n: ranged(by_race(q, q[n] - q.driver)) for n in ("own_laps", "field")}
        out["kinds"][k] = dict(settings={n: b[n] for n in ("spread", "one", "noise")}, races=len(by_race(q, q.field)), figures=len(q),
            miss_s={n: round(float(by_race(q, q[n]).mean()), 4) for n in ("own_laps", "field", "driver")},
                               driver_better_than=gain, drivers_differ=bool(len(by_race(q, q.field)) >= 10 and min(v["low"] for v in gain.values()) > 0))
        for (y, e), i in APP.items():
            v = r[(r.year == y) & (r.event == e)]
            out["app_races"][i][k] = dict(drivers=len(v), miss_s={n: round(float(v[n].mean()), 3) for n in ("own_laps", "field", "driver")}) if len(v) else None
    write("pressure_check_2.json", out)
    pace, b = pd.read_parquet(KEEP / "form_pace.parquet"), pick["progress"]
    assert pace.year.max() <= g.LAST, "2026 is locked"

    def score(p):
        d = progress_ahead(F.seasons(p), p, years, b["base"], b["drift"], b["noise"])
        by = d.groupby("drv")[["order", "shuffled", "average"]].mean()
        return dict(drivers=len(by), seasons_predicted=len(d), miss_percent={k: round(float(by[k].mean()), 4) for k in by},
            better_than_shuffled=ranged(by.shuffled - by.order), better_than_average=ranged(by.average - by.order))

    normal = pace[(pace.year != N.SLOWED[0]) | (pace.event != N.SLOWED[1])]
    write("progress_check_2.json", dict(settings={k: b[k] for k in ("base", "drift", "noise")}, **score(pace), without_monaco_2025=score(normal)))


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "choose":
        choose(sys.argv[2:] or ("tyres", "pressure", "progress"))
    else:
        dict(old=old, rain=rain, check=check, still=still, pairs=pairs)[what]()
