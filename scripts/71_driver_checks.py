"""The checks of batch 4, each on races that were not used to build it, and the app's races alone.

    python scripts/71_driver_checks.py            all of them
    python scripts/71_driver_checks.py similar    only one: fingerprint, similar, perfect, progress or pressure

Writes results/fingerprint_races.json, similar_check.json, perfect_check.json, progress_check.json and pressure_check.json.
"""

import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import fingerprint as P4
from f1ri import form as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import perfect as P
from f1ri import season as N
from f1ri import similar as Q
from f1ri import slow as S
from f1ri import text as t

APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
SAVED = dict(network="1-{y}-1-{s}-16score", lightgbm="0-{y}-1-{s}-200score")


def write(name, data):
    (g.ROOT / "results" / name).write_text(json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(name, json.dumps(data, ensure_ascii=False))


def ranged(v):
    return dict(zip(("value", "low", "high"), (round(x, 4) for x in F.spread(v))))


def race_table():
    d = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    d = d[d.session == "Race"]
    assert d.year.max() <= g.LAST, "2026 is locked"
    return d


# --- Driver fingerprint: only the answers that were saved in Milestone 4 ---

def saved(year):
    """The rows that were scored then, and the average chances of three runs for each model."""
    rows = {y: pd.read_parquet(g.DATA / "models" / f"corners-{y}.parquet") for y in (*P4.SEASONS[year], year)}
    learn, q = pd.concat([rows[y] for y in P4.SEASONS[year]], ignore_index=True), rows[year]
    weekends = learn.drop_duplicates(["year", "event", "driver"]).driver.value_counts()
    drivers = sorted(set(weekends[weekends >= P4.ENOUGH].index) & set(q.driver))
    q = q[q.driver.isin(drivers)].reset_index(drop=True)
    p = {}
    for model, name in SAVED.items():
        runs = []
        for s in (0, 1, 2):
            z = np.load(g.DATA / "models" / "fingerprint" / f"{name.format(y=year, s=s)}.npz")
            runs.append(next(z[k] for k in z.files if z[k].ndim == 2))
        p[model] = np.mean(runs, axis=0)
        assert p[model].shape == (len(q), len(drivers))
    return q, drivers, p


def fingerprint():
    out, score = {}, json.loads((g.ROOT / "results" / "fingerprint.json").read_text(encoding="utf-8"))
    for race, (y, e) in APP.items():
        q, drivers, p = saved(y)
        here = np.flatnonzero(q.event == e)
        d, number = q.iloc[here], {c: i for i, c in enumerate(drivers)}
        true, row = d.driver.map(number).to_numpy(), np.arange(len(d))
        crew = d.drop_duplicates(["driver"]).groupby("team").driver.apply(list)
        mate = np.array([next((number[o] for o in crew[k] if o != c), -1) for k, c in zip(d.team, d.driver)])
        n, b = p["network"][here], p["lightgbm"][here]
        both = mate >= 0
        out[race] = dict(corners=len(d), drivers=int(d.driver.nunique()), right=round(float((n.argmax(1) == true).mean()), 3), lightgbm=round(float((b.argmax(1) == true).mean()), 3),
                         chance=round(1 / len(drivers), 3), against_teammate=round(float((n[row, true] > n[row, mate])[both].mean()), 3))
    s = score["scores"][score["winner"]]["100%"]
    write("fingerprint_races.json", dict(source="saved answers of Milestone 4, nothing trained or scored again", score=s["driver"]["mean"], app_races=out))


# --- Find similar laps ---

def similar_race(f):
    y = int(f.parent.name)
    z = np.load(f)
    lap = race_table()
    lap = lap[(lap.year == y) & (lap.event == f.stem)][["drv", "lap", "s1", "s2", "s3", "compound", "clean", "flag", "in_lap", "out_lap"]]
    info = pd.DataFrame(dict(drv=z["driver"], team=z["team"], lap=z["lap"].astype(int))).merge(lap, on=["drv", "lap"], how="left")
    info["wet"] = info.compound.isin(Q.WET)
    keep = (info.clean & (info.flag == "clear") & ~info.in_lap & ~info.out_lap).to_numpy(bool)
    r = Q.judge(*Q.race_laps(z["points"][keep], info[keep].reset_index(drop=True)))
    return None if r is None else r | dict(race=f"{y} {f.stem}")


def shown_laps(race):
    """The laps that the page offers: clean ones, without a flag or a pit stop, that have a speed trace in the race's file."""
    f = S.Full(race)
    shown = {(c, q["lap"]) for c, v in json.loads((g.ROOT / "web" / "public" / "data" / "races" / f"{race}-traces.json").read_text(encoding="utf-8"))["laps"].items() for q in v}
    rows = f.table.set_index(["drv", "lap"])
    clean = rows.clean & (rows.flag == "clear") & ~rows.in_lap & ~rows.out_lap
    keep = [k for k in f.row if k in shown and k in rows.index and clean[k]]
    info = rows.loc[keep].reset_index()[["drv", "team", "lap", "s1", "s2", "s3", "compound"]]
    info["wet"] = info.compound.isin(Q.WET)
    return Q.race_laps(f.points[[f.row[k] for k in keep]], info)


def similar_app(race):
    return race, Q.judge(*shown_laps(race))


def similar():
    skip = {f"{y} {e}" for y, e in APP.values()}
    files = [f for y in (2024, 2025) for f in sorted((g.DATA / "points" / str(y)).glob("*.npz")) if f"{y} {f.stem}" not in skip]
    with ProcessPoolExecutor(5) as ex:
        d = pd.DataFrame([r for r in ex.map(similar_race, files) if r])
        app = dict(ex.map(similar_app, APP))
    kinds = ("similar", "random", "same_lap_time")
    write("similar_check.json", dict(races=len(d), laps=int(d.laps.sum()), sector_balance_s={k: round(float(d[k].mean()), 4) for k in kinds},
                                     pedals_differ={k: round(float(d[f"{k}_pedals"].mean()), 4) for k in kinds},
                                     better_than_random_s=ranged(d.random - d.similar),
                                     better_than_same_lap_time_s=ranged(d.same_lap_time - d.similar), races_where_better_than_random=int((d.similar < d.random).sum()),
                                     app_races={k: {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()} for k, v in app.items()}))


# --- Perfect lap ---

BUILT_ON = ("abu-dhabi-grand-prix", "australian-grand-prix", "austrian-grand-prix")


def classified(text):
    """Car number and best lap of the session from one of the FIA's classifications: every time in a row belongs to that car, and the quickest is its best."""
    out = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        n = next((int(c) for c in cells[1:3] if re.fullmatch(r"\d{1,2}", c)), None)
        times = [60 * int(a) + float(b) for a, b in re.findall(r"\b(\d):(\d\d\.\d{3})\b", line)]
        if line.startswith("|") and n is not None and times:
            out[n] = round(min(times), 3)
    if out:
        return out
    # Some lists were read as one line of names and a table whose columns are cut in the middle of a time.
    cars = [int(n) for _, n in re.findall(r"(?<![\d.])(\d{1,2}) (\d{1,2}) [^\W\d_][\w'’.-]* (?:[^\W\d_][\w'’.-]* )?[^\W\d_]{3,}", text)]
    rows = [re.findall(r"\b(\d):(\d\d\.\d{3})\b", line.strip().strip("|").replace(" | ", "")) for line in text.splitlines() if line.startswith("|") and "---" not in line]
    return {n: round(min(60 * int(a) + float(b) for a, b in q), 3) for n, q in zip(cars, rows) if q} if len(cars) == len(rows) else {}


def perfect():
    tree, race = g.tree("DDocs"), P.on_track(race_table())
    lists = {p: b for p, b in tree.items() if p.startswith("extracted/2018") and "sector" in p and p.endswith(".md") and p.split("/")[2] not in BUILT_ON}
    g.fetch("DDocs", list(lists.values()))
    quali, race18, rows, unread = P.session_laps(2018, "Qualifying"), race[race.year == 2018], [], []
    for p, b in g.read_many("DDocs", lists):
        event, session = p.split("/")[2], "Qualifying" if "_q0_" in p else "Race"
        d = (quali if session == "Qualifying" else race18)
        d, o = d[d.event == event], P.official(b.decode("utf-8", "ignore"))
        if not o:
            unread.append(f"{event} {session}")
            continue
        number = pd.to_numeric(d.dNum).astype(int)
        for k, s in enumerate(P.SECTORS):
            mine = d.groupby(number)[s].min()
            for car, v in o[k].items():
                x = mine.get(car, np.nan)
                rows.append(dict(event=event, session=session, car=car, sector=s, official=v, mine=float(x), same=bool(abs(x - v) < 0.0005)))
    d = pd.DataFrame(rows)
    wrong = d[~d.same]
    app = {}
    for r, (y, e) in APP.items():
        q = P.session_laps(y, "Qualifying", [e])
        docs = {p: b for p, b in tree.items() if re.fullmatch(rf"extracted/{y}/[^/]+/final-(qualifying|race)-classification\.md", p) and t.event_key(y, p.split("/")[2]) == e}
        g.fetch("DDocs", list(docs.values()))
        official = {("Qualifying" if "qualifying" in p else "Race"): classified(b.decode("utf-8", "ignore")) for p, b in g.read_many("DDocs", docs)}
        app[r] = {}
        for session, table in (("Qualifying", q), ("Race", race[(race.year == y) & (race.event == e)])):
            best = {int(float(n)): P.best(v) for n, v in table.groupby(pd.to_numeric(table.dNum))}
            best = {n: v for n, v in best.items() if v}
            both = [n for n in best if n in official.get(session, {})]
            app[r][session] = dict(drivers=len(best), in_the_classification=len(both), same_best_lap=sum(abs(best[n]["real"] - official[session][n]) < 0.0005 for n in both),
                                   middle_gain_s=round(float(np.median([v["real"] - v["perfect"] for v in best.values()])), 3),
                                   already_perfect=sum(abs(v["real"] - v["perfect"]) < 0.0005 for v in best.values()))
    write("perfect_check.json", dict(sessions=int(d.groupby(["event", "session"]).ngroups), values=len(d), same=int(d.same.sum()), share=round(float(d.same.mean()), 5), lists_not_readable=unread,
                                     without_a_time=int(wrong.mine.isna().sum()), wrong_in={f"{e} {s}": int(n) for (e, s), n in wrong.groupby(["event", "session"]).size().items()}, app_races=app))


# --- Driver progress, pressure and rain ---

def progress():
    pace = pd.read_parquet(g.DATA / "shared" / "form_pace.parquet")
    s = F.seasons(pace)
    d = F.ahead(s, (2024, 2025))
    by = d.groupby("drv")[["order", "shuffled", "average"]].mean()  # a driver counts once
    app = {}
    for r, (y, e) in APP.items():
        q = pace[pace.year == y]
        day = q.date[q.event == e].iloc[0]
        rows = [dict(real=x.gap, season=q[(q.drv == x.drv) & (q.mate == x.mate) & (q.date < day)].gap.median()) for x in q[q.event == e].itertuples()]
        v = pd.DataFrame(rows).dropna()
        app[r] = dict(pairs=len(v) // 2, miss_season=round(float((v.real - v.season).abs().mean()), 3), miss_level=round(float(v.real.abs().mean()), 3))
    normal = pace[(pace.year != N.SLOWED[0]) | (pace.event != N.SLOWED[1])]  # some cars drove slowly on purpose at Monaco 2025
    n = F.ahead(F.seasons(normal), (2024, 2025)).groupby("drv")[["order", "shuffled", "average"]].mean()
    old, new = (x[x.year == N.SLOWED[0]].set_index("drv").gap for x in (s, F.seasons(normal)))
    without = dict(better_than_shuffled=ranged(n.shuffled - n.order), largest_move_of_a_season_percent=round(float((new - old).abs().max()), 3), seasons_that_change_sides=int((new * old < 0).sum()))
    write("progress_check.json", dict(drivers=len(by), seasons_predicted=len(d), miss_percent={k: round(float(by[k].mean()), 4) for k in by}, better_than_shuffled=ranged(by.shuffled - by.order),
                                      average_better_than_line=ranged(by.order - by.average), driver_seasons=len(s), without_monaco_2025=without, app_races=app))


def pressure():
    c = pd.read_parquet(g.DATA / "shared" / "form_change.parquet")
    out = dict(hold=F.HOLD, kinds={}, app_races={r: {} for r in APP})
    for k in F.KINDS:
        q, rows = c[c.kind == k], []
        for y in (2024, 2025):
            old = q[q.year < y]
            for r in q[q.year == y].itertuples():
                field, own = F.expected_change(old, r.drv)
                rows.append(dict(race=f"{y} {r.event}", own_laps=abs(r.change), field=abs(r.change - field), driver=abs(r.change - own)))
        d = pd.DataFrame(rows)
        by = d.groupby("race")[["own_laps", "field", "driver"]].mean()
        gain = {n: ranged(by[n] - by.driver) for n in ("own_laps", "field")}
        each = q[q.year.isin((2024, 2025))].groupby(["year", "event"]).change.mean()
        out["kinds"][k] = dict(races=len(by), figures=len(d), field_change_s=ranged(each), miss_s={n: round(float(by[n].mean()), 4) for n in by}, driver_better_than=gain,
                               field_better_than_own_laps=ranged(by.own_laps - by.field), drivers_differ=bool(min(v["low"] for v in gain.values()) > 0))
        for r, (y, e) in APP.items():
            v = by.loc[f"{y} {e}"] if f"{y} {e}" in by.index else None
            now = q[(q.year == y) & (q.event == e)].change
            out["app_races"][r][k] = None if v is None else dict(drivers=len(now), change_s=round(float(now.mean()), 3), miss_s={n: round(float(v[n]), 3) for n in by})
    write("pressure_check.json", out)


if __name__ == "__main__":
    for f in (fingerprint, similar, perfect, progress, pressure):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]:
            f()
