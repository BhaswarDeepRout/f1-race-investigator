"""What the race simulation needs from one race: what really happened to every car, and what could be known about pace, tyres and stops at the end of each lap."""

import numpy as np
import pandas as pd

from . import pace as P
from . import wear as W
from .laps import CLEAR

SHORT = {"SOFT": "S", "MEDIUM": "M", "HARD": "H", "INTERMEDIATE": "I", "WET": "W"}
LEAST = 60  # clean laps of all cars together before pace can be judged
HOLD = 6.0  # how strongly tyres and traffic are pulled towards earlier seasons while a race is young; chosen on 2022 and 2023
STOPPED = 1.6  # a lap this much longer than usual, close to a red flag, holds part of the stop
SLOW = 1.04  # a lap this much longer than usual for most cars was not a normal one, whatever flag was shown


def lap_states(race: pd.DataFrame, total: int) -> list[str]:
    """What most cars met on each lap: g clear, y yellow or another slow lap, v virtual safety car, s safety car, r a lap with part of the red flag stop or of the way back to the grid."""
    names = {"clear": "g", "yellow": "y", "virtual safety car": "v", "safety car": "s", "red flag": "s"}
    d = race[race.finished].assign(took=lambda x: x.sesT - x.lST)
    usual = d.took[d.clean].median()
    red = {int(n) for n, q in d.groupby("lap") if (q.flag == "red flag").mean() >= 0.3}
    out = []
    for n in range(1, total + 1):
        q = d[d.lap == n]
        state = names[q.flag.mode().iloc[0]] if len(q) else "g"
        took = q.took.median()
        if n > 1 and red & {n - 2, n - 1, n, n + 1} and took > STOPPED * usual:
            state = "r"
        elif state == "g" and n > 1 and took > SLOW * usual and (~q.in_lap & ~q.out_lap).mean() > 0.5:
            state = "y"
        out.append(state)
    return out


def prior_of(tyres: list[str], usual: dict) -> np.ndarray:
    """Earlier seasons in the order of the regression: kinds of tyre, their wear for 10 laps, traffic."""
    return np.array([usual["base"].get(k, 0.0) for k in tyres] + [usual["wear"].get(k, 0.0) for k in tyres] + usual["near"])


def judge(race: pd.DataFrame, upto: int | None, usual: dict) -> dict | None:
    """Pace of every car, tyres and traffic, from laps up to `upto` only, or from the whole race."""
    d = race if upto is None else race[race.lap <= upto]
    d = P.with_traffic(d)
    laps = int(d.lap.max())
    d = d[d.clean & d.compound.notna()]
    if len(d) < LEAST or d.drv.nunique() < 5:
        return None
    middle = d.time.groupby(d.drv).transform("median")
    d = d[(d.time - middle).abs() < 4]
    tyres, drivers = sorted(d.compound.unique()), sorted(d.drv.unique())
    who = d.drv.map({c: i for i, c in enumerate(drivers)}).to_numpy()
    p = P.parts(d, laps, tyres)
    b = P.solve(d.time.to_numpy(float), who, len(drivers), p, P.SETTINGS["smooth"], HOLD if upto is not None else P.SETTINGS["hold"], prior_of(tyres, usual))
    n = len(tyres)
    miss = d.time.to_numpy(float) - P.expect(b, who, p)
    kinds = {SHORT[k]: [float(b["tyre"][i]), float(b["tyre"][n + i])] for i, k in enumerate(tyres)}
    if upto is not None:  # a kind nobody has used yet: earlier seasons, against the kinds in use
        shift = float(np.mean([b["tyre"][i] - usual["base"].get(k, 0.0) for i, k in enumerate(tyres)]))
        for k in W.DRY:
            if W.is_dry(race) and SHORT[k] not in kinds:
                kinds[SHORT[k]] = [usual["base"][k] + shift, usual["wear"][k]]
    return dict(pace={c: float(v) for c, v in zip(drivers, b["driver"])}, lap=[float(v) for v in b["lap"]], kinds=kinds, near=[float(v) for v in b["traffic"]], miss=float(np.sqrt(np.mean(miss**2))))


def expected(e: dict, code: str, lap: int, kind: str, age: float) -> float | None:
    """Lap time on a clear road."""
    if code not in e["pace"] or kind not in e["kinds"]:
        return None
    base, wear = e["kinds"][kind]
    return e["pace"][code] + e["lap"][min(lap, len(e["lap"])) - 1] + base + wear * age / 10


def slowed(race: pd.DataFrame, e: dict, lap: int) -> float:
    """How much slower than expected a lap was for everyone, for example behind the virtual safety car. Cars in the pits are not counted.

    Cars that began the lap less than 2 seconds behind another one are left out when enough others remain: a queue is not the track being slow. `race` needs `ahead_s`.
    """
    q = race[(race.lap == lap) & race.finished & ~race.in_lap & ~race.out_lap & race.time.notna()]
    out = [(r.time - x, r.ahead_s) for r in q.itertuples() if (x := expected(e, r.drv, lap, SHORT.get(r.compound, "?"), r.life if np.isfinite(r.life) else 1)) is not None]
    free = [late for late, ahead in out if ahead > CLEAR]
    use = free if len(free) >= 3 else [late for late, _ in out]
    return float(np.median(use)) if len(use) >= 3 else 0.0


def stop_costs(race: pd.DataFrame, stops: pd.DataFrame, e: dict, states: list[str]) -> pd.DataFrame:
    """Seconds lost by each normal stop on a clear track, on the lap into the pits and on the lap out of them."""
    t = race.set_index(["drv", "lap"])
    rows = []
    for s in stops[stops.over.notna()].itertuples():
        n = int(s.lap)
        if (s.drv, n) not in t.index or (s.drv, n + 1) not in t.index or n < 2 or n >= len(states) or states[n - 1] not in "gy" or states[n] not in "gy":
            continue
        a, b = t.loc[(s.drv, n)], t.loc[(s.drv, n + 1)]
        x, y = (expected(e, s.drv, k, SHORT.get(r.compound, "?"), r.life if np.isfinite(r.life) else 1) for k, r in ((n, a), (n + 1, b)))
        if x is None or y is None or not np.isfinite(a.time) or not np.isfinite(b.time):
            continue
        rows.append(dict(drv=s.drv, lap=n, into=a.time - x, out=b.time - y, lane=float(s.seconds)))
    return pd.DataFrame(rows, columns=["drv", "lap", "into", "out", "lane"])
