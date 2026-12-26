"""Overtake chance and turning points: two logistic regressions that learn only from earlier seasons and read only what was known at that moment."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression

from .racecraft import rate

BINS = (0.0, 0.3, 0.5, 0.7, 0.85, 1.0)  # seconds behind when the lap began
SHARED = 20  # laps: how strongly a circuit's own rate is pulled towards the usual one
SOFT = {"SOFT": 2, "MEDIUM": 1, "HARD": 0}
STOP_S = 22.0  # seconds: about what a stop costs, for a car that still has to make one


def counted(d: pd.DataFrame) -> pd.DataFrame:
    """Laps that say something about passing: without a car that was failing or a teammate who moved over."""
    return d[d.why.isin(("", "pass"))].reset_index(drop=True)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def usual_rate(old: pd.DataFrame, now: pd.DataFrame) -> np.ndarray:
    """The baseline: how often such a lap ended with a pass in earlier seasons, by gap and circuit."""
    a, b = (np.digitize(d.gap, BINS[1:-1]) for d in (old, now))
    by_gap = np.array([rate(old.passed[a == k].sum(), (a == k).sum(), old.passed.mean(), SHARED) for k in range(len(BINS) - 1)])
    expected = pd.Series(by_gap[a]).groupby(old.event.to_numpy()).sum()
    seen = old.groupby("event").passed.sum()
    more = ((seen + SHARED * old.passed.mean()) / (expected + SHARED * old.passed.mean())).to_dict()  # a circuit's own factor, 1 when unknown
    return np.clip(by_gap[b] * now.event.map(more).fillna(1.0).to_numpy(float), 1e-3, 0.97)


def pass_inputs(d: pd.DataFrame, usual: np.ndarray) -> np.ndarray:
    known = d.edge.notna().to_numpy()
    soft = d.back_kind.map(SOFT).fillna(1).to_numpy() - d.front_kind.map(SOFT).fillna(1).to_numpy()
    return np.column_stack([logit(usual), np.where(known, np.clip(d.edge.fillna(0), -2, 3), 0), known, d.gap, np.clip((d.front_age - d.back_age).fillna(0), -30, 30) / 10, soft,
                            d.front_gap < 1, d.lap <= 3, d.back_kind.isin(("INTERMEDIATE", "WET"))]).astype(float)


class Passing:
    """Learned from seasons before `year` only."""

    names = ("usual rate", "pace known so far", "pace is known", "gap", "tyre age", "tyre kind", "car ahead is also held up", "first laps", "wet")

    def __init__(self, rows: pd.DataFrame, year: int):
        old = counted(rows[rows.year < year])
        inside = np.empty(len(old))
        for y in old.year.unique():  # the usual rate of a season comes from the other ones, so that it is as uncertain as it will be later
            here = (old.year == y).to_numpy()
            inside[here] = usual_rate(old[~here].reset_index(drop=True), old[here]) if (~here).any() else old.passed.mean()
        x = pass_inputs(old, inside)
        self.old, self.middle, self.scale = old, x.mean(0), x.std(0) + 1e-9
        self.model = LogisticRegression(C=1.0, max_iter=2000).fit((x - self.middle) / self.scale, old.passed)

    def usual(self, d: pd.DataFrame) -> np.ndarray:
        return usual_rate(self.old, d)

    def chance(self, d: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba((pass_inputs(d, self.usual(d)) - self.middle) / self.scale)[:, 1]

    def weights(self) -> dict:
        """The regression in the units of its inputs, for the website."""
        w = self.model.coef_[0] / self.scale
        return dict(w=w.tolist(), b=float(self.model.intercept_[0] - (w * self.middle).sum()))


# --- Turning points ---------------------------------------------------------------------------------------------------------------

def win_inputs(d: pd.DataFrame) -> np.ndarray:
    """One row a car that is still running when a lap ends. Only gaps, tyres, stops and pace up to that lap."""
    g = d.groupby(["year", "event", "lap"])
    left, share = d.left.to_numpy(float), (d.left / d.total).to_numpy(float)
    pace = d.pace - g.pace.transform("min")
    pace = pace.fillna(g.pace.transform("median") - g.pace.transform("min")).fillna(0).clip(0, 4).to_numpy(float)
    owed = d.must_stop.to_numpy(float) * STOP_S * (left > 0)
    end = d.gap.to_numpy(float) + owed + left * np.minimum(pace, 1.5) * 0.5  # half of today's difference in pace, because it rarely lasts
    end = end - pd.Series(end, index=d.index).groupby([d.year, d.event, d.lap]).transform("min").to_numpy()
    room, first = 3 + 0.5 * left, (d.place == 1).to_numpy(float)
    place = np.log(d.place.to_numpy(float))
    slow = d.state.isin(("s", "v", "r")).to_numpy(float)
    return np.column_stack([np.minimum(end / room, 12), np.minimum(d.gap.to_numpy(float) / room, 12), place, place * share, first, first * share, pace, pace * share, owed / STOP_S * (1 - share),
                            np.minimum(d.gap.to_numpy(float) / room, 12) * slow])


WIN_NAMES = ("likely gap at the flag", "gap now", "place", "place early on", "leads", "leads early on", "pace", "pace early on", "stop still owed late", "gap behind the safety car")


class Winning:
    """A logistic regression that shares 100% between all running cars on every lap. Learned from seasons before `year` only, every race counted alike."""

    def __init__(self, rows: pd.DataFrame, year: int, pull: float = 0.1):
        d = rows[rows.year < year]
        ran = d.groupby(["year", "event", "lap"]).won.transform("any")  # a lap that the later winner did not finish with the others says nothing
        d = d[ran].sort_values(["year", "event", "lap", "place"]).reset_index(drop=True)
        x = win_inputs(d)
        self.scale = x.std(0) + 1e-9
        x = x / self.scale
        start = np.flatnonzero(np.r_[True, np.diff(d.groupby(["year", "event", "lap"], sort=False).ngroup()) != 0])
        size, won = np.diff(np.r_[start, len(d)]), d.won.to_numpy(bool)
        weight = 1 / d.groupby(["year", "event"]).lap.transform("nunique").to_numpy()[start]

        def loss(w):
            z = x @ w
            top = np.maximum.reduceat(z, start)
            e = np.exp(z - np.repeat(top, size))
            total = np.add.reduceat(e, start)
            p = e / np.repeat(total, size)
            each = np.log(total) + top - z[won]
            return (weight * each).sum() + pull * (w**2).sum() / 2, x.T @ (np.repeat(weight, size) * (p - won)) + pull * w

        self.w = minimize(loss, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B").x / self.scale

    def chance(self, d: pd.DataFrame) -> np.ndarray:
        z = pd.Series(win_inputs(d) @ self.w, index=d.index)
        by = [d.year, d.event, d.lap]
        e = np.exp(z - z.groupby(by).transform("max"))
        return (e / e.groupby(by).transform("sum")).to_numpy()


def bands(p: np.ndarray, y: np.ndarray, edges=(0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0001)) -> list[dict]:
    """Said against happened."""
    out = []
    for a, b in zip(edges, edges[1:]):
        k = (p >= a) & (p < b)
        if k.any():
            out.append(dict(low=round(a, 2), high=round(min(b, 1), 2), cases=int(k.sum()), said=round(float(p[k].mean()), 3), happened=round(float(y[k].mean()), 3)))
    return out


def log_loss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -np.where(y, np.log(p), np.log(1 - p))
