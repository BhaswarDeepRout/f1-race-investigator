"""Tyre wear by driver. Fuel burnt off hides tyre wear, so the effect of the lap number comes from the other drivers of the race, never from the driver being looked at."""

import numpy as np
import pandas as pd

from . import pace as P

DRY = ("SOFT", "MEDIUM", "HARD")
STINT = 6  # clean laps a stint needs
SPAN = 5  # laps of tyre age it must cover


def is_dry(race: pd.DataFrame) -> bool:
    """Nobody used a wet-weather tyre. In a wet or drying race the track changes faster than the tyres, and wear cannot be told apart."""
    return not race.compound.isin(["INTERMEDIATE", "WET"]).any()


def stint_slopes(race: pd.DataFrame) -> pd.DataFrame:
    """For every long enough stint: how much faster or slower than the field's line for that tyre the driver's laps rose, in seconds for 10 laps of age.

    The race is fitted again without each driver, so their own laps tell nothing about the fuel, the track or the field's wear.
    """
    rows, every = [], P.with_traffic(race)
    for c in sorted(race.drv.unique()):
        f = P.fit(race[race.drv != c])
        if f is None:
            continue
        d = every[(every.drv == c) & every.clean & every.compound.isin(f["tyres"]) & every.life.notna() & (every.lap <= f["laps"])]
        if d.empty:
            continue
        p = P.parts(d, f["laps"], f["tyres"])
        own = d.time.to_numpy(float) - sum(p[k] @ f["b"][k] for k in ("lap", "traffic"))  # tyres are still in it
        left = own - p["tyre"] @ f["b"]["tyre"]
        n = len(f["tyres"])
        field = dict(zip(f["tyres"], f["b"]["tyre"][n:]))
        for (stint, kind), q in d.assign(own=own, left=left).groupby(["stint", "compound"]):
            q = q[(q.left - q.left.median()).abs() <= P.SPIKE * 1.4826 * (q.left - q.left.median()).abs().median() + 0.2]
            if len(q) < STINT or np.ptp(q.life) < SPAN:
                continue
            x = q.life.to_numpy(float) / 10
            x = x - x.mean()
            slope = float(x @ q.left / (x @ x))
            miss = q.left - q.left.mean() - slope * x
            error = float(np.sqrt((miss @ miss) / max(len(q) - 2, 1) / (x @ x)))
            rows.append(dict(drv=c, team=q.team.iloc[0], stint=int(stint), kind=kind, laps=len(q), first=int(q.life.min()), last=int(q.life.max()), start=int(q.lap.min()),
                             slope=slope, error=error, field=float(field[kind]),
                             level=float(q.own.mean() - field[kind] * q.life.mean() / 10)))
    return pd.DataFrame(rows)


def together(slope, error, real: float) -> tuple[float, float]:
    """One value for a driver from several stints, pulled towards the field (zero), and its spread. `real` is how much drivers truly differ, in the same unit."""
    s, w = np.asarray(slope, float), 1 / (np.asarray(error, float) ** 2 + NOISE**2)
    total = w.sum() + 1 / real**2 if real > 0 else np.inf
    return float((w @ s) / total), float(np.sqrt(1 / total))


NOISE = 0.3  # seconds for 10 laps: how much one stint of the same driver differs from the next beyond its own error; chosen on 2022 and 2023
REAL = 0.05  # seconds for 10 laps: how much drivers differ; chosen on 2022 and 2023
