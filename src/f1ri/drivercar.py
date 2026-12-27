"""Driver or car: race pace against the middle car, split into a driver's part, a car's part for the season, how a driver suits this car, the team's day and the rest.

Each part is pulled towards zero by as much as such parts usually vary. Only teammates and drivers who changed teams tell the driver and the car apart. The fingerprint is not used here.
"""

import itertools

import numpy as np
import pandas as pd

from .reliability import SAME

DRIVER, CAR, SUITS, DAY, REST = 0.239, 0.706, 0.118, 0.299, 0.299  # usual sizes in percent of the lap time, the most likely ones for 2018 to 2023
KNOWN = 5  # dry races before a driver is known
SHARED = 3  # dry races together before a pair counts in the check
ROUNDS = 400
# Round 2: a driver's part comes from qualifying, and half of it is believed. Between two new teammates the season then still lands about this much away from it, in percent of the lap time,
# beyond what the calculation and the season's own races explain. Both were chosen on 2019 to 2023 ("ranges" in results/round2_part2_doubts.json).
BELIEVED, BEYOND = 0.5, 0.25


def table(pace: pd.DataFrame) -> pd.DataFrame:
    """Dry races only, each against its own middle car."""
    d = pace[~pace.groupby(["year", "event"]).wet.transform("any")].reset_index(drop=True)
    d["race"] = d.year.astype(str) + " " + d.event
    d["y"] = d.pace - d.groupby("race").pace.transform("median")
    d["car"] = d.team + " " + d.year.astype(str)
    return d


def quali_table(times: pd.DataFrame) -> pd.DataFrame:
    """Qualifying as a table like the one of races: one figure a car, each part of qualifying compared with itself because the track gets faster."""
    out = []
    for _, d in times.assign(pct=100 * np.log(times.time)).groupby(["year", "event"]):
        car = d.groupby("drv").pct.mean()
        for _ in range(30):
            part = (d.pct - d.drv.map(car)).groupby(d.part).median()
            car = (d.pct - d.part.map(part)).groupby(d.drv).mean()
        out.append(d.drop_duplicates("drv").assign(pace=lambda x, c=car: x.drv.map(c), wet=False))
    return table(pd.concat(out))


def sums(d: pd.DataFrame) -> dict:
    """What each race adds to the calculation. A drawn set of races is then a sum, not a new calculation."""
    names, cars, both = sorted(d.drv.unique()), sorted(d.car.unique()), sorted(set(zip(d.drv, d.car)))
    n, m = len(names), len(cars)
    X = np.zeros((len(d), n + m + len(both) + 2))
    rows = np.arange(len(d))
    X[rows, d.drv.map({x: i for i, x in enumerate(names)})] = DRIVER
    X[rows, n + d.car.map({x: i for i, x in enumerate(cars)}).to_numpy()] = CAR
    X[rows, n + m + np.array([both.index(x) for x in zip(d.drv, d.car)])] = SUITS
    X[:, -2], X[:, -1] = 3, d.y
    team = pd.factorize(d.race + d.car)[0]
    many = np.bincount(team)
    mean = np.stack([np.bincount(team, weights=c) for c in X.T], axis=1) / many[:, None]
    X = (X - (1 - 1 / np.sqrt(1 + many * (DAY / REST) ** 2))[team][:, None] * mean[team]) / REST  # both cars of a team share its day
    race = pd.factorize(d.race)[0]
    return dict(names=names, cars=cars, both=both, each=np.stack([X[race == r].T @ X[race == r] for r in range(race.max() + 1)]))


def solve(s: dict, A: np.ndarray | None = None) -> dict:
    """The most likely parts. `A` is another sum of races than each one once."""
    n, m = len(s["names"]), len(s["cars"])
    A = s["each"].sum(0) if A is None else A
    cov = np.linalg.inv(A[:-1, :-1] + np.eye(len(A) - 1))
    b, sure = cov @ A[:-1, -1], np.sqrt(np.diag(cov))
    return dict(driver=b[:n] * DRIVER, car=b[n : n + m] * CAR, suits=b[n + m : -1] * SUITS, level=b[-1] * 3, sure=sure[:n] * DRIVER, sure_car=sure[n : n + m] * CAR)


def parts(d: pd.DataFrame) -> dict:
    s = sums(d)
    f = solve(s)
    return dict(driver=dict(zip(s["names"], f["driver"])), car=dict(zip(s["cars"], f["car"])), suits=dict(zip(s["both"], f["suits"])), level=f["level"])


