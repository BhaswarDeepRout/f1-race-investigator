"""How teams change from race to race: track fit, upgrade tracker, development race, set-up guess and reliability. One figure a team and race, because laps of one race are not independent.

Where the numbers come from:
- race pace: lap times of the race, through true race pace (tyres, fuel and traffic taken out), as the average of a team's cars in percent of the lap time, against the middle team
- qualifying pace, speed trap: the FIA's documents of qualifying. Sector times: the official timing feed of qualifying. None of these is used by a feature, only by checks
- speeds: telemetry of clean race laps on a clear road
- circuits: the usual speed and throttle of a race on it, always an earlier one when something is predicted
"""

import numpy as np
import pandas as pd

TRAITS = ("full", "slow", "fast")  # shares of the lap time at full throttle, in slow and in fast corners
LEARN = 3  # races of a season before anything is said about the next one
LEAST = 4  # races on each side of a change in pace
SURE = 0.04  # how often a change may be reported when the races are in random order. The limit is 5%; a little less leaves room for the error of the measurement
HALF, PULL = 4.0, 30.0  # races until an older one counts half; how strongly a circuit's effect on a team is pulled towards none. Chosen on 2019 to 2023


def against(d: pd.DataFrame, col: str, how: str = "mean") -> pd.DataFrame:
    """One figure a team and race, minus that of the middle team."""
    t = d.groupby(["year", "date", "event", "team"])[col].agg(how).reset_index(name="v")
    t["v"] -= t.groupby(["year", "event"]).v.transform("median")
    return t.sort_values(["date", "team"]).reset_index(drop=True)


def race_level(pace: pd.DataFrame) -> pd.DataFrame:
    """Race pace of every team against the middle one, in percent. Below zero is quicker. Only dry races, because rain shuffles the order."""
    wet = pace.groupby(["year", "event"]).wet.transform("any")
    return against(pace[~wet], "pace")


def qualifying_level(times: pd.DataFrame) -> pd.DataFrame:
    """Qualifying pace of every team's quicker car against the middle team, in percent. The track gets faster from part to part, so each part is compared with itself."""
    out = []
    for _, d in times.assign(pct=100 * np.log(times.time)).groupby(["year", "event"]):
        car = d.groupby("drv").pct.mean()
        for _ in range(30):
            part = (d.pct - d.drv.map(car)).groupby(d.part).median()
            car = (d.pct - d.part.map(part)).groupby(d.drv).mean()
        out.append(d.drop_duplicates("drv")[["year", "date", "event", "team", "drv"]].assign(pct=lambda x, c=car: x.drv.map(c)))
    return against(pd.concat(out), "pct", "min")


# --- Circuits -----------------------------------------------------------------------------------------------------------------------

class Circuits:
    """What each circuit asks for, in units of the usual spread between circuits of 2018 to 2023."""

    def __init__(self, circuits: pd.DataFrame):
        c = circuits.sort_values("date")
        old = c[c.year <= 2023][list(TRAITS)]
        self.rows = c[["year", "date", "event"]].assign(**{k: (c[k] - old[k].mean()) / old[k].std() for k in TRAITS})

    def of(self, year: int, event: str) -> np.ndarray | None:
        """As driven in that race."""
        q = self.rows[(self.rows.year == year) & (self.rows.event == event)]
        return q[list(TRAITS)].iloc[0].to_numpy(float) if len(q) else None

    def before(self, date: str, event: str) -> np.ndarray | None:
        """From the latest race there before this date. None for a circuit that is new."""
        q = self.rows[(self.rows.event == event) & (self.rows.date < date)]
        return q[list(TRAITS)].iloc[-1].to_numpy(float) if len(q) else None


def effect(x: np.ndarray, v: np.ndarray, w: np.ndarray, pull: float = PULL) -> tuple[float, np.ndarray, np.ndarray]:
    """A team's level, what each trait of a circuit changes, and the average circuit: least squares with a pull towards "circuits change nothing"."""
    middle = (w[:, None] * x).sum(0) / w.sum()
    X = np.column_stack([np.ones(len(v)), x - middle])
    b = np.linalg.solve(X.T @ (w[:, None] * X) + np.diag([0] + [pull] * x.shape[1]), X.T @ (w * v))
    return float(b[0]), b[1:], middle


def recent(n: int, half: float = HALF) -> np.ndarray:
    return 0.5 ** ((n - 1 - np.arange(n)) / half)


