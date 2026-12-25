"""Telemetry features around the incident that the finder placed. Nothing recorded after the note is used.

The note does not say which car is suspected, so both cars are treated the same way: a value measured per car is given as the
larger and the smaller of the two, never as "first car" and "second car".
"""

import numpy as np
import pandas as pd

HZ = 10
AROUND = 15.0  # seconds before and after the incident that are measured. Nothing later is read, even if it is before the note
GAP_AT, GAP_MAX = 8.0, 7.0  # the order and gap are taken 8 s before and after the incident; gaps are limited to 7 s
SAME_PLACE = 25.0  # metres: another lap, or the other car, passed the same place
PATH = np.arange(-250.0, 251.0, 10.0)  # metres along the track around the incident
MAX_USUAL = 10  # most recent earlier laps that define a driver's usual pass
MAX_GAP = 2.0  # seconds between two readings before the car's position counts as unknown

FEATURES = [
    "closest_m", "close_seconds", "order_changed", "gap_before_s", "gap_change_s", "closing_speed", "speed_difference",
    "min_speed_hi", "min_speed_lo", "brake_later_hi", "brake_later_lo", "off_line_hi", "off_line_lo", "metres_lost_after_hi", "metres_lost_after_lo",
    "places_gained", "places_lost", "first_lap", "sprint", "safety_car", "rain", "tyre_age_hi", "tyre_age_lo", "no_usual_laps",
]


def _track(a: np.ndarray, start: float, end: float) -> np.ndarray:
    """time, x, y (metres), speed, brake on an even grid. NaN where nothing was recorded: a missing file must not look like a parked car."""
    when = np.arange(start, end, 1 / HZ)
    out = np.column_stack([when, *(np.interp(when, a[:, 0], a[:, c]) for c in (2, 3, 4, 6))])
    out[:, 1:3] /= 10
    i = np.searchsorted(a[:, 0], when)
    before, after = a[np.clip(i - 1, 0, len(a) - 1), 0], a[np.clip(i, 0, len(a) - 1), 0]
    out[(after - before > MAX_GAP) | (when < a[0, 0]) | (when > a[-1, 0] + 0.5), 1:] = np.nan
    return out


def _gap(me: np.ndarray, other: np.ndarray, at: float) -> float:
    """Seconds since the other car passed the place where this car is at time `at`. Positive: the other car is ahead. NaN when unknown."""
    k = int(np.clip(round((at - me[0, 0]) * HZ), 0, len(me) - 1))
    near = np.hypot(other[:, 1] - me[k, 1], other[:, 2] - me[k, 2])
    near = np.where((np.abs(other[:, 0] - me[k, 0]) <= GAP_MAX) & np.isfinite(near), near, np.inf)
    j = int(np.argmin(near))
    return float(me[k, 0] - other[j, 0]) if near[j] <= SAME_PLACE else np.nan


def _gap_both(a: np.ndarray, b: np.ndarray, at: float) -> float:
    """The gap measured from each car's place in turn, so that the order of the cars in the note does not matter."""
    g = [x for x in (_gap(a, b, at), -_gap(b, a, at)) if np.isfinite(x)]
    return float(np.mean(g)) if g else np.nan


def _pass(a: np.ndarray, k: int) -> np.ndarray | None:
    """x, y, speed, brake at fixed distances along the car's own path around index k, from the unbroken readings around it."""
    ok = np.isfinite(a[:, 1])
    if not ok[k]:
        return None
    lo, hi = max(0, k - 25 * HZ), min(len(a), k + int(AROUND * HZ))
    bad = np.flatnonzero(~ok[lo:hi]) + lo
    lo, hi = max([lo, *(bad[bad < k] + 1)]), min([hi, *bad[bad > k]])
    w = a[lo:hi]
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(w[:, 1]), np.diff(w[:, 2])))])
    s -= s[k - lo]
    keep = np.concatenate([[True], np.diff(s) > 1e-6])
    if keep.sum() < 5:
        return None
    return np.column_stack([np.interp(PATH, s[keep], w[keep, c], left=np.nan, right=np.nan) for c in (1, 2, 3, 4)])


def _covered(a: np.ndarray, k: int, seconds: float) -> float:
    """Metres driven in the seconds after index k, from speed. NaN if any of it is unknown."""
    v = a[k: k + int(seconds * HZ) + 1, 3]
    return float(v.sum() / 3.6 / HZ) if len(v) > seconds * HZ - 1 else np.nan


def _earlier_passes(a: np.ndarray, k: int) -> list[int]:
    """Where the car was at the same place on its most recent earlier laps."""
    near = np.hypot(a[:, 1] - a[k, 1], a[:, 2] - a[k, 2])
    i = np.flatnonzero((near < SAME_PLACE) & (a[:, 0] < a[k, 0] - 40))
    if not len(i):
        return []
    return [int(q[np.argmin(near[q])]) for q in np.split(i, np.flatnonzero(np.diff(i) > 5 * HZ) + 1)][-MAX_USUAL:]


def _braking_point(p: np.ndarray) -> float:
    """Metres along the path where the brake first goes on before the slowest point."""
    v = np.where(np.isfinite(p[:, 2]), p[:, 2], np.inf)
    on = np.flatnonzero(p[: int(np.argmin(v)) + 1, 3] > 0.5)
    return float(PATH[on[0]]) if len(on) else np.nan


