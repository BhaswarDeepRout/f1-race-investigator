"""When did the other tyre become quicker? Two questions, kept apart: when it did, seen afterwards from the whole race, and from which lap the laps driven so far showed it.

Cars are compared within one lap, so rain and a drying track are the same for both. Only laps without a flag and with a clear road count, and the driver is taken out: every driver has a
level that is the same on both tyres. The difference between the tyres may move from lap to lap, by as much as it usually does, so a lap without both tyres is bridged and gets a wider range.
Lap times come from the official timing feed.
"""

import numpy as np
import pandas as pd
from scipy.stats import norm

from .laps import CLEAR, with_traffic

KIND = {"INTERMEDIATE": "I", "WET": "W"}
NAME = dict(I="intermediates", W="full wets", S="slicks")
AROUND = 8  # laps before and after the lap by which most cars had changed
LEAST, CARS, BOTH = 5, 3, 2  # laps and cars needed on each kind of tyre, and laps on which both were driven
WIDE = 6  # a range over more laps than this is not a switch point
DRIVER, NOISE, MOVE = 0.015, 0.012, 0.03  # usual size of a driver's level, of the error of one lap, and of the move of the difference in one lap, as shares of the lap time. From 2018 to 2023
BESIDE = 2  # laps before those with both tyres that may still hold the switch point
START = 0.10  # the difference may start this far from zero
SURE = 0.8  # how sure the laps so far must make it
ROUNDS = 2000
BEHIND = 1.0  # how much larger the error of a lap is when the car was less than two seconds behind another one


def tyre(compound: pd.Series) -> pd.Series:
    return compound.map(KIND).fillna("S")


def changes(race: pd.DataFrame) -> list[tuple[int, str, str]]:
    """Every lap from which most cars were on another kind of tyre: the lap, the old and the new kind."""
    n = race.assign(kind=tyre(race.compound)).groupby(["lap", "kind"]).drv.nunique().unstack(fill_value=0)
    most = n.idxmax(axis=1)
    return [(int(b), most[a], most[b]) for a, b in zip(most.index, most.index[1:]) if most[a] != most[b]]


def fair(race: pd.DataFrame, clear: float = CLEAR) -> pd.DataFrame:
    """Laps that can be compared: no flag, no stop, nothing odd, and at least two seconds to the car ahead when the lap began."""
    d = with_traffic(race)
    return d[d.clean & (d.ahead_s >= clear)].assign(kind=lambda x: tyre(x.compound))


def near(laps: pd.DataFrame, at: int, old: str, new: str) -> pd.DataFrame:
    return laps[laps.kind.isin([old, new]) & laps.lap.between(at - AROUND, at + AROUND)]


def enough(d: pd.DataFrame, old: str, new: str) -> dict:
    a, b = d[d.kind == old], d[d.kind == new]
    n = dict(old=len(a), new=len(b), old_cars=a.drv.nunique(), new_cars=b.drv.nunique(), both=len(set(a.lap) & set(b.lap)))
    return n | dict(ok=min(n["old"], n["new"]) >= LEAST and min(n["old_cars"], n["new_cars"]) >= CARS and n["both"] >= BOTH)


def fit(d: pd.DataFrame, new: str, laps: np.ndarray, move: float = MOVE, noise: float = NOISE, driver: float = DRIVER, behind: float = BEHIND) -> dict:
    """The new tyre minus the old one on every lap, as a share of the lap time: the most likely value and how sure it is. Every lap has its own level, so whatever changes for all cars drops out."""
    middle, k, n = float(d.time.median()), np.searchsorted(laps, d.lap), len(laps)
    y, on, (who, code) = d.time.to_numpy(float) / middle - 1, (d.kind == new).to_numpy(float), np.unique(d.drv, return_inverse=True)
    m = np.c_[np.eye(n)[k], np.eye(n)[k] * on[:, None], np.eye(len(who))[code]]
    step = np.diff(np.eye(n), axis=0)
    hold = np.zeros((m.shape[1], m.shape[1]))
    hold[:n, :n] = np.eye(n) / 0.5**2  # the level of a lap is as good as free
    hold[n:2 * n, n:2 * n] = step.T @ step / move**2 + np.eye(n) / (n * START**2)
    hold[2 * n:, 2 * n:] = np.eye(len(who)) / driver**2
    e = noise * (np.where(d.ahead_s < CLEAR, behind, 1.0) if "ahead_s" in d else np.ones(len(d)))  # the error of each lap
    a = (m.T / e**2) @ m + hold
    cov = np.linalg.inv(a)
    b = cov @ (m.T @ (y / e**2))
    evidence = 0.5 * (np.linalg.slogdet(hold)[1] - np.linalg.slogdet(a)[1] - (y / e) @ (y / e) + b @ a @ b) - np.log(e).sum()
    return dict(laps=laps, middle=middle, level=b[:n], diff=b[n:2 * n], cov=cov[n:2 * n, n:2 * n], driver=dict(zip(who, b[2 * n:])), evidence=float(evidence))


