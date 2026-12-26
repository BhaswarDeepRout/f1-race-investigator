"""Teammate comparison, car strengths and the check behind the ghost lap. All of them compare laps of one race that `laps.Race` marks as usable."""

import numpy as np
import pandas as pd

from .laps import GRID, Race, blocks

SHARED = 5  # laps that both teammates need
TEAM_LAPS = 10  # laps a team needs before its strengths are shown
REACH = 120  # metres to each side of a corner's slowest point that belong to the corner
SLOW, MEDIUM = 120, 200  # km/h at the slowest point: below the first is slow, up to the second is medium, above is fast
FLAT = 10  # km/h: where the field loses less than this, a numbered corner is part of a straight
KINDS = ["slow corners", "medium corners", "fast corners", "straights"]
AROUND = 2  # laps before and after with which a lap is compared
ROUNDS = 2000


def ranged(rows: np.ndarray, size: int = 5, seed: int = 0) -> tuple[float, float]:
    """95% range of the middle value, from resampling blocks of neighbouring laps."""
    rng = np.random.default_rng(seed)
    v = [np.median(rows[blocks(np.arange(len(rows)), size, rng)]) for _ in range(ROUNDS)]
    return float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))


def shared_laps(race: Race, a: str, b: str) -> list[tuple[int, int]]:
    """Rows of the laps that two drivers can be compared on: the same lap number, both clean and usable, on the same kind of tyre."""
    t = race.table
    t = t[t.clean & t.usable & t.compound.notna()]
    m = t[t.drv == a].reset_index().merge(t[t.drv == b].reset_index(), on=["lap", "compound"], suffixes=("_a", "_b")).sort_values("lap")
    return list(zip(m.index_a, m.index_b))


def edges(corners: list[dict]) -> np.ndarray:
    """Each corner's part of the lap: halfway to its neighbours."""
    at = np.array([c["at"] for c in corners])
    return np.r_[0, (at[1:] + at[:-1]) / 2, 1]


