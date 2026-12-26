"""Find similar laps: a simple distance between two speed traces, with what the whole field did at that time taken out."""

import numpy as np
import pandas as pd

from . import windows as W

AROUND = 3  # laps on either side in which the field shows what the track and the weather allowed
NEAREST = 5
LEAST = 20  # laps to choose from
WET = ("INTERMEDIATE", "WET")


def speeds(points: np.ndarray) -> np.ndarray:
    """(laps, places) in km/h. Short holes are joined by a straight line."""
    v = W.unpack(points)[:, :, 0]
    i = np.arange(v.shape[1])
    for r in v:
        bad = ~np.isfinite(r)
        if bad.any() and not bad.all():
            r[bad] = np.interp(i[bad], i[~bad], r[~bad])
    return v


def without_field(v: np.ndarray, info: pd.DataFrame, around: int = AROUND) -> np.ndarray:
    """Each lap minus the middle of all laps around that time on the same kind of tyre, dry or wet: fuel, a drying track and rain are then not what makes two laps alike.

    `v` may be speeds (laps, places) or sector times (laps, 3).
    """
    lap, wet = info.lap.to_numpy(), info.wet.to_numpy()
    out = np.empty_like(v, dtype=float)
    for n, w in {(a, b) for a, b in zip(lap, wet)}:
        near = v[(np.abs(lap - n) <= around) & (wet == w)]
        out[(lap == n) & (wet == w)] = v[(lap == n) & (wet == w)] - np.median(near, axis=0)
    return out


def allowed(info: pd.DataFrame) -> np.ndarray:
    """Which laps may be matched: another driver in another team's car, both on dry or both on wet-weather tyres."""
    team, wet = info.team.to_numpy(), info.wet.to_numpy()
    return (team[:, None] != team[None]) & (wet[:, None] == wet[None])


def distances(v: np.ndarray) -> np.ndarray:
    """Typical difference in speed between every two laps, in km/h: the root of the mean square over the lap."""
    sq = (v**2).mean(1)
    return np.sqrt(np.maximum(sq[:, None] + sq[None] - 2 * (v @ v.T) / v.shape[1], 0))


def nearest(d: np.ndarray, ok: np.ndarray, n: int = NEAREST) -> np.ndarray:
    """The n closest allowed laps of every lap, closest first."""
    return np.where(ok, d, np.inf).argsort(1, kind="stable")[:, :n]


def race_laps(points: np.ndarray, info: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame, np.ndarray]:
    """Laps that may be compared: at most 10% missing readings and all three sector times. Speeds, their rows of `info`, and what each lap's pedals did at every place."""
    raw = W.unpack(points)
    ok = (np.isnan(raw[:, :, 0]).mean(1) <= 0.10) & info[["s1", "s2", "s3"]].notna().all(axis=1).to_numpy()
    u = np.nan_to_num(raw[ok])
    pedals = np.where(u[:, :, 2] > 0.5, 2, np.where(u[:, :, 1] > 95, 1, 0)).astype(np.int8)
    return speeds(points[ok]), info[ok].reset_index(drop=True), pedals


def judge(v: np.ndarray, info: pd.DataFrame, pedals: np.ndarray, seed: int = 0) -> dict | None:
    """How alike the matches of one race are in what the distance never reads: each sector against the lap's own average, and the pedals. Beside random laps and laps with the same lap time."""
    s = without_field(info[["s1", "s2", "s3"]].to_numpy(float), info)
    ok, balance, total = allowed(info), s - s.mean(1, keepdims=True), s.sum(1)
    use = np.flatnonzero(ok.sum(1) >= LEAST)
    if len(use) < 10:
        return None
    rng = np.random.default_rng(seed)
    picks = dict(similar=nearest(distances(without_field(v, info)), ok)[use], same_lap_time=nearest(np.abs(total[:, None] - total[None]), ok)[use],
                 random=np.stack([rng.choice(np.flatnonzero(ok[a]), NEAREST, False) for a in use]))
    out = dict(laps=len(use))
    for k, m in picks.items():
        out[k] = float(np.abs(balance[use][:, None] - balance[m]).mean())
        out[f"{k}_pedals"] = float(np.mean([(pedals[a] != pedals[q]).mean() for a, q in zip(use, m)]))
    return out
