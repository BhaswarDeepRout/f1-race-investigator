"""Possible driver mistakes: one corner where a lap suddenly loses much more time than usual, with an unusual speed there.

The source gives positions on one line, so nothing here can see a car run wide or a wheel lock. Only the speed hints at it, so every result says "possible".
"""

import numpy as np

from . import slow as S

BEFORE, AFTER = 200.0, 350.0  # metres around a corner in which its loss is counted
LOSS = 0.45  # seconds lost at one corner, at least
ALONE = 1.8  # the corner loses at least this many times as much as the next worst one
SPREAD = 4.0  # and this many times the usual scatter of the same driver at that corner
SLOWER = 8.0  # km/h: lower slowest speed, or lower speed on the way out, that makes it more than a scatter of timing
EARLY = 20.0  # metres: a car that brakes this much earlier than usual is lifting or letting someone by, which is no mistake
KINDS = {"in": "possible lock-up, or too fast into the corner", "out": "possible slide or wide exit"}


def zones(f) -> list[tuple[int, int, int]]:
    """(from, corner, to) as steps of 8 m for each corner."""
    n, at = f.points.shape[1], [round(c["at"] * f.points.shape[1]) for c in f.corners]
    out = []
    for i, k in enumerate(at):
        lo = max(0, k - int(BEFORE / f.step), (at[i - 1] + k) // 2 if i else 0)
        hi = min(n - 1, k + int(AFTER / f.step), at[i + 1] if i + 1 < len(at) else n - 1)
        out.append((lo, k, max(hi, lo + 5)))
    return out


def lost_at(f, drv: str, lap: int, time: float, loss: float, good: list[int]):
    """Seconds lost on each step against the driver's good laps, with both laps. None without telemetry."""
    now, usual = f.lap(drv, lap), f.usual(drv, good) if good else None
    if now is None or usual is None or np.isnan(now[:, 0]).mean() > 0.10:
        return None
    return S.seconds(now[:, 0], time, f.step) - S.seconds(usual[:, 0], time - loss, f.step), now, usual


def scatter(f, rows) -> dict:
    """How much each driver's clean laps differ at each corner: the middle distance from their middle loss, in seconds."""
    z, by = zones(f), {}
    for r in rows:
        if r.clean and (x := lost_at(f, r.drv, r.lap, r.time, r.loss, r.good)) is not None:
            by.setdefault(r.drv, []).append([x[0][a:b].sum() for a, _, b in z])
    return {c: np.maximum(1.4826 * np.median(np.abs(np.array(v) - np.median(v, axis=0)), axis=0), 0.03) for c, v in by.items() if len(v) >= 5}


def look(f, r, usual_scatter: dict) -> dict | None:
    """The corner that stands out on one lap, with everything measured there. `found` says whether it passes the rules."""
    x = lost_at(f, r.drv, r.lap, r.time, r.loss, r.good)
    if x is None:
        return None
    step, now, usual = x
    z = zones(f)
    lost = np.array([step[a:b].sum() for a, _, b in z])
    k = int(lost.argmax())
    a, c, b = z[k]
    rest = np.delete(lost, [i for i in (k - 1, k, k + 1) if 0 <= i < len(lost)])  # neighbours share the same mistake
    v, u = now[a:b, 0], usual[a:b, 0]
    with np.errstate(all="ignore"):
        slowest = float(np.nanmin(v) - np.nanmin(u))
        way_out = slice(int(np.nanargmin(u)) + int(60 / f.step), None)
        out = float(np.nanmedian(v[way_out] - u[way_out])) if np.isfinite(v[way_out] - u[way_out]).any() else 0.0
        on = [np.flatnonzero(np.nan_to_num(p[a:b, 2]) > 0.5) for p in (now, usual)]
    later = float((on[0][0] - on[1][0]) * f.step) if len(on[0]) and len(on[1]) else 0.0  # metres; plus means braking later than usual
    kind = "in" if slowest <= -SLOWER else "out"
    scale = usual_scatter.get(r.drv)
    times = float(lost[k] / scale[k]) if scale is not None else 0.0
    found = lost[k] >= LOSS and lost[k] >= ALONE * max(rest.max() if len(rest) else 0, 0.05) and times >= SPREAD and min(slowest, out) <= -SLOWER and later > -EARLY
    return dict(found=bool(found), corner=f.corners[k]["name"], at=f.corners[k]["at"], lost=float(lost[k]), next=float(rest.max()) if len(rest) else 0.0, times=times,
                slowest=slowest, way_out=out, later=later, kind=kind)


def racing(f):
    """The laps that are searched: no pit stop, no flag, not the first lap, with good laps to compare with."""
    d = f.table
    return d[d.finished & (d.lap > 1) & ~d.in_lap & ~d.out_lap & (d.flag == "clear") & d.loss.notna() & d.good.notna()]
