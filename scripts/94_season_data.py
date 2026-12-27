"""The files behind the five pages of batch 6: web/public/data/races/<race>-fit.json, -upgrades.json, -development.json, -setup.json and -reliability.json.

    python scripts/94_season_data.py               the three races of the app
    python scripts/94_season_data.py try 2023 monaco-grand-prix    one older race, printed and not saved
"""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import gitstore as g
from f1ri import reliability as Y
from f1ri import season as N
from f1ri import windows as W

place = N.place
save = importlib.import_module("66_incident_data").write
ROUNDS = 2000


def table(name, year):
    d = pd.read_parquet(g.DATA / "shared" / f"season_{name}.parquet")
    return d[d.year <= min(year, 2025)].reset_index(drop=True)


def num(x, digits=3):
    return None if x is None or x != x else round(float(x), digits)


def calendar(cars, wet, year, event):
    q = cars[cars.year == year].drop_duplicates("event").sort_values("date")
    return [dict(event=e, name=place(e), date=d, wet=bool(wet.get((year, e), False)), here=e == event) for e, d in zip(q.event, q.date)]


def normal(d):
    """Without the race in which some cars drove slowly on purpose."""
    return d[(d.year != N.SLOWED[0]) | (d.event != N.SLOWED[1])]


def fit(year, event, date, level, circuits, raw, rain, uses_circuit):
    f, less = N.forecast(level, circuits, year, event, date), N.forecast(normal(level), circuits, year, event, date).set_index("team")
    col = "fit" if uses_circuit else "recent"
    slowed = (year, event) == N.SLOWED or bool(len(f) and (f.set_index("team")[col] - less[col]).abs().max() > 0)
    real = level[(level.year == year) & (level.event == event)].set_index("team").v
    old = raw[(raw.event == event) & (raw.date < date)].sort_values("date").iloc[-1]
    before = raw[(raw.year == year) & (raw.date < date)].sort_values("date").iloc[-1]
    last = level[(level.year == year) & (level.date < date)].sort_values("date").event.iloc[-1]

    def shares(r):
        return {k: num(r[k]) for k in N.TRAITS}

    return dict(slowed=slowed, uses_circuit=uses_circuit, wet=rain, last_dry=place(last), previous=dict(name=place(before.event), event=before.event, year=int(before.year), **shares(before)),
                here=dict(name=place(event), year=int(old.year), **shares(old)),
                teams=[dict(team=r.team, last=num(r.last), average=num(r.average), forecast=num(r.fit if uses_circuit else r.recent),
                            suits=num(r.suits), without=num(less[col].get(r.team)) if slowed else None, races=int(r.races), real=num(real.get(r.team)))
                       for r in f.sort_values("fit" if uses_circuit else "recent").itertuples()])


def of_races(d, team, days, digits=3):
    q = d[d.team == team].set_index("event").v
    return [num(q.get(r["event"]), digits) for r in days]


def clearest(m, days):
    """The clearest change in one team's season, the races at which it could have started, and whether it stands out."""
    m = m.sort_values("date")
    v = m.v.to_numpy(float)
    _, k, size = (x[0] for x in N.step(v[None]))
    p = N.chance_of(v, "step", ROUNDS)
    place = {r["event"]: i for i, r in enumerate(days)}
    at, first, last = (place[m.event.iloc[int(i)]] for i in (k, *N.starts(v)))
    return dict(chance=num(p, 4), reported=bool(p <= N.SURE), change=dict(at=at, first=first, last=last, size=num(size, 6), before=num(v[:k].mean()), after=num(v[k:].mean()))), m.date.iloc[int(k)]


def upgrades(year, days, done, less, quali, parts):
    teams = {}
    for team, m in done.groupby("team"):
        m = m.sort_values("date")
        v, row = m.v.to_numpy(float), dict(pace=of_races(done, team, days), races=len(m), change=None, chance=None)
        said = [parts.get(f"{year}/{r['event']}", {}).get("teams", {}).get({"RB": "Racing Bulls"}.get(team, team)) for r in days]
        row["parts"] = [sorted(set(p)) if p is not None else None for p in said]
        if N.enough(len(v)):
            q, (found, day) = quali[quali.team == team], clearest(m, days)
            row |= found
            row["change"]["qualifying"] = num(q.v[q.date >= day].mean() - q.v[q.date < day].mean())
            row["without"] = clearest(less[less.team == team], days)[0] if less is not None else None
        teams[team] = row
    return dict(sure=N.SURE, least=N.LEAST, slowed=less is not None, days=days, links=[parts.get(f"{year}/{r['event']}", {}).get("link") for r in days], teams=teams)


def development(days, done, less, quali):
    teams = {}
    for team, m in done.groupby("team"):
        m = m.sort_values("date")
        v, seen, form = m.v.to_numpy(float), dict(zip(m.event, m.v)), []
        have = []
        for r in days:
            if r["event"] in seen:
                have.append(seen[r["event"]])
            w = N.recent(len(have))
            form.append(num((np.array(have) * w).sum() / w.sum()) if have else None)
        q = quali[quali.team == team].sort_values("date").v.to_numpy(float)
        p = N.chance_of(v, "trend", ROUNDS) if N.enough(len(v)) else None
        teams[team] = dict(form=form, races=len(v), trend=num(N.trend(v[None])[0], 6) if p is not None else None, chance=num(p, 4), reported=p is not None and p <= N.SURE,
                           qualifying=num(N.trend(q[None])[0]) if len(q) >= 3 * N.LEAST else None)
        if less is not None:
            w = less[less.team == team].sort_values("date").v.to_numpy(float)
            p = N.chance_of(w, "trend", ROUNDS)
            teams[team]["without"] = dict(trend=num(N.trend(w[None])[0], 6), chance=num(p, 4), reported=p <= N.SURE)
    return dict(slowed=less is not None, sure=N.SURE, half=N.HALF, days=days, teams=teams)


