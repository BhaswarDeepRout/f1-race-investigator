"""Tyre management and the tyre-wear forecast.

    python scripts/56_tyres.py rows    the slow part: wear by stint and every possible forecast, kept outside the repo
    python scripts/56_tyres.py check   results/wear_check.json and results/forecast_check.json
    python scripts/56_tyres.py app     the files of the races in the app
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import forecast as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pace as P
from f1ri import strategy as S
from f1ri import text as t
from f1ri import wear as W

KEEP, WEB = g.DATA / "shared", g.ROOT / "web" / "public" / "data" / "races"
TREES = dict(objective="l1", n_estimators=100, learning_rate=0.05, num_leaves=15, min_child_samples=500, verbose=-1, random_state=0, n_jobs=6)


def one_fit(a):
    k, d = a
    d = d.reset_index(drop=True)
    return k, (P.fit(d) if W.is_dry(d) else None)


def one_wear(a):
    k, d = a
    return W.stint_slopes(d.reset_index(drop=True)).assign(year=k[0], event=k[1])


def one_rows(a):
    k, d, wear, fuel, future = a
    return F.rows_of(d.reset_index(drop=True), wear, fuel, future).assign(year=k[0], event=k[1])


TYRE_COLUMNS = [F.INPUTS.index(c) for c in ("h_soft", "h_medium", "h_hard", "h_wear_before", "h_age")] + [len(F.INPUTS) + i for i in (1, 5, 7, 8)]


def table(r, tyres=True):
    """The inputs of the simple model and the plain values behind them, for the trees.

    The page leaves out the kind, age and earlier wear of the tyres since round 2: they did not help on unseen races.
    """
    x = pd.DataFrame(np.column_stack([F.inputs(r), r.h, r.age, r.slope, r.field, r.near, r.wear_before, r.fuel_before, r.kind == "SOFT", r.kind == "HARD", r.lap]).astype(float))
    return x if tyres else x.drop(columns=TYRE_COLUMNS)


def learn(r):
    trees, plain = (lgb.LGBMRegressor(**TREES).fit(table(r, tyres), r.real - r["last"]) for tyres in (True, False))
    return dict(simple=F.fit_simple(r), trees=trees, no_tyres=plain)


def guess(m, r):
    return dict(simple=F.guess_simple(m["simple"], r), trees=r["last"].to_numpy(float) + m["trees"].predict(table(r)), no_tyres=r["last"].to_numpy(float) + m["no_tyres"].predict(table(r, False)),
                line=r.line.to_numpy(float), same=r["last"].to_numpy(float))


def width(miss, h):
    """8 of 10 misses lie between these two, for each distance ahead."""
    return {int(n): [float(np.quantile(q, 0.1)), float(np.quantile(q, 0.9))] for n, q in pd.Series(miss).groupby(np.asarray(h))}


def ranged(v, race, rounds=10_000):
    m = pd.Series(np.asarray(v, float)).groupby(np.asarray(race)).mean().to_numpy()
    s = m[np.random.default_rng(0).integers(len(m), size=(rounds, len(m)))].mean(1)
    return dict(value=round(float(m.mean()), 3), low=round(float(np.quantile(s, 0.025)), 3), high=round(float(np.quantile(s, 0.975)), 3))


def season_so_far(d, order):
    """Each driver's earlier stints of the season against the next race."""
    d = d[d.error < 0.6]
    d = d.assign(round=[order[k] for k in zip(d.year, d.event)])
    rows = []
    for (y, c), q in d.groupby(["year", "drv"]):
        for n, now in q.groupby("round"):
            past = q[q["round"] < n]
            if len(past) >= 4:
                rows.append(dict(year=y, event=now.event.iloc[0], drv=c, guess=W.together(past.slope, past.error, W.REAL)[0], real=W.together(now.slope, now.error, 1e3)[0], stints=len(past)))
    return pd.DataFrame(rows)


