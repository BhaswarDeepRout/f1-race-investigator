"""Find when a noted two-car incident happened, using only telemetry and corners from before the note."""

import numpy as np

from . import text as t

HZ = 5
TIERS = (10.0, 25.0, 50.0)  # metres between the cars; the first tier with any pass wins, then its most recent pass
NEAR_TURN = 250.0  # metres from the stated turn
PIT_SPEED = 90.0  # km/h; both cars this slow means pit lane (or nearly stopped)
MAX_GAP = 2.0  # seconds between two readings before the position counts as unknown
AROUND = 15.0  # seconds before and after the moment that must be measurable
MIN_KNOWN = 0.8  # share of that time in which both positions are known


def grid(a: np.ndarray, note_s: float, minutes: float = 30.0) -> tuple[np.ndarray, np.ndarray]:
    """Position in metres and speed on an even time grid that ends at the note. Unknown stretches are NaN."""
    a = a[a[:, 0] <= note_s]
    when = np.arange(note_s - 60 * minutes, note_s, 1 / HZ)
    if len(a) < 10:
        return when, np.full((len(when), 3), np.nan)
    tm = a[:, 0]
    out = np.column_stack([np.interp(when, tm, a[:, c]) for c in (2, 3, 4)])
    i = np.searchsorted(tm, when)
    before, after = tm[np.clip(i - 1, 0, len(tm) - 1)], tm[np.clip(i, 0, len(tm) - 1)]
    out[(after - before > MAX_GAP) | (when < tm[0]) | (when > tm[-1] + 0.5)] = np.nan
    out[:, :2] /= 10  # positions are published in tenths of a metre
    return when, out


def corner_points(corners: dict | None, turns) -> list[tuple[float, float]]:
    if not corners:
        return []
    return [(x / 10, y / 10) for k, x, y in zip(corners["CornerNumber"], corners["X"], corners["Y"]) if k in set(turns)]


def _distance_to(p: np.ndarray, points) -> np.ndarray:
    return np.min([np.hypot(p[:, 0] - x, p[:, 1] - y) for x, y in points], axis=0)


def find(car0: np.ndarray, car1: np.ndarray, note_s: float, points, note: str) -> dict:
    """Returns the time found (session seconds), the distance then, and why nothing was found."""
    when, a = grid(car0, note_s)
    _, b = grid(car1, note_s)
    apart = np.hypot(a[:, 0] - b[:, 0], a[:, 1] - b[:, 1])
    unknown = ~np.isfinite(apart)
    where = np.ones(len(when), bool)
    if points:
        where = (_distance_to(a, points) < NEAR_TURN) & (_distance_to(b, points) < NEAR_TURN)
    elif "PIT" in note.upper():
        where = (a[:, 2] < PIT_SPEED) & (b[:, 2] < PIT_SPEED)
    lap = t.lap_in(note)
    if lap is not None:  # the note says which lap: look only there
        on_lap = [(when >= c[c[:, 1] == lap, 0].min()) & (when <= c[c[:, 1] == lap, 0].max()) for c in (car0, car1) if (c[:, 1] == lap).any()]
        where &= np.any(on_lap, axis=0) if on_lap else False
    d = np.where(where & ~unknown, apart, np.inf)
    if unknown.all():
        return dict(found=None, why="no telemetry")
    for limit in TIERS:
        i = np.flatnonzero(d <= limit)
        if not len(i):
            continue
        last = np.split(i, np.flatnonzero(np.diff(i) > 5 * HZ) + 1)[-1]  # the most recent separate pass
        k = last[np.argmin(d[last])]
        first = max(0, k - int(AROUND * HZ))
        starts = [c[c[:, 1] == 1, 0].min() for c in (car0, car1) if (c[:, 1] == 1).any()]
        if starts and when[first] < max(starts) <= when[k]:  # before lap 1 the cars stand on the grid: nothing is missing
            first = int(np.searchsorted(when, max(starts)))
        window = slice(first, k + int(AROUND * HZ) + 1)  # never runs past the note
        if 1 - unknown[window].mean() < MIN_KNOWN:
            return dict(found=None, why="telemetry missing at the incident", candidate=float(when[k]))
        return dict(found=float(when[k]), distance=float(d[k]), why="")
    return dict(found=None, why="never close at that turn")
