"""Overtake chance and turning points: two logistic regressions that learn only from earlier seasons and read only what was known at that moment."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.linear_model import LogisticRegression

from .passing import on_lap, passed, raced
from .places import known_as
from .racecraft import rate

BINS = (0.0, 0.3, 0.5, 0.7, 0.85, 1.0)  # seconds behind when the lap began
SHARED = 20  # laps: how strongly a circuit's own rate is pulled towards the usual one
SOFT = {"SOFT": 2, "MEDIUM": 1, "HARD": 0}
MOST = 1.0  # seconds a lap: a larger difference in pace comes from too few laps, and counts as this much. Chosen on 2021 to 2023
SWING = 0.2  # a chance that moved by at least this much on one lap is a swing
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
    return np.clip(by_gap[b] * pd.Series([known_as(*k) for k in zip(now.year, now.event)]).map(more).fillna(1.0).to_numpy(float), 1e-3, 0.97)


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
    pace = pace.fillna(g.pace.transform("median") - g.pace.transform("min")).fillna(0).clip(0, MOST).to_numpy(float)
    owed = d.must_stop.to_numpy(float) * STOP_S * (left > 0)
    end = d.gap.to_numpy(float) + owed + left * pace * 0.5  # half of today's difference in pace, because it rarely lasts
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


def sharper(p: pd.Series, by: list, power: float) -> pd.Series:
    """All chances of a lap to one power, shared to 100% again. Above 1 the favourite gets more, below 1 less."""
    e = p.clip(1e-9) ** power
    return e / e.groupby(by).transform("sum")


def power_of(old: pd.DataFrame) -> float:
    """The power that would have fitted earlier seasons best, every race counted alike. `old` has the chances `p` that were given without knowing the season."""
    won, by = old.won.astype(bool), [old.year, old.event, old.lap]

    def loss(x):
        return -np.log(sharper(old.p, by, float(np.exp(x)))[won]).groupby([old.year[won], old.event[won]]).mean().mean()

    return float(np.exp(minimize_scalar(loss, bounds=(-1, 1), method="bounded").x))


def facts(laps: pd.DataFrame, order: dict, state: pd.Series, n: int, code: str) -> list[dict]:
    """What the timing data shows on lap n that has to do with this car or the lead, from laps up to n only. Whether a car retired later is not known yet, so nothing is called an overtake."""
    q, front, was, now = laps[laps.lap == n], order[n - 1][:3], order[n - 1][0], order[n][0]
    pits = set(q.drv[q.in_lap])
    out = [dict(what="stop", who=c) for c in dict.fromkeys([code, *front]) if c in pits]
    out += [dict(what="out", who=c) for c in front if c not in order[n]]
    cars = [a for a in on_lap(laps, n) if raced(a)] if state[n] in "gy" else []
    out += [dict(what="ahead", who=c.drv, on=a.drv) for i, a in enumerate(cars) for c in cars[i + 1 :] if passed(a, c) and (code in (a.drv, c.drv) or c.drv == now)]
    if now != was:
        # The lead often changes one lap late: the leader is still first at the line in the pit lane, and only then falls back.
        ahead, before = order[n - 1][: order[n - 1].index(now)] if now in order[n - 1] else order[n - 1][:3], laps[laps.lap == n - 1]
        out += [dict(what="stopped before", who=c) for c in ahead if c in set(before.drv[before.in_lap]) and c not in order[n][:1]]
        out.append(dict(what="lead", who=now))
    if state[n] != state[n - 1]:
        out.append(dict(what="state", to=state[n], was=state[n - 1]))
    return out


def story(d: pd.DataFrame, laps: pd.DataFrame, swing: float) -> dict:
    """Everything the turning points page shows for each lap. `d` has the chances `p` of one race. Entry n comes from laps up to n only."""
    p, total = d.pivot(index="lap", columns="drv", values="p"), int(d.lap.max())
    order = {n: q.sort_values("place").drv.tolist() for n, q in d.groupby("lap")}
    state, points, took = d.groupby("lap").state.first(), [], laps.sesT - laps.lST
    for n in range(2, total + 1):
        a, b = p.loc[n - 1], p.loc[n].fillna(0)
        points += [dict(lap=n, code=c, before=float(a[c]), after=float(b[c]), facts=facts(laps, order, state, n, c)) for c in p.columns if a[c] == a[c] and abs(b[c] - a[c]) >= swing]
    return dict(chance={c: [None if v != v else float(v) for v in p[c]] for c in p.columns}, order=[order[n][:6] for n in range(1, total + 1)],
                gaps=[d[d.lap == n].sort_values("place").gap.head(6).tolist() for n in range(1, total + 1)], states="".join(state), points=points,
                lap_times=[float(took[(laps.lap <= n) & laps.finished].median()) for n in range(1, total + 1)])


BACK = 2  # laps


def turning_points(p: pd.DataFrame, swing: float) -> tuple[list[tuple], list[tuple]]:
    """Which swings are turning points, and which are not. This list is made after the race, so unlike everything else on the page it may look at later laps.

    `p` has one row a lap and one column a car. A swing is left out when at least half of it is undone within two laps. The way back is left out with it,
    unless it ends a whole swing away from where the car had been.
    """
    v = {c: p[c].to_numpy(float) for c in p.columns}
    kept, undone = [], []
    for c, x in v.items():
        out = {}
        for i in range(1, len(x)):
            a, b = x[i - 1], np.nan_to_num(x[i])
            if not a == a or abs(b - a) < swing:
                continue
            later = np.nan_to_num(x[i + 1 : i + 1 + BACK])
            home = [x[j - 1] for j in range(max(1, i - BACK), i) if j in out and (out[j] > 0) != (b > a)]
            if any((b - k) / (b - a) >= 0.5 for k in later) or any(abs(b - h) < swing for h in home):
                out[i] = b - a
                undone.append((int(p.index[i]), c))
            else:
                kept.append((int(p.index[i]), c))
    return sorted(kept), sorted(undone)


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