def ranges(d: pd.DataFrame, rounds: int = ROUNDS, seed: int = 0) -> dict:
    """The parts with 95% ranges: the wider one of drawing whole races again and of the calculation itself."""
    s, rng = sums(d), np.random.default_rng(seed)
    f, n = solve(s), len(s["each"])
    times = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(rounds)]).astype(np.float32)
    drawn = times @ s["each"].reshape(n, -1).astype(np.float32)
    draws = [solve(s, A.reshape(s["each"].shape[1:]).astype(float)) for A in drawn]
    out = {}
    for what, sure, keys in (("driver", "sure", "names"), ("car", "sure_car", "cars")):
        low, high = np.quantile([x[what] for x in draws], [0.025, 0.975], axis=0)
        low, high = np.minimum(low, f[what] - 1.96 * f[sure]), np.maximum(high, f[what] + 1.96 * f[sure])
        out[what] = {k: (float(v), float(lo), float(hi)) for k, v, lo, hi in zip(s[keys], f[what], low, high)}
    return out


def told_apart(low: float, high: float) -> bool:
    return (high - low) / 2 <= DRIVER


def own_part(quali: pd.DataFrame) -> dict:
    """Round 2: each driver's part from qualifying alone, with the 95% range in which a season beside a new teammate should show it."""
    s = sums(quali)
    f, out = solve(s), {}
    for name, v, sure in zip(s["names"], f["driver"], f["sure"]):
        v, wide = BELIEVED * float(v), 1.96 * float(np.hypot(BELIEVED * sure, BEYOND / np.sqrt(2)))
        out[name] = (v, v - wide, v + wide)
    return out


def car_part(race: pd.DataFrame, own: dict, year: int) -> dict:
    """What is left of a team's race pace this season once its drivers' parts are taken out, against the middle car. Its range holds what is not known about the two drivers."""
    d = race[(race.year == year) & race.drv.isin(own)]
    day = d.assign(left=d.y - d.drv.map(lambda c: own[c][0])).groupby(["team", "race"]).left.mean()
    usual, out = (DAY**2 + REST**2 / 2 + SUITS**2 / 2), {}
    for team, v in day.groupby(level=0):
        known = CAR**2 / (CAR**2 + usual / len(v))  # pulled towards the middle car while there are few races
        two = [(own[c][2] - own[c][1]) / 3.92 for c in d[d.team == team].drv.unique()]
        out[team] = (known * float(v.mean()), float(np.sqrt((1 - known) * CAR**2 + (known * np.mean(two)) ** 2 / min(2, len(two)))))
    middle = float(np.median([v for v, _ in out.values()]))
    return {t: (v - middle, v - middle - 1.96 * s, v - middle + 1.96 * s) for t, (v, s) in out.items()}


def line_of(team: str) -> str:
    """One team through its changes of name."""
    return SAME.get(team, team)


def links(d: pd.DataFrame) -> dict:
    """What tells drivers and cars apart: pairs of teammates in the same race, and drivers who raced for more than one team."""
    pairs = {(r, *p) for (r, _), q in d.groupby(["race", "car"]) for p in itertools.combinations(sorted(q.drv), 2)}
    teams = d.assign(line=d.team.map(line_of)).groupby("drv").line.nunique()
    return dict(pairs=len({p[1:] for p in pairs}), changed=int((teams > 1).sum()), drivers=len(teams), races=int(d.race.nunique()))


def gaps(d: pd.DataFrame) -> pd.DataFrame:
    """The gap between two teammates in every race: below zero, the first one was quicker."""
    out = [(q.race.iloc[0], q.year.iloc[0], q.event.iloc[0], q.date.iloc[0], q.team.iloc[0], *p, q.set_index("drv").y[p[0]] - q.set_index("drv").y[p[1]])
           for _, q in d.groupby(["race", "car"]) for p in itertools.combinations(sorted(q.drv), 2)]
    return pd.DataFrame(out, columns=["race", "year", "event", "date", "team", "a", "b", "gap"])


def new_pairs(d: pd.DataFrame, years, leave: tuple = ()) -> pd.DataFrame:
    """The check: two known drivers become teammates. Their gap that season against the difference of their parts, learned only from races before their first one together."""
    g = gaps(d)
    rows = []
    for (a, b), date in g.groupby(["a", "b"]).date.min().items():
        year, before = int(date[:4]), d[d.date < date]
        q = g[(g.a == a) & (g.b == b) & (g.year == year) & ~g.race.isin(leave)]
        known = [before[before.drv == x].race.nunique() for x in (a, b)]
        if year not in years:
            continue
        ok = min(known) >= KNOWN and len(q) >= SHARED
        row = dict(a=a, b=b, year=year, team=g[(g.a == a) & (g.b == b)].team.iloc[0], races=len(q), known=known, ok=ok)
        if ok:
            f = parts(before)["driver"]
            row |= dict(real=q.gap.mean(), says=f[a] - f[b], old=last_gap(g, a, date) - last_gap(g, b, date))
        rows.append(row)
    return pd.DataFrame(rows, columns=["a", "b", "year", "team", "races", "known", "ok", "real", "says", "old"])


def last_gap(g: pd.DataFrame, who: str, date: str) -> float:
    h = g[(g.date < date) & ((g.a == who) | (g.b == who))]
    if h.empty:
        return 0.0
    h = h[h.year == h.year.max()]
    return float(np.where(h.a == who, h.gap, -h.gap).mean())