def tidy(x, digits=3):
    if isinstance(x, dict):
        return {k: tidy(v, digits) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [tidy(v, digits) for v in x]
    return round(float(x), digits) if isinstance(x, (float, np.floating)) else int(x) if isinstance(x, np.integer) else x


def stint(r):
    return dict(kind=S.SHORT[r.kind], start=r.start, laps=r.laps, more=r.slope, low=r.slope - 1.96 * r.error, high=r.slope + 1.96 * r.error)


def page(race, d, wear, rows, past):
    """The tyres of one race for the website: every stint, and where it was dry the wear of the field, each driver's laps without fuel and traffic, and the forecasts made after each lap."""
    k, d = (race["year"], t.event_key(race["year"], race["event"])), d.reset_index(drop=True)
    done = d[d.finished & d.compound.notna()].sort_values(["drv", "lap"])
    set_no = done.groupby("drv").new_tyres.cumsum()
    stints = {}
    for c, x in done.groupby("drv"):
        sets = [q for _, q in x.groupby(set_no[x.index])]
        stints[c] = [dict(kind=S.SHORT[q.compound.iloc[0]], first=int(q.lap.min()), last=int(q.lap.max()), age=int(q.life.iloc[0]) if np.isfinite(q.life.iloc[0]) else 1) for q in sets]
    out = dict(dry=W.is_dry(d), total=int(d.lap.max()), stints=stints)
    ahead = dict(dry=out["dry"], far=F.FAR, first=F.FIRST)
    if out["dry"]:
        f, every = P.fit(d), P.with_traffic(d)
        n, lap = len(f["tyres"]), f["b"]["lap"]
        q = every[every.clean & every.compound.isin(f["tyres"]) & every.life.notna()].sort_values(["drv", "lap"])
        p = P.parts(q, f["laps"], f["tyres"])
        fuel_and_track, held = p["lap"] @ f["b"]["lap"], p["traffic"] @ f["b"]["traffic"]
        q = q.assign(own=q.time.to_numpy(float) - fuel_and_track - held,
                     base=[f["b"]["tyre"][f["tyres"].index(x)] for x in q.compound])
        pace = dict(zip(f["drivers"], f["b"]["driver"]))
        mine = wear[(wear.year == k[0]) & (wear.event == k[1])]
        out |= dict(wear={S.SHORT[x]: f["b"]["tyre"][n + i] for i, x in enumerate(f["tyres"])}, used={S.SHORT[x]: int((f["d"].compound == x).sum()) for x in f["tyres"]},
                    fuel=float(np.polyfit(np.arange(len(lap)), lap, 1)[0]),
                    # seconds against the driver's own pace on new tyres of that kind; fuel, track and traffic are taken out
                    laps={c: [[int(r.lap), S.SHORT[r.compound], int(r.life), r.own - pace[c] - r.base] for r in x.itertuples()] for c, x in q.groupby("drv") if c in pace},
                    own={c: [stint(r) for r in x.sort_values("start").itertuples()] for c, x in mine.groupby("drv")})
        usual, fuel = F.known_before(past, *k)
        r = F.rows_of(d, usual, fuel, future=False)
        before = rows[rows.year < k[0]]
        r["by"] = guess(learn(before), r)["no_tyres"]
        last = before[before.year == k[0] - 1]
        spare = guess(learn(before[before.year < k[0] - 1]), last)["no_tyres"]
        good = d[d.clean & d.time.notna()].sort_values(["drv", "lap"])
        wide = width(last.real.to_numpy(float) - spare, last.h)
        made = {}
        for (c, n), x in r.groupby(["drv", "lap"]):
            change = dict(change=(x.by - x["last"]).tolist(), line=(x.line - x["last"]).iloc[[0, -1]].tolist())
            made.setdefault(c, {})[int(n)] = dict(last=x["last"].iloc[0], kind=S.SHORT[x.kind.iloc[0]], age=int(x.age.iloc[0])) | change
        ahead |= dict(fuel=fuel, range=[wide[h] for h in range(1, F.FAR + 1)], times={c: {int(a): b for a, b in zip(x.lap, x.time)} for c, x in good.groupby("drv")}, made=made)
    for what, data in (("tyres", out), ("forecast", ahead)):
        (WEB / f"{race['id']}-{what}.json").write_text(json.dumps(tidy(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    return race["id"], out["dry"], tidy({x: out.get(x) for x in ("wear", "used", "fuel")})


def write(name, data):
    (g.ROOT / "results" / name).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(data, indent=1))


if __name__ == "__main__":
    laps = pd.read_parquet(KEEP / "laps.parquet")
    laps = laps[(laps.session == "Race") & (laps.year >= 2019)]
    normal = pd.read_parquet(KEEP / "normal_stops.parquet").drop_duplicates(["year", "event"])
    order = {(y, e): n for y, e, n in zip(normal.year, normal.event, normal["round"])}
    app = {(r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
    by = {k: d for k, d in laps.groupby(["year", "event"])}
    if sys.argv[1] == "rows":  # the slow part, once
        with ProcessPoolExecutor(g.WORKERS) as ex:
            fits = {k: f for k, f in ex.map(one_fit, by.items()) if f is not None}
            past = F.history(fits)
            recent = [k for k in fits if k[0] >= 2022]
            wear = pd.concat(ex.map(one_wear, [(k, by[k]) for k in recent]), ignore_index=True)
            rows = pd.concat(ex.map(one_rows, [(k, by[k], *F.known_before(past, *k), True) for k in recent]), ignore_index=True)
        wear.to_parquet(KEEP / "wear.parquet")
        rows.to_parquet(KEEP / "forecast_rows.parquet")
        past.to_parquet(KEEP / "wear_and_fuel.parquet")
        sys.exit(f"{len(wear)} stints, {len(rows)} forecasts" if wear.empty else 0)
    wear, rows, past = (pd.read_parquet(KEEP / f"{n}.parquet") for n in ("wear", "forecast_rows", "wear_and_fuel"))

    if sys.argv[1] == "app":
        for r in L.races("replay_races"):
            print(*page(r, by[r["year"], t.event_key(r["year"], r["event"])], wear, rows, past))
        sys.exit()
    s = season_so_far(wear, order)
    ids = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
    here = {i: s[(s.year == y) & (s.event == e)] for (y, e), i in ids.items()}
    s = s[(s.year >= 2024) & np.array([k not in app for k in zip(s.year, s.event)])]
    race = [f"{y} {e}" for y, e in zip(s.year, s.event)]
    repeat = []
    for (y, e, _), q in wear[(wear.year >= 2024) & (wear.error < 0.6)].groupby(["year", "event", "drv"]):
        if len(q) > 1 and (y, e) not in app:
            q = q.sort_values("start")
            repeat.append((W.together(q.slope[:-1], q.error[:-1], 1e3)[0], q.slope.iloc[-1]))
    write("wear_check.json", dict(races=len(set(race)), drivers_and_races=len(s), miss_s_for_10_laps=ranged((s.guess - s.real).abs(), race),
                                  miss_same_line=ranged(s.real.abs(), race), better_by=ranged(s.real.abs() - (s.guess - s.real).abs(), race),
                                  link_between_stints_of_one_race=round(float(np.corrcoef(np.array(repeat).T)[0, 1]), 3),
                                  link_over_the_season=round(float(np.corrcoef(s.guess, s.real)[0, 1]), 3), pairs_of_stints=len(repeat),
                                  app_races={i: dict(drivers=len(q), miss_s_for_10_laps=round(float((q.guess - q.real).abs().mean()), 2), same_line=round(float(q.real.abs().mean()), 2))
                                             for i, q in here.items() if len(q)}))

    parts, bounds = [], {}
    for y in (2024, 2025):
        before = rows[rows.year < y]
        m, test = learn(before), rows[rows.year == y]  # the races of the app are taken out below and reported on their own
        last = before[before.year == y - 1]
        older = learn(before[before.year < y - 1])
        spare = guess(older, last)
        bounds[y] = {k: width(last.real.to_numpy(float) - spare[k], last.h) for k in ("simple", "trees", "no_tyres")}
        parts.append(test.assign(**{f"by_{k}": v for k, v in guess(m, test).items()}))
    d = pd.concat(parts)
    of_app = np.array([k in app for k in zip(d.year, d.event)])
    shown, d = d[of_app], d[~of_app]
    race = (d.year.astype(str) + " " + d.event).to_numpy()
    miss = {k: (d[f"by_{k}"] - d.real).abs() for k in ("line", "same", "simple", "trees")}
    gain = ranged(miss["simple"] - miss["trees"], race)
    winner = "trees" if gain["low"] > 0 else "simple"
    low, high = (np.array([bounds[y][winner][h][i] for y, h in zip(d.year, d.h)]) for i in (0, 1))
    off = d.real - d[f"by_{winner}"]
    own = {}
    for (y, e), q in shown.groupby(["year", "event"]):
        lo, hi = (np.array([bounds[y][winner][h][i] for h in q.h]) for i in (0, 1))
        late = q.real - q[f"by_{winner}"]
        own[ids[y, e]] = dict(forecasts=len(q), miss_s=round(float(late.abs().mean()), 2),
                              line_s=round(float((q.by_line - q.real).abs().mean()), 2), no_change_s=round(float((q.by_same - q.real).abs().mean()), 2),
                              within_range=round(float(((late >= lo) & (late <= hi)).mean()), 2))
    plain, extra, late = d.real - d.by_no_tyres, (d.by_no_tyres - d.real).abs(), shown.real - shown.by_no_tyres
    inside = pd.Series([bounds[y]["no_tyres"][h][0] <= v <= bounds[y]["no_tyres"][h][1] for y, h, v in zip(d.year, d.h, plain)], index=d.index)
    held = pd.Series([bounds[y]["no_tyres"][h][0] <= v <= bounds[y]["no_tyres"][h][1] for y, h, v in zip(shown.year, shown.h, late)], index=shown.index)
    write("forecast_check_2.json", dict(races=len(set(race)), forecasts=len(d), miss_s=dict(no_tyres=ranged(extra, race), **{k: ranged(miss[k], race) for k in ("trees", "same", "line")}),
                                        better_than={k: ranged(miss[k] - extra, race) for k in ("same", "line")}, with_tyres_better_by=ranged(extra - miss["trees"], race),
                                        within_range=ranged(inside, race),
                                        app_races={ids[k]: dict(forecasts=len(q), miss_s=round(float(late[q.index].abs().mean()), 2), line_s=round(float((q.by_line - q.real).abs().mean()), 2),
                                                                no_change_s=round(float((q.by_same - q.real).abs().mean()), 2), within_range=round(float(held[q.index].mean()), 2))
                                                   for k, q in shown.reset_index(drop=False).set_index("index").groupby(["year", "event"])}))
    write("forecast_check.json", dict(app_races=own, races=len(set(race)), forecasts=len(d), miss_s={k: ranged(v, race) for k, v in miss.items()},
                                      simple_better_than_line=ranged(miss["line"] - miss["simple"], race), trees_better_than_simple=gain,
                                      winner=winner, winner_better_than_line=ranged(miss["line"] - miss[winner], race),
                                      winner_better_than_no_change=ranged(miss["same"] - miss[winner], race), within_range=ranged((off >= low) & (off <= high), race),
                                      by_distance={int(h): {k: round(float(miss[k][d.h == h].mean()), 3) for k in miss} for h in (1, 3, 5, 10)}))
