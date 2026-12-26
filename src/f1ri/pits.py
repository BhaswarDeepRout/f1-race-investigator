"""Time in the pit lane by team. The source has no stationary time, so nothing here is a crew's stop time."""

import re

import numpy as np
import pandas as pd

from . import text as t

WAIT = 10  # seconds: a teammate who came in less than this earlier may have been in the way
REPAIR = 10  # seconds over the middle stop of the race: more than tyres were changed
ENOUGH = 5  # stops of a race before there is a middle one to compare with
HOLD = 16  # a team's middle stop is pulled towards the field as if there were this many ordinary stops more; chosen on 2022 and 2023
QUICK = -2.5  # seconds under the middle: too quick for a change of tyres, for example a drive-through penalty; no stop of 2022 and 2023 was below -1.9
PENALTY = re.compile(r"\b(?:\d+ SECOND (?:TIME|STOP/GO)|DRIVE THROUGH) PENALTY FOR CAR (\d+) ")
DONE = re.compile(r"PENALTY (?:NOT )?SERVED")


def penalties(rcm: pd.DataFrame, session: pd.DataFrame) -> dict:
    """(car number) -> session seconds at which race control announced a time penalty. `session` maps the race to the UTC time of second 0."""
    out = {}
    for r in rcm.itertuples():
        m = PENALTY.search(str(r.msg).upper())
        if m and not DONE.search(str(r.msg).upper()):
            out.setdefault(m[1], []).append((r.time - session).total_seconds())
    return out


def normal(stops: pd.DataFrame, given: dict) -> pd.DataFrame:
    """Marks why a stop is not a normal one: a penalty served, a wait behind a teammate, a repair, or no real stop at all. `given` is what `penalties` returns."""
    d = stops.sort_values("pit_in").copy()
    why = pd.Series("", index=d.index)
    for number, times in given.items():  # a time penalty is served at the next stop, before the tyres are changed
        mine = d[d.dNum.astype(str) == number]
        for at in times:
            later = mine[mine.pit_in > at - 5]
            if len(later):
                why[later.index[0]] = "penalty"
    before = d.pit_in - d.groupby("team").pit_in.shift()
    other = d.drv != d.groupby("team").drv.shift()
    why[(why == "") & (before < WAIT) & other] = "behind a teammate"
    usual = d.seconds[(why == "") & d.seconds.notna()]
    middle = float(usual.median()) if len(usual) >= ENOUGH else np.nan
    why[(why == "") & (d.seconds - middle > REPAIR)] = "repair or other delay"
    why[(why == "") & (d.seconds - middle < QUICK)] = "too quick for new tyres"
    why[(why == "") & d.seconds.isna()] = "no time"
    usual = d.seconds[why == ""]
    middle = float(usual.median()) if len(usual) >= ENOUGH else np.nan
    return d.assign(why_not=why, middle=middle, over=(d.seconds - middle).where(why == ""))


def race_stops(year: int, event: str, stops: pd.DataFrame, laps: pd.DataFrame, rcm: pd.DataFrame, zero: dict) -> pd.DataFrame:
    """The tyre stops of one race with `over`, the seconds in the pit lane above the middle stop of that race."""
    p = stops[(stops.year == year) & (stops.event == event) & (stops.session == "Race") & (stops.kind == "stop")]
    numbers = laps[(laps.year == year) & (laps.event == event) & (laps.session == "Race")].drop_duplicates("drv").set_index("drv").dNum
    given = penalties(rcm[(rcm.year == year) & (rcm.key == event) & (rcm.session == "Race")], zero[year, event]) if (year, event) in zero else {}
    return normal(p.assign(dNum=p.drv.map(numbers)), given)


def with_keys(rcm: pd.DataFrame) -> pd.DataFrame:
    keys = {(y, e): t.event_key(y, e) for y, e in rcm[["year", "event"]].drop_duplicates().itertuples(index=False)}
    return rcm.assign(key=[keys[k] for k in zip(rcm.year, rcm.event)])


def pulled(over, hold: float = HOLD) -> float:
    """A team's middle stop, pulled towards the field's middle stop, which is zero. The fewer stops, the stronger the pull."""
    v = np.asarray(over, float)
    return float(np.median(v) * len(v) / (len(v) + hold)) if len(v) else 0.0