def quicker(f: dict) -> np.ndarray:
    """How sure it is, lap by lap, that the new tyre is the quicker one."""
    return norm.cdf(-f["diff"] / np.sqrt(np.diag(f["cov"])))


def crossing(f: dict, first: int, last: int, seed: int = 0) -> tuple[float, float, float]:
    """The lap from which the new tyre stays quicker, from two laps before both were driven to the last lap on which they were: the middle and the 95% range of many
    histories that fit the laps. The first of these laps means that it was quicker before both were seen, one lap after the last that it was not quicker while the old one was still there."""
    use = (f["laps"] >= first - BESIDE) & (f["laps"] <= last)
    path = np.random.default_rng(seed).multivariate_normal(f["diff"], f["cov"], ROUNDS, method="cholesky")[:, use] < 0
    stays = np.logical_and.accumulate(path[:, ::-1], axis=1).sum(axis=1)  # laps at the end on which it is quicker
    return tuple(float(v) for v in np.quantile(f["laps"][use][-1] + 1 - stays, [0.5, 0.025, 0.975], method="nearest"))


def known(laps: pd.DataFrame, at: int, old: str, new: str) -> int | None:
    """The first lap after which the laps driven until then make it at least 80% sure that the new tyre is quicker. No later lap is used."""
    d = laps[laps.kind.isin([old, new])]
    for lap in range(max(2, at - AROUND), at + AROUND + 1):
        so_far = d[d.lap.between(lap - AROUND, lap)]
        if (so_far.kind == new).any() and (so_far.kind == old).any() and quicker(fit(so_far, new, np.arange(max(1, lap - AROUND), lap + 1)))[-1] >= SURE:
            return lap
    return None


def switch(race: pd.DataFrame, at: int, old: str, new: str, clear: float = CLEAR) -> dict:
    """Everything the page shows about one change of tyres."""
    laps = fair(race, clear)
    d = near(laps, at, old, new)
    n = enough(d, old, new)
    out = dict(at=at, old=old, new=new, laps=n, point=None, low=None, high=None, known=None, why_not=None if n["ok"] else "too few laps")
    if not n["ok"]:
        return out
    f = out["fit"] = fit(d, new, np.arange(max(1, at - AROUND), min(int(race.lap.max()), at + AROUND) + 1))
    both = sorted(set(d.lap[d.kind == old]) & set(d.lap[d.kind == new]))
    first, last = max(both[0] - BESIDE, f["laps"][0]), both[-1]
    point, low, high = crossing(f, both[0], both[-1])
    out |= dict(both=(int(both[0]), int(both[-1])), point=point, low=low, high=high, known=known(laps, at, old, new))
    if high <= both[0]:
        out["why_not"] = "quicker before both were seen"
    elif low > last:
        span = (f["laps"] >= both[0]) & (f["laps"] <= last)
        out["why_not"] = "only for a while" if (quicker(f)[span] >= SURE).any() else "never quicker"
    elif high - low > WIDE or low <= first or high > last:
        out["why_not"] = "range too wide"
    return out


def held_out(race: pd.DataFrame, clear: float = CLEAR, driver: float = DRIVER, behind: float = BEHIND) -> pd.DataFrame:
    """The check: for every two cars on different tyres on the same lap, which tyre is quicker, worked out without these two cars. Each pair counts once, at the change of tyres nearest to it."""
    laps, rows, done = fair(race, clear), [], set()
    share = laps.time / laps.groupby(["lap", "kind"]).time.transform("median") - 1
    level = {(drv, lap): v.median() for drv, q in share.groupby(laps.drv) for lap in set(laps.lap[q.index]) for v in [q[laps.lap[q.index] != lap]]}  # from the driver's other laps

    def usual(car):
        v = level[car.drv, car.lap]
        return 0.0 if v != v else v

    cars = race.assign(kind=tyre(race.compound)).groupby(["lap", "kind"]).drv.nunique()
    sets = [(at, old, new, near(laps, at, old, new)) for at, old, new in changes(race)]
    pairs = [(abs(lap - at), at, old, new, lap, i, j) for at, old, new, d in sets if enough(d, old, new)["ok"]
             for lap, z in d.groupby("lap") for i in z.index[z.kind == old] for j in z.index[z.kind == new]]
    data = {at: d for at, _, _, d in sets}
    for _, at, old, new, lap, i, j in sorted(pairs):
        if frozenset((i, j)) in done:
            continue
        done.add(frozenset((i, j)))
        d, a, b = data[at], laps.loc[i], laps.loc[j]
        span = np.arange(max(1, at - AROUND), min(int(race.lap.max()), at + AROUND) + 1)
        says = quicker(fit(d[~d.drv.isin([a.drv, b.drv])], new, span, driver=driver, behind=behind))[lap - span[0]] > 0.5
        rows.append(dict(at=at, lap=int(lap), old=a.drv, new=b.drv, says=bool(says), most=bool(cars.get((lap, new), 0) > cars.get((lap, old), 0)),
                         real=bool(b.time / (1 + usual(b)) < a.time / (1 + usual(a)))))
    return pd.DataFrame(rows)
