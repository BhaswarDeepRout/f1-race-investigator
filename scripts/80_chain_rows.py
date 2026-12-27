"""The tables behind racecraft, overtake chance, following another car, safety car luck and turning points, 2019 to 2025. Kept outside the repo in f1data/shared/chain_*.parquet.

Pace that is "known" comes from laps up to the one before, tyres and traffic of earlier seasons from seasons before the race, exactly as in "beat the strategist".
"""

import importlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import gitstore as g
from f1ri import pace as P
from f1ri import passing as R
from f1ri import strategy as S
from f1ri import text as t

B = importlib.import_module("55_strategy_data")
NAMES = ("pass", "swaps", "win", "follow")
NOTHING = B.NOTHING | dict(wear={k: 0.0 for k in S.W.DRY})  # before the first season nothing is known


THREE_SETS = (2025, "monaco-grand-prix")  # see configs/tyre_rules.json


def clear_lap(f, r, lap):
    """Expected time on a clear road, or None when nothing is known about this car or tyre."""
    return None if f is None else S.expected(f, r.drv, lap, S.SHORT.get(r.compound, "?"), r.life if np.isfinite(r.life) else 1)


def as_known(d):
    """The race as it could be known on the way: a lap is called much slower than usual by looking at later laps too, so that mark is taken back. `judge` leaves such laps out by itself."""
    return d.assign(clean=d.clean | (d.why_not == "much slower than usual"))


def flag_of(q) -> str:
    """What most cars met on one lap, from that lap alone: g clear, y yellow, v virtual safety car, s safety car, r red flag."""
    return {"clear": "g", "yellow": "y", "virtual safety car": "v", "safety car": "s", "red flag": "r"}[q.flag.mode().iloc[0]] if len(q) else "g"


def one(job):
    (y, e), d, usual, sets, distance = job
    d = d.sort_values(["drv", "lap"]).reset_index(drop=True)
    whole = S.judge(d, None, usual)
    if whole is None:
        return None
    total, states = int(d.lap.max()), S.lap_states(d, int(d.lap.max()))
    known = {n: S.judge(as_known(d), n, usual) for n in range(1, total + 1)}

    def lost(r):
        x = clear_lap(whole, r, r.lap)
        return None if x is None or not np.isfinite(r.time) else float(r.time - x)

    swaps = R.swaps(d, states, lost)
    why = {(r.lap, r.by, r.on): r.why for r in swaps.itertuples()}
    passes = []
    for m in range(2, total + 1):
        before = {c.drv: c.lST - a.lST for a, c in zip(R.on_lap(d, m), R.on_lap(d, m)[1:])}
        for n, a, c in (R.followers(d[d.lap == m].assign(lap=m), states) if states[m - 1] == "g" else ()):
            x, z = clear_lap(known.get(m - 1), a, m), clear_lap(known.get(m - 1), c, m)
            passes.append(dict(lap=n, front=a.drv, back=c.drv, front_team=a.team, back_team=c.team, gap=float(c.lST - a.lST), edge=None if x is None or z is None else float(x - z),
                               front_age=a.life, back_age=c.life, front_kind=a.compound, back_kind=c.compound, front_gap=float(before.get(a.drv, np.inf)), passed=R.passed(a, c),
                               why=why.get((n, c.drv, a.drv), "")))
    # What was known when a lap ended: the order on the road, gaps, tyres and pace. Nothing later.
    win, first = [], d[d.finished].sort_values("lap").groupby("drv").agg(laps=("lap", "max"), crossed=("sesT", "last")).sort_values(["laps", "crossed"], ascending=[False, True]).index[0]
    used, stops, wet = {}, {}, False
    for n in range(1, total + 1):
        q = d[(d.lap == n) & d.finished & d.sesT.notna()].sort_values("sesT")
        wet = wet or bool(q.compound.isin(("INTERMEDIATE", "WET")).any())
        for r in q.itertuples():
            used.setdefault(r.drv, set()).add(r.compound)
            stops[r.drv] = stops.get(r.drv, 0) + int(bool(r.in_lap))
        base, state, laps_to_go = q.sesT.iloc[0] if len(q) else 0, flag_of(q), max(distance - n, 0)
        for i, r in enumerate(q.itertuples()):
            x = clear_lap(known[n], r, n)
            dry = len(used[r.drv] - {"INTERMEDIATE", "WET", None})
            win.append(dict(lap=n, drv=r.drv, place=i + 1, gap=float(r.sesT - base), left=laps_to_go, state=state, pace=x, age=r.life, kind=r.compound, stops=stops[r.drv],
                            must_stop=int(not wet and (max(0, sets - 1 - stops[r.drv]) if sets > 2 else dry < 2)), pitting=bool(r.in_lap), total=distance, won=r.drv == first))
    f, follow = P.fit(d), []
    if f is not None:
        q = f["d"].assign(left=f["d"].time.to_numpy(float) - f["b"]["driver"][f["who"]] - f["p"]["lap"] @ f["b"]["lap"] - f["p"]["tyre"] @ f["b"]["tyre"])
        by = {(r.drv, r.lap): r for r in d.itertuples()}
        for m, v in q.groupby("lap"):
            order = R.on_lap(d, int(m))
            front = {c.drv: a for a, c in zip(order, order[1:])}
            for r in v.itertuples():
                a = front.get(r.drv)
                follow.append(dict(drv=r.drv, team=r.team, lap=int(r.lap), ahead_s=float(r.ahead_s), lost=float(r.left), front=a.drv if a is not None else None,
                                   front_time=float(a.time) if a is not None and np.isfinite(a.time) else None, time=float(r.time),
                                   free=float(r.time - r.left), wet=bool(by[r.drv, r.lap].compound in ("INTERMEDIATE", "WET"))))
    return [[r | dict(year=y, event=e) for r in table] for table in (passes, swaps.to_dict("records"), win, follow)]


if __name__ == "__main__":
    laps, stops, normal = B.load()
    assert laps.year.max() <= g.LAST, "2026 is locked"
    tyre, good = ({k: d for k, d in t.groupby(["year", "event"])} for t in (stops[stops.kind == "stop"], normal))
    by = {k: d for k, d in laps.groupby(["year", "event"])}
    s = pd.read_parquet(g.DATA / "tables" / "sessions.parquet")
    s = s[(s.session == "Race") & s.year.between(2019, g.LAST)]
    planned = {(y, t.event_key(y, e)): int(n) for y, e, n in zip(s.year, s.event, s.total_laps) if n == n}  # the distance announced before the start
    with ProcessPoolExecutor(g.WORKERS) as ex:
        past = [r for r in ex.map(B.look_back, [(k, d, good.get(k, tyre.get(k, stops.iloc[:0]))) for k, d in by.items()]) if r]
        jobs = [(k, d, B.usual_before(past, *k) if k[0] > B.OLDEST else NOTHING, 3 if k == THREE_SETS else 2, planned.get(k, int(d.lap.max()))) for k, d in by.items()]
        done = [r for r in ex.map(one, jobs) if r]
    for i, n in enumerate(NAMES):
        rows = pd.DataFrame([r for d in done for r in d[i]])
        rows.to_parquet(g.DATA / "shared" / f"chain_{n}.parquet")
        print(n, len(rows), "rows,", rows.groupby(["year", "event"]).ngroups, "races")
