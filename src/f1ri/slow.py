"""One lap against the driver's own good laps: how much time was lost, where, and what each check would read."""

import json

import numpy as np
import pandas as pd

from . import circuit as C
from . import gitstore as g
from . import laps as L
from . import pace as P
from . import text as t
from . import windows as W

FULL = g.DATA / "shared" / "full"
RACES = {"develop": ["2019-german", "2021-hungarian", "2023-hungarian"], "unseen": ["2025-sao-paulo", "2024-abu-dhabi", "2024-monaco"], "app": ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"]}
AROUND, BEST = 12, 6  # the driver's best 6 clean laps on the same kind of tyre within 12 laps are the "good lap"
LEAST = 3  # good laps needed


def key_of(race: str) -> tuple[int, str]:
    """(year, event key) of one of the nine races with full telemetry."""
    every = [r for n in ("replay_races", "check_races", "frozen_check", "locked_races") for r in L.races(n)]
    r = next(x for x in every if x["id"] == race)
    return r["year"], t.event_key(r["year"], r["event"])


def loss_table(race: pd.DataFrame, have: set | None = None, only: set | None = None) -> pd.DataFrame:
    """Every lap of a race with `good`, the lap numbers of the good laps, and `loss`, the seconds lost against them once the lap effect (fuel and track) is taken out.

    With `have`, only laps with telemetry, given as (driver, lap), can be good laps. With `only`, just these drivers are worked out.
    """
    d = P.with_traffic(race).sort_values(["drv", "lap"]).reset_index(drop=True)
    f = P.fit(d)
    effect = np.zeros(int(d.lap.max()) + 1) if f is None else np.r_[0, f["b"]["lap"]]
    d["flat"] = d.time - effect[np.minimum(d.lap.to_numpy(int), len(effect) - 1)]
    d["good"], d["loss"] = None, np.nan
    d["wear_s"] = 0.0
    if f is not None:
        n = len(f["tyres"])
        rate = dict(zip(f["tyres"], f["b"]["tyre"][n:]))
        d["wear_s"] = [rate.get(k, 0.0) * (a if np.isfinite(a) else 1) / 10 for k, a in zip(d.compound, d.life)]
    for c, q in d.groupby("drv"):
        if only is not None and c not in only:
            continue
        clean = q[q.clean & (True if have is None else pd.Series([(r.drv, int(r.lap)) in have for r in q.itertuples()], index=q.index))]
        for i in q.index:
            r = q.loc[i]
            near = clean[(clean.compound == r.compound) & ((clean.lap - r.lap).abs() <= AROUND) & (clean.lap != r.lap)]
            if len(near) < LEAST:
                near = clean[((clean.lap - r.lap).abs() <= AROUND) & (clean.lap != r.lap)]
            if len(near) < LEAST:
                continue
            best = near.nsmallest(BEST, "flat")
            d.at[i, "good"] = best.lap.astype(int).tolist()
            d.at[i, "loss"] = r.flat - best.flat.median()
    return d


def beside(d: pd.DataFrame) -> pd.DataFrame:
    """What the timing says around each lap: the gap when it ended, and how much the field and the teammate lost on it."""
    d = d.copy()
    d["ahead_end"] = d.groupby("drv").ahead_s.shift(-1)
    racing = d[~d.in_lap & ~d.out_lap & d.loss.notna()]
    by_lap = {n: q for n, q in racing.groupby("lap")}
    field, mate = [], []
    for r in d.itertuples():
        q = by_lap.get(r.lap)
        o = q[q.drv != r.drv] if q is not None else None
        field.append(float(o.loss.median()) if o is not None and len(o) >= 3 else 0.0)
        m = o.loss[o.team == r.team] if o is not None else []
        mate.append(float(m.iloc[0]) if len(m) else np.nan)
    d["field"], d["mate"] = field, mate
    return d


def seconds(speed: np.ndarray, lap_time: float, step: float) -> np.ndarray:
    """Seconds spent on each 8 metre step, adding up to the lap time. Missing speeds are joined by a straight line."""
    v = speed.copy()
    bad = ~np.isfinite(v)
    if bad.any():
        i = np.arange(len(v))
        v[bad] = np.interp(i[bad], i[~bad], v[~bad])
    dt = step / (np.maximum(v, 15) / 3.6)
    return dt * lap_time / dt.sum()


class Full:
    """All laps of one race as 8 m points. `row[(drv, lap)]` gives the place in `points`."""

    def __init__(self, race: str, file=None, key: tuple[int, str] | None = None):
        z = np.load(file or FULL / f"{race}.npz")
        self.id, self.points, self.length, self.turning = race, z["points"], float(z["length"]), z["turning"]
        self.corners = [dict(name=str(n), at=float(a)) for n, a in zip(z["names"], z["corners"])]
        self.row = {(str(a), int(b)): i for i, (a, b) in enumerate(zip(z["driver"], z["lap"]))}
        self.step = self.length / self.points.shape[1]
        y, e = key or key_of(race)
        laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
        self.table = loss_table(laps[(laps.year == y) & (laps.event == e) & (laps.session == "Race")])
        self.year, self.event = y, e
        self.table = beside(self.table)
        self.loss = {(r.drv, r.lap): r.loss for r in self.table.itertuples()}
        # lap time of the car directly ahead on the road when the lap began
        road = self.table[self.table.lST.notna()].sort_values("lST", kind="stable")
        self.ahead = {(d, n): a for d, n, a in zip(road.drv, road.lap, road.time.shift()) if np.isfinite(a)}
        w = pd.read_parquet(g.DATA / "shared" / "weather.parquet")
        w = w[(w.year == y) & (w.event == e) & (w.session == "Race")]
        self.rain = {(r.drv, r.lap): bool(r.rain) for r in w.itertuples()}

    def lap(self, drv: str, lap: int) -> np.ndarray | None:
        i = self.row.get((drv, int(lap)))
        return None if i is None else W.unpack(self.points[i])

    def usual(self, drv: str, good: list[int]) -> np.ndarray | None:
        """The middle of the driver's good laps, channel by channel."""
        q = [x for x in (self.lap(drv, n) for n in good) if x is not None]
        if len(q) < LEAST:
            return None
        with np.errstate(all="ignore"):
            return np.nanmedian(np.stack(q), axis=0)


def outline_of(race: str, d: pd.DataFrame, fast: pd.DataFrame) -> np.ndarray:
    f = g.DATA / "circuits" / f"{race}.npy"
    if f.exists():
        return np.load(f)
    quick = [d[(d.drv == r.drv) & (d.lap == r.lap)] for r in fast.itertuples()]
    return C.outline([q for q in (C.lap_path(x.x.to_numpy(float), x.y.to_numpy(float), x.dist.to_numpy(float)) for x in quick) if q is not None],
                     np.vstack([C.real_readings(x.x.to_numpy(float), x.y.to_numpy(float)) for x in quick]))


def corners_of(race: str, line: np.ndarray) -> list[dict]:
    """Published corners that sit on this weekend's outline."""
    y, e = key_of(race)
    tree = g.tree(str(y))
    path = next(p for p in tree if p.endswith("/Race/corners.json") and t.event_key(y, p.split("/")[0]) == e)
    g.fetch(str(y), [tree[path]])
    raw = next(b for _, b in g.read_many(str(y), {path: tree[path]}))
    return C.corners_on(line, json.loads(raw))[0]
