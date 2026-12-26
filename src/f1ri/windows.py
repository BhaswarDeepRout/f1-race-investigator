"""One lap of telemetry as evenly spaced points, for the telemetry network. Holds what the car did and how the track turns, never who drove, for whom or when."""

import numpy as np

from . import circuit as C
from . import replay as R

STEP_M = 8  # metres between two points
WINDOW = 64  # points the network sees at once, about 512 m
CHANNELS = ["speed", "throttle", "brake", "gear", "rpm", "side"]  # `side` is the distance in metres from the usual line, positive to the left
SCALE = np.array([50, 100, 10000, 1000, 2, 100], float)  # 16-bit numbers in the file = value * SCALE
MISSING = -32768
HOLE = 0.6  # seconds without a real message after which the points in between are missing, as on the website


def turning(line: np.ndarray, n: int) -> np.ndarray:
    """How far the track turns at each of n points, in radians per 100 m, positive to the left."""
    m = len(line)
    at = np.arange(m)
    p = np.arange(n * 4) * m / (n * 4)
    xy = np.column_stack([np.interp(p, np.r_[at, m], np.r_[line[:, k], line[0, k]]) for k in (0, 1)])
    d = np.roll(xy, -3, axis=0) - np.roll(xy, 3, axis=0)
    head = np.arctan2(d[:, 1], d[:, 0])
    turn = np.angle(np.exp(1j * (np.roll(head, -4) - np.roll(head, 4))))
    metres = C.closed_length(line) / (n * 4) * 8
    return (turn / metres * 100)[::4].astype(np.float32)


def side_of(line: np.ndarray, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Place around the outline and distance from it, positive to the left."""
    share, off = C.project(line, xy)
    m = len(line)
    i = np.minimum((share * m).astype(int), m - 1)
    a, b = line[i], line[(i + 1) % m]
    d = b - a
    left = d[:, 0] * (xy[:, 1] - a[:, 1]) - d[:, 1] * (xy[:, 0] - a[:, 0])
    return share, np.where(left >= 0, off, -off)


def lap_points(d, line: np.ndarray, lap_time: float, length: float) -> np.ndarray | None:
    """The lap as (points, channels) 16-bit numbers, or None when it cannot be trusted. `d` holds t, x, y in metres and the car's channels.

    Frozen and missing messages are not filled in: every channel of the car is marked as missing there.
    """
    t, speed, rpm, throttle, brake, gear = (d[c].to_numpy(float) for c in ("t", "speed", "rpm", "throttle", "brake", "gear"))
    xy = d[["x", "y"]].to_numpy(float)
    if len(t) < 100 or not np.isfinite(np.column_stack([t, speed, rpm, throttle, brake, gear, xy])).all() or np.any(np.diff(t) <= 0) or abs(t[-1] - lap_time) > 1.5:
        return None
    share, side = side_of(line, xy)
    along = R.progress(share, 1, 0, t, lap_time)
    if along[0] < -0.03 or along[-1] > 1.03 or along[-1] - along[0] < 0.95:
        return None
    v, real = R.without_frozen(t, speed, rpm, throttle, brake)
    real &= (gear <= 8) & (throttle <= 100.5)
    if real.sum() < 100:
        return None
    metres = np.maximum.accumulate(along) * length
    places = R.lap_places(t, R.rebuild(t, v, real, metres, R.whole(xy * 10).all(axis=1)), lap_time)
    n = round(length / STEP_M)
    grid = (np.arange(n) + 0.5) / n
    at = np.flatnonzero(real)
    if np.any(np.diff(places[at]) <= 0):
        at = at[np.r_[True, np.diff(np.maximum.accumulate(places[at])) > 0]]
    out = np.column_stack([*(np.interp(grid, places[at], c[at]) for c in (v, throttle)), *(np.interp(grid, places[at], c[at]) for c in ((brake > 0).astype(float), gear, rpm)),
                           np.interp(grid, np.maximum.accumulate(along), side)])
    out = np.clip(np.round(out * SCALE), -32000, 32000).astype(np.int16)
    for a, b, *_ in R.holes(t, real, HOLE):
        out[(grid > places[a]) & (grid < places[b]), :5] = MISSING
    out[np.abs(out[:, 5]) > 30 * SCALE[5], 5] = MISSING  # further than 30 m from the line is a bad position
    return out


def unpack(points: np.ndarray) -> np.ndarray:
    """Real values, with NaN where a reading is missing."""
    v = points / SCALE
    v[points == MISSING] = np.nan
    return v.astype(np.float32)
