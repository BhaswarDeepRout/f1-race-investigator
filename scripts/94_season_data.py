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
from f1ri import ahead as A
from f1ri import f1db as F
from f1ri import gitstore as g
from f1ri import reliability as Y
from f1ri import season as N
from f1ri import windows as W
from f1ri.places import known_as

place = N.place
save = importlib.import_module("66_incident_data").write
ROUNDS = 2000
CHOSEN = json.loads((g.ROOT / "results" / "round2_part2_choices.json").read_text(encoding="utf-8"))  # round 2, on 2018 to 2023


def table(name, year):
    d = pd.read_parquet(g.DATA / "shared" / f"season_{name}.parquet")
    return d[d.year <= min(year, g.LAST)].reset_index(drop=True)


def num(x, digits=3):
    return None if x is None or x != x else round(float(x), digits)


def calendar(cars, wet, year, event):
    q = cars[cars.year == year].drop_duplicates("event").sort_values("date")
    return [dict(event=e, name=place(e), date=d, wet=bool(wet.get((year, e), False)), here=e == event) for e, d in zip(q.event, q.date)]


def normal(d):
    """Without the race in which some cars drove slowly on purpose."""
    return d[(d.year != N.SLOWED[0]) | (d.event != N.SLOWED[1])]


def fit(year, event, date, level, quali, circuits, raw, rain, uses_circuit):
    """The pace that recent races and qualifying foretell, and what the kind of circuit would have changed. Only what is used is in `forecast`."""
    s = CHOSEN["fit"]["setting"]

    def ahead(a, b):
        f = A.of_race(a, b, circuits, A.seen_there(a), year, event, date, [s])
        return f.assign(forecast=f.forecast - (0 if uses_circuit else f.suits)).sort_values("forecast")

    sofar = level[(level.year == year) & (level.date < date)]
    if sofar.event.nunique() < N.LEARN:  # early in a season nothing is foretold
        return dict(few=dict(needed=N.LEARN, races=int(sofar.event.nunique())), slowed=False, teams=[])
    f, less = ahead(level, quali), ahead(normal(level), normal(quali)).set_index("team").forecast
    slowed = (year, event) == N.SLOWED or bool(len(f) and (f.set_index("team").forecast - less).abs().max() > 0)
    real = level[(level.year == year) & (level.event == event)].set_index("team").v
    old = raw[(raw.event == known_as(year, event)) & (raw.date < date)].sort_values("date")  # a race that moved to another circuit has no past there
    before = raw[(raw.year == year) & (raw.date < date)].sort_values("date").iloc[-1]
    last = level[(level.year == year) & (level.date < date)].sort_values("date").event.iloc[-1]

    def shares(r):
        return {k: num(r[k]) for k in N.TRAITS}

    return dict(slowed=slowed, uses_circuit=uses_circuit, half=s["half"], quali=s["quali"], wet=rain, last_dry=place(last),
        previous=dict(name=place(before.event), event=before.event, year=int(before.year), **shares(before)),
                here=dict(name=place(event), year=int(old.iloc[-1].year), **shares(old.iloc[-1])) if len(old) else None,
                teams=[dict(team=r.team, last=num(r.last), average=num(r.average), forecast=num(r.forecast),
                            suits=num(r.suits), without=num(less.get(r.team)) if slowed else None, races=int(r.races), real=num(real.get(r.team))) for r in f.itertuples()])


def of_races(d, team, days, digits=3):
    q = d[d.team == team].set_index("event").v
    return [num(q.get(r["event"]), digits) for r in days]


def clearest(m, days):
    """Whether a change in one team's season stands out, and how the second half of it compares with the first.

    The race of a change is not given: round 2 found it no better than by taking the middle."""
    m = m.sort_values("date")
    v = m.v.to_numpy(float)
    p, k = N.chance_of(v, "step", ROUNDS), len(v) // 2
    at = {r["event"]: i for i, r in enumerate(days)}[m.event.iloc[k]]
    return dict(chance=num(p, 4), reported=bool(p <= N.SURE), change=dict(at=at, size=num(v[k:].mean() - v[:k].mean(), 6), before=num(v[:k].mean()), after=num(v[k:].mean()))), m.date.iloc[k]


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


def development(days, level, quali_level, done, less, quali):
    """Recent form is the level that round 2 checked: races as they were, the newest ones most, and a share from qualifying. The trend is looked for with the kind of circuit taken out."""
    teams, s = {}, CHOSEN["development"]["setting"]
    for team, m in done.groupby("team"):
        m = m.sort_values("date")
        v, form, ran, timed = m.v.to_numpy(float), [], level[level.team == team], quali_level[quali_level.team == team]
        for r in days:
            a, b = (d.v[d.date <= r["date"]].to_numpy(float) for d in (ran, timed))
            form.append(num(A.moving(a, b, s["half"], s["quali"])) if len(a) else None)
        q = quali[quali.team == team].sort_values("date").v.to_numpy(float)
        p = N.chance_of(v, "trend", ROUNDS) if N.enough(len(v)) else None
        teams[team] = dict(form=form, races=len(v), trend=num(N.trend(v[None])[0], 6) if p is not None else None, chance=num(p, 4), reported=p is not None and p <= N.SURE,
                           qualifying=num(N.trend(q[None])[0]) if len(q) >= 3 * N.LEAST else None)
        if less is not None:
            w = less[less.team == team].sort_values("date").v.to_numpy(float)
            p = N.chance_of(w, "trend", ROUNDS)
            teams[team]["without"] = dict(trend=num(N.trend(w[None])[0], 6), chance=num(p, 4), reported=p <= N.SURE)
    return dict(slowed=less is not None, sure=N.SURE, half=s["half"], quali=s["quali"], days=days, teams=teams)


