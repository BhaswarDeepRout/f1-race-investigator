"""Driver progress, and pressure and rain: one figure for each race, always against a teammate or the driver's own other laps. It describes results, never a person."""

from itertools import permutations

import numpy as np
import pandas as pd

from . import pace as P
from .laps import with_traffic
from .similar import WET

USED = 10  # laps in true race pace that both teammates need
RACES = 5  # races before a season or a driver gets a figure
RAINY = 3  # the same for rain, which is rare
CLOSE = 1.0  # seconds: a car this close behind when the lap began
LAST = 10  # laps before the end
SUCH, OTHER, TOGETHER = 3, 5, 5  # laps of the kind that is looked at, other laps, and shared laps in rain
HOLD = 10  # a driver's own change is pulled towards the field's as if there were this many average races more
KINDS = ("behind", "last", "rain")
ROUNDS = 4000


def race_rows(race: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """For one race: every driver's pace against each teammate, and every driver's change with a car behind, in the last laps, and the rain difference to the teammate."""
    d = with_traffic(race)
    d["behind_s"] = (d.lST.shift(-1) - d.lST).fillna(np.inf)
    behind, team = d.set_index(["drv", "lap"]).behind_s, race.groupby("drv").team.first()
    mates = {c: [o for o in team.index if o != c and team[o] == team[c]] for c in team.index}
    f, end, pace, change = P.fit(race), int(race.lap.max()), [], []
    if f is not None:
        s, middle = P.steps(f), float(f["d"].time.median())
        used = f["d"].groupby("drv").size()
        pace = [dict(drv=c, mate=o, team=team[c], gap_s=float(s.pace[c] - s.pace[o]), gap=float(100 * (s.pace[c] - s.pace[o]) / middle), laps=int(min(used[c], used[o])))
                for c in s.index for o in mates[c] if o in s.index and min(used[c], used[o]) >= USED]
        q = f["d"].assign(left=f["d"].time.to_numpy(float) - P.expect(f["b"], f["who"], f["p"]))
        q["behind"] = [behind.get((c, n), np.inf) < CLOSE for c, n in zip(q.drv, q.lap)]
        q["last"] = q.lap > end - LAST
        for c, v in q.groupby("drv"):
            for k in ("behind", "last"):
                such, other = v.left[v[k]], v.left[~v[k]]
                if len(such) >= SUCH and len(other) >= OTHER:
                    change.append(dict(drv=c, team=team[c], kind=k, change=float(such.mean() - other.mean()), laps=len(such)))
    wet = race[race.clean & race.compound.isin(WET)].set_index(["drv", "lap"]).time
    for c in team.index:
        for o in mates[c]:
            if c in wet.index.get_level_values(0) and o in wet.index.get_level_values(0):
                gap = (wet[c] - wet[o]).dropna()
                if len(gap) >= TOGETHER:
                    change.append(dict(drv=c, mate=o, team=team[c], kind="rain", change=float(gap.mean()), laps=len(gap)))
    return pace, change


def rain_against_dry(change: pd.DataFrame, pace: pd.DataFrame) -> pd.DataFrame:
    """The difference to a teammate in the rain, minus the usual one to the same teammate in the season's other races."""
    dry = pace[~pace.wet].groupby(["year", "drv", "mate"]).gap_s.agg(["mean", "size"])
    out = change.copy()
    for r in change[change.kind == "rain"].itertuples():
        k = (r.year, r.drv, r.mate)
        out.at[r.Index, "change"] = r.change - dry["mean"][k] if k in dry.index and dry["size"][k] >= RAINY else np.nan
    return out[out.change.notna()].reset_index(drop=True)


def spread(v, rounds: int = ROUNDS, middle=np.mean, seed: int = 0) -> tuple[float, float, float]:
    """The middle or average of one figure for each race, with its 95% range from drawing whole races again."""
    v = np.asarray(v, float)
    s = middle(v[np.random.default_rng(seed).integers(0, len(v), (rounds, len(v)))], axis=1)
    return float(middle(v)), float(np.quantile(s, 0.025)), float(np.quantile(s, 0.975))


def seasons(pace: pd.DataFrame, least: int = RACES) -> pd.DataFrame:
    """One figure a driver and season: the middle of the races, in percent of the lap time. Minus is faster than the teammate."""
    rows = []
    for (c, y), q in pace.groupby(["drv", "year"]):
        one = q.groupby("event").gap.mean()  # a race counts once, also with two different teammates
        if len(one) >= least:
            rows.append(dict(drv=c, year=y, races=len(one), mates=sorted(q.mate.unique()), **dict(zip(("gap", "low", "high"), spread(one, middle=np.median)))))
    return pd.DataFrame(rows)


def line(years, gaps, to: float) -> float:
    """Where a straight line through earlier seasons leads."""
    b, a = np.polyfit(np.asarray(years, float) - to, gaps, 1)
    return float(a)


def ahead(s: pd.DataFrame, years: tuple[int, ...], least: int = 3) -> pd.DataFrame:
    """How far three guesses for a season miss: the line through the earlier seasons, the same seasons in every other order, and their average."""
    rows = []
    for r in s[s.year.isin(years)].itertuples():
        old = s[(s.drv == r.drv) & (s.year < r.year)].sort_values("year")
        if len(old) < least:
            continue
        g, y = old.gap.to_numpy(), old.year.to_numpy()
        other = [line(y, g[list(p)], r.year) for p in permutations(range(len(g))) if list(p) != sorted(p)]
        rows.append(dict(drv=r.drv, year=int(r.year), seasons=len(old), real=r.gap, order=abs(line(y, g, r.year) - r.gap),
                         shuffled=float(np.mean(np.abs(np.array(other) - r.gap))), average=abs(g.mean() - r.gap)))
    return pd.DataFrame(rows)


def expected_change(old: pd.DataFrame, drv: str, hold: int = HOLD) -> tuple[float, float]:
    """The field's average change in earlier seasons, each race once, and the driver's own, pulled towards it."""
    field = float(old.groupby(["year", "event"]).change.mean().mean()) if len(old) else 0.0
    mine = old.change[old.drv == drv]
    return field, float((mine.sum() + hold * field) / (len(mine) + hold))
