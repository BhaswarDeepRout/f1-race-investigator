"""The circuit outline of one race weekend, drawn from that weekend's own position data."""

import re

import numpy as np

POINTS = 800  # points around the outline
CORNER_NEAR = 20.0  # metres: a published corner this close to the outline belongs to this layout


def lap_path(x: np.ndarray, y: np.ndarray, dist: np.ndarray, n: int = POINTS) -> np.ndarray | None:
    """One lap as n points in metres, evenly spaced by the share of the lap driven. Published positions are in tenths of a metre."""
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(dist)
    if ok.sum() < 100:
        return None
    s = dist[ok] / dist[ok][-1]
    keep = np.concatenate([[True], np.diff(s) > 0])
    q = np.arange(n) / n
    return np.column_stack([np.interp(q, s[keep], v[ok][keep] / 10) for v in (x, y)])


def closed_length(p: np.ndarray) -> float:
    return float(np.hypot(*(np.roll(p, -1, axis=0) - p).T).sum())


def resample(p: np.ndarray, n: int = POINTS) -> np.ndarray:
    """The same closed line with evenly spaced points, starting at the same place."""
    q = np.vstack([p, p[:1]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    at = np.linspace(0, s[-1], n, endpoint=False)
    return np.column_stack([np.interp(at, s, q[:, k]) for k in (0, 1)])


def outline(paths: list[np.ndarray], readings: np.ndarray) -> np.ndarray:
    """The average driven line, as evenly spaced points from the start and finish line.

    A rough line (the middle of several laps) only sorts the readings by their place on the lap. The outline itself is the average of the real position
    readings in each short stretch, so corners are not cut by joining readings that are 15 metres apart.
    """
    share, off = project(resample(np.median(np.array(paths), axis=0)), readings)
    near = off < 15
    which = (share[near] * POINTS).astype(int) % POINTS
    count = np.bincount(which, minlength=POINTS)
    mean = np.column_stack([np.bincount(which, weights=readings[near, k], minlength=POINTS) for k in (0, 1)])
    return resample(mean[count > 0] / count[count > 0, None])


def real_readings(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Positions that were measured, not filled in between: those are whole numbers in the source. In metres."""
    m = np.isfinite(x) & np.isfinite(y)
    m &= (np.abs(x - np.round(x)) < 1e-3) & (np.abs(y - np.round(y)) < 1e-3)
    return np.column_stack([x[m], y[m]]) / 10


def project(line: np.ndarray, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For each position: how far around the outline it is (0 to 1), and its distance from the outline in metres."""
    a, b = line, np.roll(line, -1, axis=0)
    d = b - a
    dd = (d**2).sum(axis=1)
    share, off = np.empty(len(xy)), np.empty(len(xy))
    for i in range(0, len(xy), 2000):
        q = xy[i : i + 2000, None, :]
        u = np.clip(((q - a) * d).sum(axis=2) / dd, 0, 1)
        r = np.hypot(*np.moveaxis(a + u[..., None] * d - q, 2, 0))
        j = r.argmin(axis=1)
        k = np.arange(len(j))
        share[i : i + 2000], off[i : i + 2000] = ((j + u[k, j]) / len(line)) % 1, r[k, j]
    return share, off


def corners_on(line: np.ndarray, corners: dict) -> tuple[list[dict], list[dict]]:
    """Published corners that sit on this weekend's outline, with their place around it; and those that do not, which are left out."""
    xy = np.column_stack([corners["X"], corners["Y"]]).astype(float) / 10
    share, off = project(line, xy)
    letters = corners.get("CornerLetter") or [""] * len(xy)
    rows = [dict(name=f"{n}{(l or '').strip()}", at=float(s), off=float(o)) for n, l, s, o in zip(corners["CornerNumber"], letters, share, off)]
    return [r for r in rows if r["off"] <= CORNER_NEAR], [r for r in rows if r["off"] > CORNER_NEAR]


def lap_length(fastest_laps: list[dict]) -> float | None:
    """Official lap length in metres: the FIA table gives the time and the average speed of each driver's fastest lap.

    Some pages pair a time with the speed of another lap, so a length counts only when at least five drivers agree on it to the metre.
    """
    out = []
    for r in fastest_laps:
        m = re.fullmatch(r"(\d+):(\d+\.\d+)", str(r.get("laptime") or r.get("lap_time") or ""))
        v = r.get("speed") or r.get("kmh")
        if m and v:
            out.append((int(m[1]) * 60 + float(m[2])) * float(v) / 3.6)
    agree = [[b for b in out if abs(a - b) < 1] for a in out]
    best = max(agree, key=len, default=[])
    return float(np.median(best)) if len(best) >= 5 else None


def segments(corners: list[dict]) -> np.ndarray:
    """Where one corner's part of the lap ends and the next begins: halfway between neighbours. Together the parts make the whole lap."""
    at = np.array([c["at"] for c in corners])
    return np.concatenate([[0.0], (at[1:] + at[:-1]) / 2, [1.0]])


def corner_times(share: np.ndarray, t: np.ndarray, speed: np.ndarray, corners: list[dict], lap_time: float) -> list[dict] | None:
    """Time spent in each corner's part of one lap, and the slowest speed there. The times add up to the lap time."""
    s = np.unwrap(share, period=1)
    s = s - np.round(s[0])
    s = np.maximum.accumulate(s)
    if s[-1] < 0.98 or s[-1] > 1.02 or len(s) < 100:
        return None
    s, t2 = np.concatenate([[min(0, s[0] - 1e-9)], s, [max(1, s[-1] + 1e-9)]]), np.concatenate([[0], np.clip(t, 0, lap_time), [lap_time]])
    edge = segments(corners)
    when = np.interp(edge, s, t2)
    when[0], when[-1] = 0, lap_time
    out = []
    for k, c in enumerate(corners):
        m = (s[1:-1] >= edge[k]) & (s[1:-1] <= edge[k + 1])
        out.append(dict(corner=c["name"], seconds=float(when[k + 1] - when[k]), slowest=float(speed[m].min()) if m.any() else np.nan))
    return out
