"""What a team's pace will be at the next race, from the races before it only. Round 2 of track fit and of development race: the second one is the same forecast without the circuit.

A forecast is a level plus, if wanted, what the circuit changes and a part of the trend carried on. Pace is in percent of the lap time against the middle team, below zero is quicker.
"""

import itertools

import numpy as np
import pandas as pd

from .places import known_as
from .reliability import SAME
from .season import LEARN, Circuits, effect, recent

ALWAYS = 1e6  # races until an older one counts half: no difference between them


def seen_there(level: pd.DataFrame) -> pd.DataFrame:
    """How much each race departed from the team's average of that season. The same team under another name counts as one."""
    d = level.assign(line=level.team.map(lambda t: SAME.get(t, t)))
    return d.assign(away=d.v - d.groupby(["year", "line"]).v.transform("mean"))


def moving(v: np.ndarray, u: np.ndarray, half: float, quali: float = 0) -> float:
    """A team's level after these races (`v`) and qualifyings (`u`): the newest count most, and qualifying counts for a share of it once there are enough of them."""
    w = recent(len(v), half)
    base = float((v * w).sum() / w.sum())
    if quali and len(u) >= LEARN:
        w = recent(len(u), half)
        base = (1 - quali) * base + quali * float((u * w).sum() / w.sum())
    return base


def of_race(level: pd.DataFrame, quali: pd.DataFrame, circuits: Circuits, old: pd.DataFrame, year: int, event: str, date: str, settings: list[dict]) -> pd.DataFrame:
    """One row a team and setting. `old` comes from `seen_there` and is read for earlier seasons only."""
    d, q, there, out = level[(level.year == year) & (level.date < date)], quali[(quali.year == year) & (quali.date < date)], circuits.before(date, event), []
    past = old[(old.event == known_as(year, event)) & (old.year < year)].groupby("line").away.agg(["sum", "size"])
    for team, m in d.groupby("team"):
        x = [circuits.of(year, e) for e in m.event]
        keep = [i for i, k in enumerate(x) if k is not None]
        if len(keep) < LEARN:
            continue
        v, x = m.v.to_numpy(float)[keep], np.array([x[i] for i in keep])
        u = q.v[q.team == team].to_numpy(float)
        total, n = past.loc[SAME.get(team, team)] if SAME.get(team, team) in past.index else (0.0, 0)
        for i, s in enumerate(settings):
            w = recent(len(v), s["half"])
            base = moving(v, u, s["half"], s.get("quali", 0))
            if s.get("carry"):
                t = np.arange(len(v)) - (len(v) - 1)
                mid = (w * t).sum() / w.sum()
                slope = (w * (t - mid) * v).sum() / ((w * (t - mid) ** 2).sum() + s["calm"])
                base += s["carry"] * slope * (1 - mid)
            suits = 0.0
            if s.get("pull") and there is not None:
                _, by, middle = effect(x, v, w, s["pull"])
                suits += float((there - middle) @ by)
            if s.get("hold"):
                suits += float(total / (n + s["hold"]))
            out.append(dict(team=team, setting=i, forecast=base + suits, suits=suits, average=float(v.mean()), last=float(v[-1]), races=len(v)))
    return pd.DataFrame(out)


def all_races(level: pd.DataFrame, quali: pd.DataFrame, circuits: Circuits, years, settings: list[dict]) -> pd.DataFrame:
    """Every forecast of these seasons with what then happened (`v`)."""
    old, out = seen_there(level), []
    for r in level[level.year.isin(years)].drop_duplicates(["year", "event"]).itertuples():
        f = of_race(level, quali, circuits, old, r.year, r.event, r.date, settings)
        if len(f):
            out.append(f.merge(level[(level.year == r.year) & (level.event == r.event)][["team", "v"]], on="team").assign(year=r.year, event=r.event))
    return pd.concat(out, ignore_index=True)


def misses(d: pd.DataFrame, col: str = "forecast") -> pd.DataFrame:
    """The mean miss of each race (rows) and setting (columns)."""
    return (d[col] - d.v).abs().groupby([d.year, d.event, d.setting]).mean().unstack()


def grid(**ways) -> list[dict]:
    return [dict(zip(ways, x)) for x in itertools.product(*ways.values())]


def leave_one_out(miss: pd.DataFrame) -> tuple[int, pd.Series]:
    """The setting with the smallest miss over all seasons, and each race's miss with the setting chosen without its season."""
    years = miss.index.get_level_values("year")
    own = pd.concat([miss.loc[years == y, miss[years != y].mean().idxmin()] for y in years.unique()])
    return int(miss.mean().idxmin()), own
