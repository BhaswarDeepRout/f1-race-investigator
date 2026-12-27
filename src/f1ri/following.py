"""Following another car: how much time a car loses with another one close ahead, against the same car's laps on a clear road with the same tyres and tyre age."""

import numpy as np
import pandas as pd

from .passing import CLOSE, clear_road

SUCH, CLEAR_LAPS = 5, 5  # laps close behind, and on a clear road, that a car needs in a race
RACES = 5  # before a team gets a figure for a season
HOLD = 10  # races: how strongly a team's own figure is pulled towards the field's; the same as in "pressure and rain"
# One team under another name.
SAME = {"AlphaTauri": "RB", "Racing Bulls": "RB", "Alfa Romeo": "Sauber", "Alfa Romeo Racing": "Sauber", "Kick Sauber": "Sauber", "Audi": "Sauber", "Racing Point": "Aston Martin",
        "Renault": "Alpine"}


def kinds(ahead_s) -> np.ndarray:
    """close: less than 1 second behind, near: 1 to 2 seconds, clear: a clear road."""
    a = np.asarray(ahead_s, float)
    return np.where(clear_road(a), "clear", np.where(a < CLOSE, "close", "near"))


def by_race(rows: pd.DataFrame) -> pd.DataFrame:
    """One figure a team, race and distance: seconds a lap lost against the same cars' laps on a clear road, and how much of it the pace of the car ahead explains."""
    d = rows.assign(kind=kinds(rows.ahead_s))
    d["held"] = np.clip((d.front_time - d.free).astype(float), 0, None)  # a car stuck behind a slower one can at best do its lap time
    out = []
    for (y, e, team, drv), q in d.groupby(["year", "event", "team", "drv"]):
        free = q[q.kind == "clear"]
        if len(free) < CLEAR_LAPS:
            continue
        for k in ("close", "near"):
            v = q[q.kind == k]
            if len(v) >= SUCH:
                held = v.held.fillna(0).mean() - free.held.fillna(0).mean()
                out.append(dict(year=y, event=e, team=team, drv=drv, kind=k, lost=float(v.lost.mean() - free.lost.mean()), held=float(held), laps=len(v)))
    d = pd.DataFrame(out)
    g = d.groupby(["year", "event", "team", "kind"])
    return g.agg(lost=("lost", "mean"), held=("held", "mean"), laps=("laps", "sum"), cars=("drv", "size")).reset_index()


def expected(old: pd.DataFrame, team: str) -> tuple[float, float]:
    """The field's cost in earlier seasons, each race once, and the team's own, pulled towards it."""
    field = float(old.groupby(["year", "event"]).lost.mean().mean()) if len(old) else 0.0
    name = SAME.get(team, team)
    mine = old.lost[[SAME.get(t, t) == name for t in old.team]]
    return field, float((mine.sum() + HOLD * field) / (len(mine) + HOLD))
