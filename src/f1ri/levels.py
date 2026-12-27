"""Takes figures apart into the levels behind them, such as a driver over the years, a car in one season and a driver in that season.

Each level is pulled towards zero, the more so the less it is known.
"""

from itertools import permutations

import numpy as np
import pandas as pd


def learn(y, error2, parts: pd.DataFrame, spread: dict[str, float]) -> dict[str, dict]:
    """The levels behind the figures `y`. `parts` names for each figure which level of each kind is in it, `spread` says how much the levels of a kind differ,
    and `error2` is the squared error of each figure."""
    names, blocks = [], []
    for k in (k for k in spread if spread[k] > 0 and len(parts)):
        code, found = pd.factorize(parts[k], sort=True)
        names += [(k, v) for v in found]
        blocks.append(np.eye(len(found))[code])
    if not names:
        return {k: {} for k in spread}
    Z = np.concatenate(blocks, 1)
    w = 1 / np.asarray(error2, float)
    b = np.linalg.solve((Z * w[:, None]).T @ Z + np.diag([1 / spread[k] ** 2 for k, _ in names]), (Z * w[:, None]).T @ np.asarray(y, float))
    out = {k: {} for k in spread}
    for (k, v), x in zip(names, b):
        out[k][v] = float(x)
    return out


def guess(levels: dict[str, dict], parts: pd.DataFrame) -> np.ndarray:
    """What the levels say about new figures. A level that was never seen counts as average."""
    return np.sum([parts[k].map(v).fillna(0).to_numpy(float) for k, v in levels.items()], axis=0) if len(parts) else np.zeros(0)


def paths(gaps: pd.DataFrame, seasons: list[int], base: float, drift: float, noise: float) -> dict[str, np.ndarray]:
    """Each driver's level in every one of the seasons, in the unit of the gaps, minus is faster. `gaps` holds one figure for a pair of teammates and a season (drv, mate, year, gap, races).

    A driver's level is their base and a small step from each season to the next, so that later seasons say more. All pairs are solved at once, which counts how strong each teammate was.
    """
    order = {y: i for i, y in enumerate(seasons)}
    d = gaps[gaps.year.isin(order)]
    who = sorted({*d.drv, *d.mate})
    at, n = {c: i for i, c in enumerate(who)}, len(seasons)
    Z = np.zeros((len(d), len(who) * n))  # for each driver the base, then the steps
    for i, r in enumerate(d.itertuples()):
        for c, sign in ((r.drv, 1), (r.mate, -1)):
            Z[i, at[c] * n : at[c] * n + order[r.year] + 1] = sign
    w = d.races.to_numpy(float) / noise**2
    pull = np.tile(np.r_[1 / base**2, np.full(n - 1, 1 / max(drift, 1e-6) ** 2)], len(who))
    b = np.linalg.solve((Z * w[:, None]).T @ Z + np.diag(pull), (Z * w[:, None]).T @ d.gap.to_numpy(float)).reshape(len(who), n)
    return dict(zip(who, b.cumsum(1)))


def drivers(gaps: pd.DataFrame, seasons: list[int], base: float, drift: float, noise: float) -> dict[str, float]:
    """Each driver's level after the last of the seasons."""
    return {c: float(v[-1]) for c, v in paths(gaps, seasons, base, drift, noise).items()}


def orders(seasons: list[int], most: int = 60) -> list[list[int]]:
    """Other orders of the same seasons: all of them, or a fixed draw when there are many."""
    if len(seasons) <= 4:
        return [list(p) for p in permutations(seasons) if list(p) != list(seasons)]
    rng, out = np.random.default_rng(0), []
    while len(out) < most:
        p = [int(v) for v in rng.permutation(seasons)]
        if p != list(seasons):
            out.append(p)
    return out