def forecast(level: pd.DataFrame, circuits: Circuits, year: int, event: str, date: str, half: float = HALF, pull: float = PULL) -> pd.DataFrame:
    """Every team's pace at one race, from the season's races before it. `last` and `average` are the baselines, `recent` is the same model without the circuit."""
    d, there, out = level[(level.year == year) & (level.date < date)], circuits.before(date, event), []
    for team, m in d.groupby("team"):
        x = [circuits.of(year, e) for e in m.event]
        keep = [i for i, q in enumerate(x) if q is not None]
        if len(keep) < LEARN:
            continue
        v, x = m.v.to_numpy(float)[keep], np.array([x[i] for i in keep])
        w = recent(len(v), half)
        base, slope, middle = effect(x, v, w, pull)
        suits = float((there - middle) @ slope) if there is not None else 0.0
        out.append(dict(team=team, fit=base + suits, suits=suits, recent=float((v * w).sum() / w.sum()), average=float(v.mean()), last=float(v[-1]), races=len(v)))
    return pd.DataFrame(out)


def without_circuit(season: pd.DataFrame, circuits: Circuits, pull: float = PULL) -> pd.DataFrame:
    """One season's levels with the kind of circuit taken out, team by team."""
    out = []
    for _, m in season.sort_values("date").groupby("team"):
        x = [circuits.of(y, e) for y, e in zip(m.year, m.event)]
        m = m[[q is not None for q in x]]
        x = np.array([q for q in x if q is not None])
        if len(m) >= 2:
            _, slope, middle = effect(x, m.v.to_numpy(float), np.ones(len(m)), pull)
            out.append(m.assign(raw=m.v, v=m.v.to_numpy(float) - (x - middle) @ slope))
    return pd.concat(out, ignore_index=True)


# --- Changes over a season ----------------------------------------------------------------------------------------------------------

def step(v: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For every row (one order of the races): the clearest step, the number of races before it, and its size. Below zero is quicker afterwards."""
    n = v.shape[1]
    k = np.arange(LEAST, n - LEAST + 1)
    s = np.cumsum(v, 1)
    size = (s[:, -1:] - s[:, k - 1]) / (n - k) - s[:, k - 1] / k
    clear = np.abs(size) / (v.std(1, ddof=1)[:, None] * np.sqrt(1 / k + 1 / (n - k)) + 1e-12)
    i = clear.argmax(1)
    row = np.arange(len(v))
    return clear[row, i], k[i], size[row, i]


def trend(v: np.ndarray) -> np.ndarray:
    """Change from the first to the last race along a straight line, for every row."""
    x = np.linspace(-0.5, 0.5, v.shape[1])
    return v @ x / (x @ x)


def orders(n: int, rounds: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.array([rng.permutation(n) for _ in range(rounds)])


def chance_of(v: np.ndarray, kind: str, rounds: int = 2000, seed: int = 0) -> float:
    """How often the same races in random order show a step, or a trend, at least as clear."""
    mixed = v[orders(len(v), rounds, seed)]
    if kind == "step":
        real, other = step(v[None])[0][0], step(mixed)[0]
    else:
        real, other = abs(trend(v[None])[0]), np.abs(trend(mixed))
    return float((1 + (other >= real - 1e-9).sum()) / (1 + rounds))


def enough(n: int) -> bool:
    return n >= 3 * LEAST


# --- Set-up guess -------------------------------------------------------------------------------------------------------------------

CLEAR_LAPS = 4  # laps on a clear road that a team needs in a race


def leaning(telemetry: pd.DataFrame) -> pd.DataFrame:
    """For every team and race: speed on the straights, and in slow and fast corners, against the middle team, and the guess made from them.

    The guess is the speed on the straights minus the speed in corners, both in units of the usual spread between teams. Above zero leans to straight-line speed.
    """
    d = telemetry[~telemetry.wet & telemetry.clear]
    d = d[d.groupby(["year", "event", "team"]).lap.transform("size") >= CLEAR_LAPS]
    t = d.groupby(["year", "date", "event", "team"])[["straight", "slow", "fast"]].mean()
    t = (t - t.groupby(["year", "event"]).transform("median")).reset_index()
    t["laps"] = d.groupby(["year", "date", "event", "team"]).size().to_numpy()
    t["corner"] = t[["slow", "fast"]].mean(axis=1)  # a circuit without one of the two kinds uses the other
    return t[t.corner.notna() & t.straight.notna()].reset_index(drop=True)


def guess(t: pd.DataFrame, spread: tuple[float, float]) -> pd.Series:
    return t.straight / spread[0] - t.corner / spread[1]


def usual_before(t: pd.DataFrame, col: str) -> pd.Series:
    """A team's average of the same season before each race, from `LEARN` races on."""
    q = t.sort_values("date")
    g = q.groupby(["year", "team"])[col]
    return (g.transform(lambda s: s.shift().expanding(LEARN).mean())).reindex(t.index)
