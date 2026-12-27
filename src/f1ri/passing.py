"""One definition of a clear road and of a pass, for racecraft, overtake chance, following another car and the race simulation.

A pass: on a lap with a clear track, a car that began the lap behind another one on the same lap crosses the line in front of it. Both finish the lap, and neither was in the pits on it.
A clear road: the car ahead began the lap more than 2 seconds earlier.
"""

import numpy as np
import pandas as pd

from .laps import CLEAR

CLOSE = 1.0  # seconds: from here the car behind has a chance to pass
FAILING = 5.0  # seconds: a car that loses this much on one lap against its own pace had a spin, damage or a fault
LET_BY = 1.0  # seconds: a teammate who loses this much on the lap of the pass may have been asked to move over
LAST = 2  # laps: a car that retires this soon after was failing


def clear_road(ahead_s) -> np.ndarray:
    return np.asarray(ahead_s, float) > CLEAR


def on_lap(d: pd.DataFrame, lap: int) -> list:
    """All cars that began this lap, in the order in which they began it."""
    return list(d[(d.lap == lap) & d.lST.notna()].sort_values("lST", kind="stable").itertuples())


def raced(a) -> bool:
    """The car drove the whole lap on the track, with a lap time."""
    return not a.in_lap and not a.out_lap and bool(a.finished) and bool(np.isfinite(a.time))


def passed(front, back) -> bool:
    return back.sesT < front.sesT


def followers(d: pd.DataFrame, states: list[str], close: float = CLOSE):
    """Every lap on a clear track that a car began less than `close` seconds behind the next one: (lap, front, back)."""
    for m in range(2, int(d.lap.max()) + 1):
        if states[m - 1] != "g":
            continue
        q = on_lap(d, m)
        for a, c in zip(q, q[1:]):
            if c.lST - a.lST < close and raced(a) and raced(c):
                yield m, a, c


def swaps(d: pd.DataFrame, states: list[str], lost) -> pd.DataFrame:
    """Every pair of cars whose order at the line changed on a lap, and why. Only "pass" is an overtake.

    `lost(row)` gives the seconds a car lost on a lap against its own clear lap, or None when it is not known.
    """
    end, rows, last = d.groupby("drv").lap.max(), [], int(d.lap.max())
    flag = d.sesT[d.finished & (d.lap == last)].min()  # when the winner took the flag: a lapped car whose last lap ended after it finished the race
    finished = set(d.drv[d.finished & (d.sesT >= flag)])
    for m in range(2, last + 1):
        q = [a for a in on_lap(d, m) if bool(a.finished) and np.isfinite(a.sesT)]
        for i, a in enumerate(q):
            for c in q[i + 1 :]:
                if not passed(a, c):
                    continue
                late = lost(a)
                if a.in_lap or a.out_lap or c.in_lap or c.out_lap:
                    why = "pit stop"
                elif states[m - 1] != "g":
                    why = "flag"
                elif a.drv not in finished and end[a.drv] < min(last, m + LAST) or late is not None and late >= FAILING:
                    why = "car failing"
                elif a.team == c.team and late is not None and late >= LET_BY:
                    why = "teammate moved over"
                else:
                    why = "pass"
                rows.append(dict(lap=m, by=c.drv, on=a.drv, why=why, gap=float(c.lST - a.lST), after=float(a.sesT - c.sesT), lost=late))
    return pd.DataFrame(rows, columns=["lap", "by", "on", "why", "gap", "after", "lost"])
