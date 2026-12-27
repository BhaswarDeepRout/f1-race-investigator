"""Laps on which race control itself wrote that a car spun or left the track and carried on. Real mistakes, named by an official source.

Race control does not write down every mistake, so a lap without a message proves nothing.
"""

import re

import numpy as np
import pandas as pd

from . import gitstore as g
from . import slow as S
from . import text as t

SAYS = re.compile(r"\bCAR (\d+) \(([A-Z]{3})\) (SPUN|OFF TRACK) AND CONTINUED(?: AT TURN (\d+))?")
SLOW = 0.7  # seconds: one of the two laps to compare with is at least this slow, like the simplest rule
OUT = g.DATA / "shared" / "noted"
QUIET = ("clear", "yellow")  # flags under which a lap counts


def messages(years) -> pd.DataFrame:
    """Every such message sent during a race, with the seconds since the clock of the session began."""
    if max(years) > g.LAST:
        raise ValueError("2026 is locked")
    s = pd.read_parquet(g.DATA / "tables" / "sessions.parquet")
    s = s[(s.session == "Race") & s.year.isin(years)]
    zero = {(y, e): pd.Timestamp(v) for y, e, v in zip(s.year, s.event, s.t0)}
    r = pd.read_parquet(g.DATA / "tables" / "rcm.parquet")
    r = r[(r.session == "Race") & r.year.isin(years)]
    rows = []
    for x in r.itertuples():
        m = SAYS.search(str(x.msg).upper())
        if m and "CORRECTION" not in x.msg.upper():
            rows.append(dict(year=x.year, event=t.event_key(x.year, x.event), drv=m[2], what=m[3].lower(), turn=m[4], sec=(pd.Timestamp(x.time) - zero[x.year, x.event]).total_seconds()))
    return pd.DataFrame(rows)


def reach(race: tuple[int, str]) -> dict[str, float]:
    """The share of the lap time after which a car passes each corner, from an ordinary lap."""
    z = np.load(g.DATA / "points" / str(race[0]) / f"{race[1]}.npz")
    v = np.nanmedian(np.where(z["points"][:40, :, 0] > -32000, z["points"][:40, :, 0], np.nan), axis=0)
    v = np.interp(np.arange(len(v)), np.flatnonzero(np.isfinite(v)), v[np.isfinite(v)])
    took = np.cumsum(1 / np.maximum(v, 750))  # 15 km/h in the units of the file
    return {str(n): float(np.interp(a, (np.arange(len(v)) + 0.5) / len(v), took / took[-1])) for n, a in zip(z["names"], z["corners"])}


def lap_of(q: pd.DataFrame, sec: float, share: float | None) -> int | None:
    """The lap on which a car last passed the corner before the message was sent. `q` holds the laps of one driver."""
    if share is None:
        return None
    done = q[q.lST + share * (q.sesT - q.lST) <= sec]
    return None if done.empty or sec - done.sesT.max() > 200 else int(done.lap.max())


def usable(d: pd.DataFrame) -> pd.Series:
    """Laps that the finder and the page can look at: no pit stop, no safety car, not the first lap, with good laps to compare with."""
    return d.finished & (d.lap > 1) & ~d.in_lap & ~d.out_lap & d.flag.isin(QUIET) & d.loss.notna() & d.good.notna() & d.time.notna()


def measure(race: tuple[int, str], want: pd.DataFrame) -> pd.DataFrame:
    """What the mistake finder and "why is this car slow?" see on each of these laps. Laps without enough telemetry are left out."""
    from . import faults as F
    from . import mistakes as M

    f, rows = S.Full("", OUT / f"{race[0]}-{race[1]}.npz", race), []
    table = f.table.set_index(["drv", "lap"], drop=False)
    mine = f.table[[k in set(zip(want.drv, want.lap)) for k in zip(f.table.drv, f.table.lap)]]
    slow = {(r.drv, int(r.lap)): (x, can, F.facts_of(r, info), info["good_age"]) for r, x, can, info in F.real_laps(f, mine, f.rain)}
    for w in want.itertuples():
        r = table.loc[(w.drv, w.lap)]
        if (m := M.measured(f, r)) is None:
            continue
        x, can, facts, age = slow.get((w.drv, w.lap), (None, None, None, np.nan))
        rows.append(dict(year=race[0], event=race[1], drv=w.drv, lap=w.lap, label=w.label, what=w.what, turn=w.turn, flag=r.flag, loss=float(r.loss), life=float(r.life), good_age=age,
                         x=x, can=can, facts=facts) | {k: v for k, v in m.items() if k != "found"})
    return pd.DataFrame(rows)


def choose(race: tuple[int, str], said: pd.DataFrame, laps: pd.DataFrame) -> pd.DataFrame:
    """The noted laps of one race, each with two other laps of the same driver: one that is slow and one from all."""
    d, share = S.loss_table(laps, only=set(said.drv)), reach(race)
    ok, rng = d[usable(d)], np.random.default_rng([race[0], sum(map(ord, race[1]))])
    noted = {(r.drv, lap): r for r in said.itertuples() if (lap := lap_of(d[d.drv == r.drv].sort_values("lap"), r.sec, share.get(str(r.turn)))) is not None}
    near = {(c, n + k) for c, n in noted for k in (-1, 0, 1)}  # a neighbour may still hold a part of the same mistake
    rows, taken = [], set()
    for (c, n), r in noted.items():
        mine = ok[ok.drv == c].set_index("lap")
        if n not in mine.index:
            continue
        rows.append(dict(drv=c, lap=n, label="noted", what=r.what, turn=str(r.turn)))
        for label, limit in (("slow", SLOW), ("any", -np.inf)):
            q = [int(k) for k in mine.index[mine.loss >= limit] if (c, k) not in near and (c, k) not in taken]
            if q:
                k = int(rng.choice(q))
                taken.add((c, k))
                rows.append(dict(drv=c, lap=k, label=label, what="", turn=""))
    out = pd.DataFrame(rows)
    if len(out):
        out["good"] = [d.good[(d.drv == r.drv) & (d.lap == r.lap)].iloc[0] for r in out.itertuples()]
        out["year"], out["event"] = race
    return out