def setup(year, event, lean, race):
    here = lean[(lean.year == year) & (lean.event == event)]
    speed = N.usual_speed(W.unpack(np.load(g.DATA / "points" / str(year) / f"{event}.npz")["points"]))
    parts = N.measured(speed)  # the same points that the speeds are read at, and nothing else
    return dict(least=N.CLEAR_LAPS, sections=[dict(start=num(a, 5), end=num(b, 5), kind=k) for k, p in parts.items() for a, b in N.stretches(p, len(speed))],
                teams={r.team: dict(guess=num(r.guess), usual=num(r.usual), straight=num(r.straight, 1), slow=num(r.slow, 1), fast=num(r.fast, 1), laps=int(r.laps)) for r in here.itertuples()})


def reliability(year, event, date, cars):
    cars = cars.assign(key=cars.team.map(lambda x: Y.SAME.get(x, x)), stop=[Y.unexplained(e, n) for e, n in zip(cars.end, cars.noted)])
    here, ran = cars[(cars.year == year) & (cars.event == event)], cars[(cars.date < date) & (cars.year >= year - 1) & (cars.end != "did not start")]
    field, teams = float(ran.stop.mean()), {}
    for team, key in here.drop_duplicates("team")[["team", "key"]].itertuples(index=False):
        q = ran[ran.key == key]
        now = q[q.year == year]
        s, low, high = Y.share(int(q.stop.sum()), len(q), field)
        teams[team] = dict(starts=len(q), stops=int(q.stop.sum()), share=num(s), low=num(low), high=num(high), season=dict(starts=len(now), **{k: int((now.end == k).sum()) for k in Y.ENDS[:-1]}))
    named = cars[(cars.year >= 2019) & (cars.year <= 2023)].end.value_counts()
    done = int(here.race_laps.max())
    return dict(laps=done, since=year - 1, field=num(field), hold=Y.HOLD, named={k: int(named.get(k, 0)) for k in ("mechanical", "crash", "other", "unknown")}, teams=teams,
                cars=[dict(drv=r.drv, team=r.team, laps=int(r.laps), end=r.end) for r in here.sort_values("laps", ascending=False).itertuples()])


def outline_before(race, year, event):
    """The circuit of the race before, for the outline that turns into this one."""
    f = g.ROOT / "web" / "public" / "data" / "circuits"
    old = json.loads((f / f"{year}-{event.replace('-grand-prix', '')}.json").read_text(encoding="utf-8"))
    save(race, "before", dict(name=place(event), points=[round(x) for x in old["points"][: len(old["points"]) // 8 * 8]]), 0)


def one(race, year, event, write):
    pace, circuits, cars = table("pace", year), table("circuits", year), table("cars", year)
    level, wet = N.race_level(pace), pace.groupby(["year", "event"]).wet.any()
    date, C, season = cars[(cars.year == year) & (cars.event == event)].date.iloc[0], N.Circuits(circuits), level[level.year == year]
    days, check = calendar(cars, wet, year, event), g.ROOT / "results" / "fit_check.json"
    done, quali = N.without_circuit(season, C), N.without_circuit(N.qualifying_level(table("qualifying", year).query("year == @year")), C)
    less = N.without_circuit(normal(season), C) if year == N.SLOWED[0] else None
    lean, spread = N.leaning(table("telemetry", year)), json.loads((g.ROOT / "results" / "season_settings.json").read_text(encoding="utf-8"))["spread_kmh"]
    lean["guess"] = N.guess(lean, (spread["straight"], spread["corner"]))
    lean["usual"] = N.usual_before(lean, "guess")
    helps = check.exists() and json.loads(check.read_text(encoding="utf-8"))["circuit_helps"]["low"] > 0
    parts = json.loads((g.DATA / "shared" / "season_parts.json").read_text(encoding="utf-8"))
    write(race, "fit", fit(year, event, date, level, C, circuits, bool(wet.get((year, event), False)), helps))
    if write is save:
        outline_before(race, year, circuits[(circuits.year == year) & (circuits.date < date)].sort_values("date").event.iloc[-1])
    write(race, "upgrades", upgrades(year, days, done, less, quali, parts), 6)  # six digits, so that the page rounds only once
    write(race, "development", development(days, done, less, quali), 6)
    write(race, "setup", setup(year, event, lean, race))
    write(race, "reliability", reliability(year, event, date, cars))


if __name__ == "__main__":
    if sys.argv[1:2] == ["try"]:
        assert int(sys.argv[2]) <= 2023
        one("try", int(sys.argv[2]), sys.argv[3], lambda race, name, data, digits=3: print("\n", name, json.dumps(data, ensure_ascii=False)[:1500]))
    else:
        for r in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
            from f1ri import text as t

            one(r["id"], r["year"], t.event_key(r["year"], r["event"]), save)
            print(r["id"])
