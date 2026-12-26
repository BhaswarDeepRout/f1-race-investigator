"""Who is driving? One corner in, a driver out: the labelled windows, hand-made features, and the scores."""

import numpy as np
import pandas as pd

from . import windows as W

BEFORE = 40  # points of the window before the corner: 320 m, and 192 m after it
APART = 12  # corners closer than this many points to the last one used are part of the same window
LAPS = 6  # laps a driver and race
SEASONS = {2024: (2022, 2023), 2025: (2023, 2024)}  # season checked: seasons learned from
REHEARSAL = {2023: (2022,)}  # the only split on which settings may be chosen
ENOUGH = 5  # race weekends a driver needs in the seasons learned from


def spread(q: pd.DataFrame, n: int = LAPS) -> pd.DataFrame:
    """At most n rows, evenly spread from first to last."""
    return q if len(q) <= n else q.iloc[np.round(np.linspace(0, len(q) - 1, n)).astype(int)]


def even_throttle(car: np.ndarray) -> np.ndarray:
    """Some cars' sensors read 99% at full throttle or 1% with the foot off, season after season. That names the car, not the driver, so both ends are cut off."""
    car = car.copy()
    car[:, 1] = np.clip((car[:, 1] - 5) / 90, 0, 1) * 100
    return car


def corner_starts(corners: np.ndarray, n: int) -> np.ndarray:
    """First point of the window of each corner that fits inside the lap."""
    out, last = [], -APART
    for i in np.sort((np.asarray(corners) * n).astype(int)):
        if i - last < APART or i - BEFORE < 0 or i - BEFORE + W.WINDOW > n:
            continue
        out.append(i - BEFORE)
        last = i
    return np.array(out, int)


FEATURES = ["entry_speed", "top_speed", "lowest_speed", "lowest_at", "exit_speed", "speed_before", "speed_after", "brake_from", "brake_to", "brake_share", "lift_at", "throttle_from",
            "full_from", "throttle_mean", "coasting", "both_pedals", "throttle_work", "gear_lowest", "gear_highest", "gear_changes", "rpm_highest", "rpm_lowest",
            "rpm_at_lowest", "rpm_at_upshift", "hardest_braking", "hardest_acceleration", "speed_per_rpm", "turn_total", "turn_sharpest", "turn_sharpest_at", "turn_amount"]


def by_hand(car: np.ndarray, turn: np.ndarray) -> np.ndarray:
    """Features a person would choose. `car` is (windows, speed/throttle/brake/gear/rpm, points) in real units, without missing readings."""
    v, thr, br, gear, rpm = (car[:, k] for k in range(5))
    n, m = v.shape
    row, at = np.arange(n), np.arange(m)

    def first(cond, otherwise=m):
        return np.where(cond.any(1), cond.argmax(1), otherwise)

    low = v.argmin(1)
    on = br > 0.5
    after = at >= low[:, None]
    energy = np.diff((v / 3.6) ** 2, axis=1) / 2 / W.STEP_M / 9.81
    up = np.diff(np.round(gear), axis=1) > 0
    g = np.maximum(gear, 1)
    return np.column_stack([
        v[:, 0], v.max(1), v[row, low], low, v[:, -1], v[row, np.maximum(low - 8, 0)], v[row, np.minimum(low + 8, m - 1)],
        first(on), m - first(on[:, ::-1]), on.mean(1), first(thr < 90), first((thr > 20) & after), first((thr > 95) & after), thr.mean(1),
        ((thr < 5) & ~on).mean(1), ((thr > 10) & on).mean(1), np.abs(np.diff(thr, axis=1)).sum(1),
        gear.min(1), gear.max(1), np.abs(np.diff(gear, axis=1)).sum(1),
        rpm.max(1), rpm.min(1), rpm[row, low], np.where(up.any(1), (rpm[:, :-1] * up).sum(1) / np.maximum(up.sum(1), 1), 0),
        energy.min(1), energy.max(1), np.median(v / rpm / g, axis=1) * 1e4,
        turn.sum(1), np.abs(turn).max(1), np.abs(turn).argmax(1), np.abs(turn).sum(1)]).astype(np.float32)


def scores(p: np.ndarray, y: np.ndarray, mates: np.ndarray, learned_team: np.ndarray) -> dict[str, np.ndarray]:
    """For every window: was the driver right, was the team right and then a coin toss, and was the driver preferred to the teammate?

    p: chance of each driver. y: the driver. mates: number of the teammate, or -1. learned_team: team of each driver in the last season learned from.
    """
    row = np.arange(len(y))
    best = p.argmax(1)
    names = np.unique(learned_team)
    crew = np.stack([p[:, learned_team == t].sum(1) for t in names], 1)
    chosen = names[crew.argmax(1)]
    same = learned_team[None, :] == chosen[:, None]
    coin = np.where(same[row, y], 1 / same.sum(1), 0)
    against = np.where(mates >= 0, (p[row, y] > p[row, mates]) + 0.5 * (p[row, y] == p[row, mates]), np.nan)
    return dict(driver=(best == y).astype(float), team_then_coin=coin, against_teammate=against)


def interval(value: np.ndarray, weekend: np.ndarray, rounds: int = 10_000, seed: int = 0) -> list[float]:
    """Mean over windows, and its 95% range from drawing whole race weekends again."""
    ok = np.isfinite(value)
    names, k = np.unique(weekend[ok], return_inverse=True)
    total, count = np.bincount(k, value[ok]), np.bincount(k)
    pick = np.random.default_rng(seed).integers(0, len(names), (rounds, len(names)))
    means = total[pick].sum(1) / count[pick].sum(1)
    return [float(value[ok].mean()), *(float(q) for q in np.quantile(means, [0.025, 0.975]))]