def _against_usual(a: np.ndarray, found: float) -> dict | None:
    """This pass against the middle of the driver's own earlier passes. None when there are fewer than two of those."""
    k = min(int(round((found - a[0, 0]) * HZ)), len(a) - 1)
    known = np.flatnonzero(np.isfinite(a[:, 1]))
    if not len(known):
        return None
    k = int(known[np.argmin(np.abs(known - k))])
    now, earlier = _pass(a, k), _earlier_passes(a, k)
    before = [p for p in (_pass(a, j) for j in earlier) if p is not None and np.isfinite(p[:, 2]).mean() > 0.9]
    if now is None or len(before) < 2:
        return None
    with np.errstate(all="ignore"):
        usual = np.nanmedian(np.array(before), axis=0)
    ok = (np.abs(PATH) <= 150) & np.isfinite(now[:, 2]) & np.isfinite(usual[:, 2])
    if ok.sum() < 5:
        return None
    fine = np.arange(PATH[0], PATH[-1] + 1)
    ux, uy = (np.interp(fine, PATH, usual[:, c]) for c in (0, 1))
    line = [np.nanmin(np.hypot(ux - x, uy - y)) for x, y in now[ok, :2]]
    left = np.isfinite(a[k:, 3])
    seconds = min(AROUND, (int(np.argmin(left)) if not left.all() else len(left)) / HZ) - 0.2
    lost = np.nanmedian([_covered(a, j, seconds) for j in earlier]) - _covered(a, k, seconds) if seconds > 1 else 0.0
    return dict(min_speed=float(np.min(now[ok, 2]) - np.min(usual[ok, 2])), brake_later=float(np.clip(_braking_point(now) - _braking_point(usual), -200, 200)),
                off_line=float(min(np.max(line), 50)), metres_lost_after=float(np.clip(lost, -300, 900)))


def places(laps: pd.DataFrame, drivers, found: float, note_s: float) -> list[float]:
    """Places gained by each car, from laps that ended before the note. 0 when no lap has ended since the incident."""
    out = []
    for d in drivers:
        done = laps[(laps.drv == d) & (laps.sesT <= note_s) & laps.pos.notna()].sort_values("lap")
        before, since = done[done.sesT < found], done[done.sesT >= found]
        out.append(float(before.pos.iloc[-1] - since.pos.iloc[-1]) if len(before) and len(since) else 0.0)
    return out


def telemetry_features(car0, car1, found: float, note_s: float, laps: pd.DataFrame, drivers, status: dict, rain, session: str) -> dict:
    """One row of FEATURES. `status` is the track status log and `rain` the (time, raining) list of the session."""
    end = min(found + AROUND, note_s)
    laps = laps[laps.lST <= note_s]
    cars = [c[c[:, 0] <= end] for c in (car0, car1)]
    tr = [_track(c, max(min(x[0, 0] for x in cars), found - 1800), end) for c in cars]
    f = dict.fromkeys(FEATURES, 0.0)

    near = [x[x[:, 0] >= found - 60] for x in tr]
    when = near[0][:, 0]
    apart = np.hypot(near[0][:, 1] - near[1][:, 1], near[0][:, 2] - near[1][:, 2])
    f["closest_m"] = float(min(np.nanmin(apart[when >= found - AROUND]), 50))
    f["close_seconds"] = float((apart[when <= found] < 50).sum() / HZ)

    g0, g1 = _gap_both(*tr, found - GAP_AT), _gap_both(*tr, min(found + GAP_AT, end - 0.2))
    f["gap_before_s"] = abs(g0) if np.isfinite(g0) else GAP_MAX
    f["gap_change_s"] = abs(g1) - abs(g0) if np.isfinite(g0) and np.isfinite(g1) else 0.0
    f["order_changed"] = float(np.isfinite(g0) and np.isfinite(g1) and g0 * g1 < 0)

    d = apart[(when >= found - 5) & (when <= found)]
    closing = (d[:-HZ] - d[HZ:]) * 3.6  # km/h over one second
    f["closing_speed"] = float(np.clip(np.nanmax(closing), 0, 200)) if np.isfinite(closing).any() else 0.0
    k = int(np.clip(np.searchsorted(when, found - 3), 0, len(when) - 1))
    dv = near[0][k, 3] - near[1][k, 3]
    if np.isfinite(g0) and np.isfinite(dv):
        f["speed_difference"] = float(dv if g0 > 0 else -dv)  # car behind minus car ahead

    own = [_against_usual(a, found) for a in tr]
    if all(own):
        for name in ("min_speed", "brake_later", "off_line", "metres_lost_after"):
            v = [0.0 if not np.isfinite(o[name]) else o[name] for o in own]
            f[f"{name}_hi"], f[f"{name}_lo"] = max(v), min(v)
    else:
        f["no_usual_laps"] = 1.0

    p = places(laps, drivers, found, note_s)
    f["places_gained"], f["places_lost"] = max(0.0, *p), max(0.0, *(-x for x in p))
    now = [laps[(laps.drv == d) & (laps.lST <= found)].sort_values("lap").tail(1) for d in drivers]
    f["first_lap"] = float(any(len(x) and x.lap.iloc[0] == 1 for x in now))
    age = [float(x.life.iloc[0]) if len(x) and np.isfinite(x.life.iloc[0]) else 1.0 for x in now]
    f["tyre_age_hi"], f["tyre_age_lo"] = max(age), min(age)
    f["sprint"] = float(session == "Sprint")
    code = [s for tm, s in zip(status["Time"], status["Status"]) if tm <= found]
    recent = [s for tm, s in zip(status["Time"], status["Status"]) if found - 60 <= tm <= end]
    f["safety_car"] = float(any(str(s) in "4567" for s in code[-1:] + recent))
    wet = [bool(r) for tm, r in rain if tm <= found][-1:]
    f["rain"] = float(any(wet) or any(len(x) and str(x.compound.iloc[0]).upper() in ("INTERMEDIATE", "WET") for x in now))
    return f