def parts_of_lap(time: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Seconds spent between neighbouring places, for each lap."""
    return np.diff(np.stack([np.interp(at, GRID, t) for t in np.atleast_2d(time)]), axis=1)


def teammates(race: Race) -> list[dict]:
    """Every team with two drivers: who was faster on shared laps, in each sector and each corner. Positive means the second driver was slower."""
    out, t, at = [], race.table, edges(race.corners)
    for team, q in t.groupby("team"):
        crew = sorted(q.drv.unique())
        if len(crew) != 2:
            continue
        pair = shared_laps(race, *crew)
        row = dict(team=team, drivers=crew, laps=len(pair))
        if len(pair) >= SHARED:
            i, j = map(list, zip(*pair))
            gap = t.time.to_numpy()[j] - t.time.to_numpy()[i]
            corner = parts_of_lap(race.time[j], at) - parts_of_lap(race.time[i], at)
            low, high = ranged(gap)
            slowest = [[float(np.median([race.speed[k][(GRID >= a) & (GRID <= b)].min() for k in rows])) for a, b in zip(at, at[1:])] for rows in (i, j)]
            row |= dict(gap=float(np.median(gap)), low=low, high=high, faster=[int((gap > 0).sum()), int((gap < 0).sum())],
                        sectors=[float(np.median(t[s].to_numpy()[j] - t[s].to_numpy()[i])) for s in ("s1", "s2", "s3")],
                        corners=[dict(name=c["name"], gap=float(np.median(corner[:, k])), a=slowest[0][k], b=slowest[1][k]) for k, c in enumerate(race.corners)],
                        older=float(np.median(t.life.to_numpy()[j] - t.life.to_numpy()[i])))
        out.append(row)
    return out


def sector_check(race: Race) -> pd.DataFrame:
    """Gap between teammates at the end of sectors 1 and 2, from telemetry with only the lap times known, against the official one; and the lap gap spread evenly over the lap."""
    t, rows = race.table, []
    for team, q in t.groupby("team"):
        crew = sorted(q.drv.unique())
        if len(crew) != 2:
            continue
        for i, j in shared_laps(race, *crew):
            free = [unpinned(race.speed[k], t.time.iloc[k]) for k in (i, j)]
            for s, place in enumerate(race.sectors):
                official = [t.s1.iloc[k] + (t.s2.iloc[k] if s else 0) for k in (i, j)]
                if not np.isfinite(official).all():
                    continue
                rows.append(dict(race=race.id, team=team, lap=t.lap.iloc[i], sector=s + 1, real=official[1] - official[0],
                                 telemetry=np.interp(place, GRID, free[1]) - np.interp(place, GRID, free[0]), even=(t.time.iloc[j] - t.time.iloc[i]) * place))
    return pd.DataFrame(rows)


def unpinned(speed: np.ndarray, lap_time: float, upto: float | None = None, at: float | None = None) -> np.ndarray:
    """Time at each place from the speed alone, stretched to the lap time; and, if given, to the time `at` which the place `upto` was reached."""
    d = np.r_[0, np.cumsum(2 / (np.maximum(speed[1:], 20) + np.maximum(speed[:-1], 20)))]
    if upto is None:
        return d / d[-1] * lap_time
    cut = np.interp(upto, GRID, d)
    return np.where(d <= cut, d / cut * at, at + (d - cut) / (d[-1] - cut) * (lap_time - at))


def ghost_check(race: Race) -> pd.DataFrame:
    """Time at the end of sector 2 when only sector 1 and the lap time are known: from the lap's own speed, and from the field's usual lap."""
    t = race.table
    usual, rows = np.median(race.speed[(t.clean & t.usable).to_numpy()], axis=0), []
    for k in np.flatnonzero((t.usable & t.clean & t.s1.notna() & t.s2.notna()).to_numpy()):
        r = t.iloc[k]
        own, field = (np.interp(race.sectors[1], GRID, unpinned(v, r.time, race.sectors[0], r.s1)) for v in (race.speed[k], usual))
        rows.append(dict(race=race.id, drv=r.drv, lap=r.lap, own=own - r.s1 - r.s2, field=field - r.s1 - r.s2, speed=float(np.interp(race.sectors[1], GRID, race.speed[k]))))
    return pd.DataFrame(rows)


def sections(race: Race) -> list[dict]:
    """The lap cut into corners and straights, in order: from, to, kind and the numbers of its corners."""
    t = race.table
    field = np.median(race.speed[(t.clean & t.usable).to_numpy()], axis=0)
    reach, spots = REACH / race.length, []
    for c in race.corners:
        near = np.flatnonzero(np.abs(GRID - c["at"]) <= 80 / race.length)
        k = near[field[near].argmin()]
        lost = min(field[(GRID >= GRID[k] - 2 * reach) & (GRID <= GRID[k])].max(), field[(GRID >= GRID[k]) & (GRID <= GRID[k] + 2 * reach)].max()) - field[k]
        spots.append((GRID[k], float(field[k]), c["name"], lost))
    spots = sorted(s for s in spots if s[3] >= FLAT)
    out, last = [], 0.0
    for i, (at, v, name, _) in enumerate(spots):
        low = max(at - reach, (spots[i - 1][0] + at) / 2 if i else 0.0, 0.0)
        high = min(at + reach, (at + spots[i + 1][0]) / 2 if i + 1 < len(spots) else 1.0, 1.0)
        kind = KINDS[0] if v < SLOW else KINDS[1] if v <= MEDIUM else KINDS[2]
        if low > last + 1e-9:
            out.append(dict(start=last, end=low, kind=KINDS[3], corners=[]))
        if high > low:
            out.append(dict(start=low, end=high, kind=kind, corners=[name], speed=v))
        last = max(last, high)
    if last < 1:
        out.append(dict(start=last, end=1.0, kind=KINDS[3], corners=[]))
    return out


def against_field(value: np.ndarray, lap: np.ndarray) -> np.ndarray:
    """Each lap's values minus the middle of all cars' values on the same laps of the race. NaN where fewer than 6 laps are there to compare with."""
    out = np.full(value.shape, np.nan)
    for n in np.unique(lap):
        near = np.abs(lap - n) <= AROUND
        if near.sum() >= 6:
            out[lap == n] = value[lap == n] - np.median(value[near], axis=0)
    return out


def strengths(race: Race, only: np.ndarray | None = None, ranges: bool = True) -> dict:
    """Seconds a lap that each team wins or loses against the average team in each kind of place, and its speeds there. Negative seconds are faster."""
    cut, t = sections(race), race.table
    use = (t.clean & t.usable & t.clear).to_numpy() & (True if only is None else only)  # a lap spent behind another car shows that car, not this one
    at, kind = np.r_[[s["start"] for s in cut], 1.0], np.array([KINDS.index(s["kind"]) for s in cut])
    each = parts_of_lap(race.time[use], at)
    secs = np.stack([each[:, kind == k].sum(1) for k in range(4)], 1)
    speed = race.speed[use]
    slowest = np.stack([speed[:, (GRID >= s["start"]) & (GRID <= s["end"])].min(1) if s["corners"] else np.zeros(len(speed)) for s in cut], 1)
    low = np.stack([slowest[:, kind == k].mean(1) if (kind == k).any() else np.full(len(speed), np.nan) for k in range(3)], 1)
    values = np.concatenate([secs, low, speed.max(1)[:, None]], 1)
    lap, team = t.lap.to_numpy()[use], t.team.to_numpy()[use]
    rel, rows = against_field(values, lap), {}
    for name in sorted(set(team)):
        q = rel[(team == name) & np.isfinite(rel[:, 0])]
        rows[name] = dict(laps=len(q), middle=np.median(q, axis=0) if len(q) >= TEAM_LAPS else None, q=q)
    shown = [n for n, r in rows.items() if r["middle"] is not None]
    mean = np.mean([rows[n]["middle"] for n in shown], axis=0)
    out = {}
    for n, r in rows.items():
        out[n] = dict(laps=r["laps"])
        if r["middle"] is not None:
            v = r["middle"] - mean
            out[n] |= dict(seconds=v[:4].tolist(), slowest=v[4:7].tolist(), top=float(v[7]))
            if ranges:
                out[n]["range"] = [[x - mean[k] for x in ranged(r["q"][:, k])] for k in range(4)]
    return dict(sections=cut, teams=out, share=[float(np.median(secs[:, k] / secs.sum(1))) for k in range(4)], field_top=float(np.median(speed.max(1))))
