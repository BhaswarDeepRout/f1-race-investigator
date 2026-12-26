"""One file a race for the simulation of tyre strategies: 2022 to 2025 to f1data, and the races of the app to the website. No telemetry is needed.

What is said about earlier seasons (tyres, traffic, stops, passing) comes only from seasons before the race.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import strategy as S
from f1ri import text as t

OUT, WEB = g.DATA / "strategy", g.ROOT / "web" / "public" / "data" / "races"
NOTHING = dict(base={"SOFT": -0.1, "MEDIUM": 0.0, "HARD": 0.2}, wear={}, near=[0.0, 0.0])
OLDEST = 2019  # the first season with today's names of the dry tyres
CAUGHT = 0.3  # seconds: this close at the end of the lap counts as caught, as in web/src/lib/strategy.ts
SHARED = 3.0  # how strongly one circuit's passing is pulled towards the usual circuit


def load():
    laps, stops = (pd.read_parquet(g.DATA / "shared" / f"{n}.parquet") for n in ("laps", "pit_stops"))
    normal = pd.read_parquet(g.DATA / "shared" / "normal_stops.parquet")
    laps, stops = (d[(d.session == "Race") & (d.year >= OLDEST)] for d in (laps, stops))
    return laps, stops, normal


def look_back(job):
    """One past race: tyres, traffic, what stops cost, and every pair of cars in which the second one would have caught the first on its clear lap: the moment the simulation asks about."""
    (y, e), d, stops = job
    d = d.reset_index(drop=True)
    f = S.judge(d, None, NOTHING)
    if f is None:
        return None
    n = int(d.lap.max())
    states = S.lap_states(d, n)
    if "over" not in stops:  # before 2022 no reason is known, so only the length decides
        stops = stops.assign(over=(stops.seconds - stops.seconds.median()).where(lambda v: v < 10))
    cost, pairs = S.stop_costs(d, stops, f, states), []
    for m in range(2, n + 1):
        if states[m - 1] != "g":
            continue
        q = list(d[(d.lap == m) & d.lST.notna()].sort_values("lST").itertuples())
        for a, c in zip(q, q[1:]):
            if c.lST - a.lST >= 1 or a.in_lap or a.out_lap or c.in_lap or c.out_lap or not (a.finished and c.finished) or not np.isfinite([a.time, c.time]).all():
                continue
            x = S.expected(f, c.drv, m, S.SHORT.get(c.compound, "?"), c.life if np.isfinite(c.life) else 1)
            if x is not None and c.lST + x < a.sesT + CAUGHT:
                pairs.append((y, e, a.time - x, c.sesT < a.sesT))
    return (y, e), S.W.is_dry(d), f, cost, pairs


def passing(pairs: pd.DataFrame, event: str) -> list[float]:
    """Chance of passing a car close ahead, as a logistic curve of how much faster the lap could have been: level and slope. The level is that circuit's own, pulled towards the usual."""
    x, y = np.clip(pairs.edge.to_numpy(), -2, 3), pairs.passed.to_numpy(float)

    def loss(w, x=x, y=y, extra=0.0):
        z = np.clip(w[0] + w[1] * x + extra, -30, 30)
        return np.log1p(np.exp(-z * (2 * y - 1))).sum()

    a, b = minimize(loss, [-4, 3], method="Nelder-Mead").x
    here = (pairs.event == event).to_numpy()
    shift = minimize(lambda w: loss([a + w[0], b], x[here], y[here]) + SHARED * w[0] ** 2 / 2, [0.0], method="Nelder-Mead").x[0] if here.sum() else 0.0
    return [float(a + shift), float(b)]


