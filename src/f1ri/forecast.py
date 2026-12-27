"""Tyre-wear forecast: how will the lap time move over the next laps on these tyres? Only what was known when the lap ended is used."""

import numpy as np
import pandas as pd

from . import pace as P
from .places import known_as

FIRST = 4  # clean laps of a stint before there is a forecast
FAR = 10  # laps ahead
KINDS = ["SOFT", "MEDIUM", "HARD"]
INPUTS = ["h", "h_soft", "h_medium", "h_hard", "h_wear_before", "h_fuel_before", "h_age", "h_slope", "h_field", "h_near", "off_line", "off_two"]


def history(fits: dict) -> pd.DataFrame:
    """Wear and fuel effect of each dry race that was run, from true race pace: seconds for one lap. `fits` maps (year, event) to a fit."""
    rows = []
    for (y, e), f in fits.items():
        n = len(f["tyres"])
        used = np.array([(f["d"].compound == k).sum() for k in f["tyres"]])
        lap = f["b"]["lap"]
        at = np.sort(f["d"].lap.unique()).astype(int) - 1
        rows.append(dict(year=y, event=e, wear=float(np.average(f["b"]["tyre"][n:], weights=used)) / 10, fuel=float(np.polyfit(at, lap[at], 1)[0])))
    return pd.DataFrame(rows)


def known_before(past: pd.DataFrame, year: int, event: str) -> tuple[float, float]:
    """Usual wear and fuel effect at this circuit from earlier seasons only, pulled halfway to the usual race."""
    old = past[past.year < year]
    here = old[old.event == known_as(year, event)]
    usual = old[["wear", "fuel"]].median()
    if here.empty:
        return float(usual.wear), float(usual.fuel)
    k = len(here) / (len(here) + 1)
    return tuple(float(k * here[c].mean() + (1 - k) * usual[c]) for c in ("wear", "fuel"))


def rows_of(race: pd.DataFrame, wear: float, fuel: float, future: bool = True) -> pd.DataFrame:
    """One row for each driver, lap and distance ahead. With `future`, `real` holds what the lap time then was, where that lap was clean."""
    d = P.with_traffic(race)
    d = d[d.clean & d.compound.isin(KINDS) & d.life.notna()].sort_values(["drv", "lap"])
    out = []
    times = d.pivot_table(index="lap", columns="drv", values="time")
    for (c, _), q in d.groupby(["drv", "stint"]):
        lap, t, age, near = q.lap.to_numpy(int), q.time.to_numpy(float), q.life.to_numpy(float), (q.ahead_s < P.NEAR[1]).to_numpy(float)
        later = dict(zip(lap, t))
        for i in range(FIRST - 1, len(q)):
            x, y = lap[: i + 1], t[: i + 1]
            last = y[-3:].mean()
            slope, at0 = np.polyfit(x, y, 1)
            # what the others gained or lost lately, on laps that both have
            others = times.loc[(times.index <= x[-1]) & (times.index > x[-1] - 8)].drop(columns=c, errors="ignore")
            move = others.diff().median(axis=1).dropna()
            field = float(np.clip(move.mean(), -0.3, 0.3)) if len(move) >= 3 else 0.0
            for h in range(1, FAR + 1):
                real = later.get(x[-1] + h) if future else None
                if future and real is None:
                    continue
                out.append(dict(drv=c, lap=int(x[-1]), h=h, kind=q.compound.iloc[0], age=age[i], last=last, line=at0 + slope * (x[-1] + h), real=real,
                                slope=float(np.clip(slope, -0.3, 0.3)) * min(1, len(x) / 10), field=field, near=near[i], wear_before=wear, fuel_before=fuel,
                                two=y[-1] - last))
    return pd.DataFrame(out)


def inputs(r: pd.DataFrame) -> np.ndarray:
    """Everything that should grow with the distance ahead is multiplied by it, so that a forecast starts from the last laps."""
    h = r.h.to_numpy(float)
    kind = [(r.kind == k).to_numpy(float) * h for k in KINDS]
    line = np.clip(r.line - r["last"] - r.slope * h, -1, 1)
    return np.stack([h, *kind, h * r.wear_before, h * r.fuel_before, h * r.age / 10, h * r.slope, h * r.field, h * r.near, line, r.two], 1)


def fit_simple(r: pd.DataFrame, hold: float = 300.0) -> dict:
    """Ridge regression of the change in lap time from the last three laps."""
    X, y = inputs(r), (r.real - r["last"]).to_numpy(float)
    keep = np.abs(y - np.median(y)) < 3
    X, y = X[keep], y[keep]
    wide = X.std(0) + 1e-9
    Z = X / wide
    b = np.linalg.solve(Z.T @ Z + hold * np.eye(Z.shape[1]), Z.T @ y)
    return dict(weights=(b / wide).tolist())


def guess_simple(m: dict, r: pd.DataFrame) -> np.ndarray:
    return r["last"].to_numpy(float) + inputs(r) @ np.array(m["weights"])