def setup(year, event, lean, race):
    """The two speeds side by side. Their difference was the guess of round 1; it says no more than the speed on the straights alone."""
    here = lean[(lean.year == year) & (lean.event == event)]
    speed = N.usual_speed(W.unpack(np.load(g.DATA / "points" / str(year) / f"{event}.npz")["points"]))
    parts = N.measured(speed)  # the same points that the speeds are read at, and nothing else
    return dict(least=N.CLEAR_LAPS, sections=[dict(start=num(a, 5), end=num(b, 5), kind=k) for k, p in parts.items() for a, b in N.stretches(p, len(speed))],
                teams={r.team: dict(straight=num(r.straight, 1), slow=num(r.slow, 1), fast=num(r.fast, 1), laps=int(r.laps)) for r in here.itertuples()})


def with_reasons(cars):
    """How each race ended for each car, by F1DB's reason in every season. Whether a car took the flag comes from the published results."""
    why = {(y, r["event"], F.codes().get((y, c["driverId"]))): c.get("reasonRetired") or "" for y in sorted(set(cars.year)) for r in F.season(y) for c in r["race"]}
    said = [why.get(k, "") for k in zip(cars.year, cars.event, cars.drv)]
    return cars.assign(why=said, end=[e if e in ("did not start", "disqualified", "finished") else Y.named(w) for e, w in zip(cars.end, said)])


def reliability(year, event, date, cars):
    """Failures of the car only. Every team gets the field's share as its chance, because the teams' own records foretold no better; the records are shown beside it."""
    since = year - CHOSEN["reliability"]["setting"]["seasons_before"]
    cars = with_reasons(cars.assign(key=cars.team.map(lambda x: Y.SAME.get(x, x))))
    cars["stop"] = cars.end == "mechanical"
    here, ran = cars[(cars.year == year) & (cars.event == event)], cars[(cars.date < date) & (cars.year >= since) & (cars.end != "did not start")]
    field, teams = float(ran.stop.mean()), {}
    for team, key in here.drop_duplicates("team")[["team", "key"]].itertuples(index=False):
        q = ran[ran.key == key]
        now = q[q.year == year]
        s, low, high = Y.record(int(q.stop.sum()), len(q))
        teams[team] = dict(starts=len(q), failures=int(q.stop.sum()), crashes=int((q.end == "crash").sum()), share=num(s), low=num(low), high=num(high),
                           season=dict(starts=len(now), **{k: int((now.end == k).sum()) for k in Y.ENDS[:-1]}))
    seen = CHOSEN["reliability"]["reasons_compared"]
    done = int(here.race_laps.max())
    return dict(laps=done, since=since, field=num(field), reasons=dict(stops=seen["stops"], same=seen["same"]), teams=teams,
                cars=[dict(drv=r.drv, team=r.team, laps=int(r.laps), end=r.end) | (dict(why=r.why.lower()) if r.why and r.end not in ("finished", "did not start",
                    "disqualified") else {}) for r in here.sort_values("laps", ascending=False).itertuples()])


def outline_before(race, year, event):
    """The circuit of the race before, for the outline that turns into this one."""
    f = g.ROOT / "web" / "public" / "data" / "circuits"
    drawn = [q for y in (year, year - 1) if (q := f / f"{y}-{(event if y == year else known_as(year, event)).replace('-grand-prix', '')}.json").exists()]  # the same circuit, a year older if need be
    old = json.loads(drawn[0].read_text(encoding="utf-8"))
    save(race, "before", dict(name=place(event), points=[round(x) for x in old["points"][: len(old["points"]) // 8 * 8]]), 0)


def one(race, year, event, write):
    pace, circuits, cars = table("pace", year), table("circuits", year), table("cars", year)
    level, wet = N.race_level(pace), pace.groupby(["year", "event"]).wet.any()
    date, C, season = cars[(cars.year == year) & (cars.event == event)].date.iloc[0], N.Circuits(circuits), level[level.year == year]
    days, check = calendar(cars, wet, year, event), json.loads((g.ROOT / "results" / "fit_check_2.json").read_text(encoding="utf-8"))
    timed = N.qualifying_level(table("qualifying", year))
    now = timed[timed.year == year]  # empty where the source has no table of official qualifying, as in 2026
    done, quali = N.without_circuit(season, C), N.without_circuit(now, C) if len(now) else now
    less = N.without_circuit(normal(season), C) if year == N.SLOWED[0] else None
    lean, helps = N.leaning(table("telemetry", year)), check["better_than_without_circuit"]["low"] > 0
    parts = json.loads((g.DATA / "shared" / "season_parts.json").read_text(encoding="utf-8"))
    write(race, "fit", fit(year, event, date, level, timed, C, circuits, bool(wet.get((year, event), False)), helps))
    if write is save:
        earlier = circuits[(circuits.year == year) & (circuits.date < date)].sort_values("date").event
        if len(earlier):
            outline_before(race, year, earlier.iloc[-1])
    write(race, "upgrades", upgrades(year, days, done, less, quali, parts), 6)  # six digits, so that the page rounds only once
    write(race, "development", development(days, season, now, done, less, quali), 6)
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