def build(job):
    (y, e), name, d, stops, normal, usual, rules = job
    d = S.P.with_traffic(d).sort_values(["drv", "lap"]).reset_index(drop=True)
    total, dry = int(d.lap.max()), S.W.is_dry(d)
    states = S.lap_states(d, total)
    began = float(d[d.lap == 1].lST.min())
    whole = S.judge(d, None, usual)
    if whole is None:
        return None
    cost = S.stop_costs(d, normal, whole, states)

    def stop_cost(upto):
        """Into and out of the pits, and the spread around it: stops of this race so far, pulled towards earlier seasons here."""
        c = cost if upto is None else cost[cost.lap + 1 <= upto]
        k = len(c) / (len(c) + 3)
        return [k * float(c[x].median() if len(c) else 0) + (1 - k) * usual["stop"][i] for i, x in enumerate(("into", "out"))]

    def tidy(f, n):
        return dict(pace={c: round(v, 3) for c, v in f["pace"].items()}, kinds={k: [round(x, 3) for x in v] for k, v in f["kinds"].items()},
                    stop=[round(x, 2) for x in stop_cost(n)])

    known = []
    for n in range(1, total + 1):
        f = S.judge(d, n, usual)
        known.append(None if f is None else tidy(f, n) | dict(lap=round(f["lap"][-1], 3), slow=round(S.slowed(d, f, n), 2) if states[n - 1] != "g" else 0))
    quick = []
    for n in range(1, total + 1):
        q = d[(d.lap == n) & d.finished]
        free = q[~q.in_lap & ~q.out_lap]
        q = free if len(free) >= len(q) / 2 else q  # the safety car sometimes leads everyone through the pit lane
        quick.append(round(float((q.sesT - q.lST).quantile(0.2)), 2) if len(q) else None)
    cars = {}
    for c, q in d[d.finished].sort_values("lap").groupby("drv"):
        if q.lap.tolist() != list(range(1, len(q) + 1)):
            continue
        mine = stops[stops.drv == c]
        over = normal[normal.drv == c].set_index("lap")
        visits = []
        for s in mine.itertuples():
            why = over.why_not.get(s.lap, "") if s.kind == "stop" else s.kind
            extra = float(s.seconds - over.middle.get(s.lap, np.nan)) if why else 0.0
            visits.append(dict(lap=int(s.lap), kind=s.kind, seconds=round(float(s.seconds), 1) if np.isfinite(s.seconds) else None, at=round(float(s.pit_in) - began, 1), why=why,
                               extra=round(extra, 1) if np.isfinite(extra) else 0.0,
                               over=round(float(over.over[s.lap]), 2) if s.kind == "stop" and s.lap in over.index and np.isfinite(over.over[s.lap]) else None))
        cars[c] = dict(team=q.team.iloc[-1], end=[round(float(v) - began, 2) for v in q.sesT], tyre="".join(S.SHORT.get(k, "?") for k in q.compound),
                       age=[int(v) if np.isfinite(v) else 1 for v in q.life],
                       fresh=[int(v) for v in q.lap[q.new_tyres]], visits=visits)
    w = whole["lap"]
    out = dict(id=name, year=y, event=e, total=total, dry=dry, mixed=bool(not dry and d.compound.isin(S.W.DRY).any()), rules=rules, states="".join(states),
               quick=quick, passing=[round(x, 3) for x in usual["passing"]],
               whole=tidy(whole, None) | dict(lap=[round(v, 3) for v in w], slow=[round(S.slowed(d, whole, n), 2) if states[n - 1] != "g" else 0 for n in range(1, total + 1)],
                                                miss=round(whole["miss"], 3)),
               spread=[round(float(v), 2) for v in sorted(normal.over.dropna())], known=known, cars=cars)
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    (OUT / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    if rules:
        (WEB / f"{name}-strategy.json").write_text(text, encoding="utf-8", newline="\n")
    return name, len(cars), dry, "".join(states).count("s"), round(len(text) / 1024)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    laps, stops, normal = load()
    rules = json.loads((g.ROOT / "configs" / "tyre_rules.json").read_text(encoding="utf-8"))["races"]
    names = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
    by = {k: d for k, d in laps.groupby(["year", "event"])}
    tyre = {k: d[d.kind == "stop"] for k, d in stops.groupby(["year", "event"])}
    good = {k: d for k, d in normal.groupby(["year", "event"])}
    empty = stops.iloc[:0]
    with ProcessPoolExecutor(7) as ex:
        past = [r for r in ex.map(look_back, [(k, d, good.get(k, tyre.get(k, empty))) for k, d in by.items()]) if r]
        jobs = []
        for (y, e), d in by.items():
            if y < 2022:
                continue
            old = [r for r in past if r[0][0] < y]
            dry = [r for r in old if r[1]]
            kinds = {k: [r[2]["kinds"][s] for r in dry if s in r[2]["kinds"] and "M" in r[2]["kinds"]] for k, s in S.SHORT.items()}
            medium = [r[2]["kinds"]["M"][0] for r in dry if "M" in r[2]["kinds"]]
            base = {k: float(np.median([r[2]["kinds"][s][0] - r[2]["kinds"]["M"][0] for r in dry if s in r[2]["kinds"] and "M" in r[2]["kinds"]])) for k, s in S.SHORT.items() if s in "SMH"}
            wear = {k: float(np.median([v[1] for v in kinds[k]])) for k in ("SOFT", "MEDIUM", "HARD")}
            costs = pd.concat([r[3].assign(event=r[0][1]) for r in old])
            here = costs[costs.event == e]
            usual_stop = costs.groupby("event")[["into", "out"]].median().median()
            stop = [float(here[c].median()) if len(here) >= 5 else float(usual_stop[c]) for c in ("into", "out")]
            pairs = pd.DataFrame([p for r in old for p in r[4]], columns=["year", "event", "edge", "passed"])
            usual = dict(base=base, wear=wear, near=[float(np.median([r[2]["near"][i] for r in dry])) for i in (0, 1)], stop=stop, passing=passing(pairs, e))
            name = names.get((y, e), f"{y}-{e.replace('-grand-prix', '')}")
            jobs.append(((y, e), name, d, stops[(stops.year == y) & (stops.event == e)], good.get((y, e), normal.iloc[:0]), usual, rules.get(name)))
            if name in rules:
                print(name, {k: v if k == "stop" else v for k, v in usual.items()})
        for r in ex.map(build, jobs):
            print(*(r or ["no result"]), flush=True) if not r or r[0] in rules else None
    files = list(OUT.glob("*.json"))
    print(len(files), "races,", round(sum(f.stat().st_size for f in files) / 2**20, 1), "MB")
