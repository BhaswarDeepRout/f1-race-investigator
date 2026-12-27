"""Which race is meant, and on which circuit it is held. A new season can bring a race that every source spells in its own way, and a name can move to another circuit.

Only the last season is looked at. In the seasons up to 2025 every source and every name of the last season meet as they are, so nothing changes there.
"""

from functools import lru_cache

import pandas as pd

from . import gitstore as g
from . import text as t

NEAR = 3  # days: a race weekend's documents and results are never further from the race than this, and two races are never closer than a week


@lru_cache
def races() -> pd.DataFrame:
    """The races of the timing feed: season, name, day and circuit. Tables from before this file have no circuit, then every name counts as staying where it was."""
    f = g.DATA / "tables" / "sessions.parquet"
    if not f.exists():
        return pd.DataFrame(columns=["year", "name", "day", "circuit", "circuit_name"])
    s = pd.read_parquet(f)
    s = s[s.session == "Race"]
    return pd.DataFrame(dict(year=s.year, name=[t.event_key(y, e) for y, e in zip(s.year, s.event)], day=pd.to_datetime(s.start_local.str[:10]),
                             circuit=s.get("circuit"), circuit_name=s.get("circuit_name"))).sort_values("day")


def named(year: int, date: str | None, name: str) -> str:
    """The timing feed's name for the race on this day. Without a race near it, the source's own name."""
    if year != g.LAST or not date:
        return name
    q = races()
    near = q[(q.year == year) & ((q.day - pd.Timestamp(date)).abs().dt.days <= NEAR)] if len(q) else q
    return near.name.iloc[0] if len(near) == 1 else name


@lru_cache
def known_as(year: int, event: str) -> str:
    """The name under which earlier seasons know this race's circuit. A name that moved to a circuit without a past gets a name without one."""
    q = races()
    now = q[(q.year == year) & (q.name == event)]
    if year != g.LAST or now.empty or pd.isna(now.circuit.iloc[0]):
        return event
    old = q[(q.year < year) & q.circuit.notna()]
    here = old[(old.circuit == now.circuit.iloc[0]) & (old.circuit_name == now.circuit_name.iloc[0])] if len(old) else old
    if here.empty and len(old):  # the same circuit under another spelling
        here = old[(old.name == event) & ((old.circuit == now.circuit.iloc[0]) | (old.circuit_name == now.circuit_name.iloc[0]))]
    if (here.name == event).any():
        return event
    if len(here):
        return here.name.iloc[-1]
    return f"{event} on a new circuit" if (old.name == event).any() else event
