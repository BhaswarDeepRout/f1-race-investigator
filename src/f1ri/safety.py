"""Safety car luck: places and time that cars gained or lost while the race was slowed down. Luck means only that, not a judgement about anyone."""

import pandas as pd

SLOW = ("safety car", "virtual safety car", "red flag")
JUST = 5  # laps: a stop this soon before counts as just before


def periods(d: pd.DataFrame) -> list[dict]:
    """Laps in a row on which most cars met a safety car, a virtual safety car or a red flag. `before` is the last lap ahead of it."""
    flag = d[d.finished].groupby("lap").flag.agg(lambda s: s.mode().iloc[0])
    out, now = [], None
    for lap, f in flag.items():
        if f in SLOW:
            if now is None:
                now = dict(first=int(lap), last=int(lap), kinds=[])
                out.append(now)
            now["last"] = int(lap)
            if f not in now["kinds"]:
                now["kinds"].append(f)
        else:
            now = None
    return [p | dict(before=p["first"] - 1) for p in out if p["first"] > 2 and p["last"] < int(flag.index.max())]


def crossing(d: pd.DataFrame, lap: int) -> pd.DataFrame:
    """Who ended a lap, in the order of the times at the line."""
    q = d[(d.lap == lap) & d.finished & d.sesT.notna()].sort_values("sesT", kind="stable")
    return pd.DataFrame(dict(drv=q.drv.to_numpy(), at=q.sesT.to_numpy(float)))


def during(stops: pd.DataFrame, p: dict, kind: str = "stop") -> pd.DataFrame:
    """Tyre changes of one kind in a period. A "stop" costs time in the pit lane, a change under a red flag costs none."""
    return stops[stops.changed & (stops.kind == kind) & stops.lap.between(p["first"], p["last"])]


def end_of(d: pd.DataFrame, p: dict, stops: pd.DataFrame) -> int:
    """The lap after which places are compared. A stop on the last lap of a period costs its places one lap later, so then the lap out of the pits belongs to it."""
    return p["last"] + int(p["last"] in set(during(stops, p).lap))


def luck(d: pd.DataFrame, p: dict, stops: pd.DataFrame) -> list[dict]:
    """For every car that ended the lap before the period and its end: places among these cars, the gap to the first of them, and what it did with its tyres."""
    a, b = crossing(d, p["before"]), crossing(d, end_of(d, p, stops))
    both = set(a.drv) & set(b.drv)
    a, b = (q[q.drv.isin(both)].reset_index(drop=True) for q in (a, b))
    paid, free = during(stops, p), during(stops, p, "red flag")
    # Just before the free change when there is one, otherwise just before the period.
    red = int(free.lap.min()) if len(free) else p["first"]
    early = set(stops[stops.changed & (stops.kind == "stop") & stops.lap.between(red - JUST, red - 1)].drv)
    rows = []
    for i, r in a.iterrows():
        k = int(b.index[b.drv == r.drv][0])
        rows.append(dict(drv=r.drv, before=i + 1, after=k + 1, places=i - k, gap_before=float(r["at"] - a["at"][0]), gap_after=float(b["at"][k] - b["at"][0]), stopped=r.drv in set(paid.drv),
                         on_last_lap=r.drv in set(paid.drv[paid.lap == p["last"]]), free=r.drv in set(free.drv), just_before=r.drv in early))
    return rows


def published(d: pd.DataFrame, lap: int, places: pd.DataFrame) -> tuple[int, int]:
    """How many cars ended a lap in the place that Jolpica published, and how many there are. `places` has drv, lap and place, and comes from another source than our times."""
    ours, theirs = crossing(d, lap).drv.tolist(), places[places.lap == lap].sort_values("place").drv.tolist()
    ours, theirs = [c for c in ours if c in theirs], [c for c in theirs if c in ours]
    return sum(a == b for a, b in zip(ours, theirs)), len(ours)


def cost(d: pd.DataFrame, drv: str, lap: int) -> int | None:
    """Places that a stop at the end of `lap` cost: from the lap before it to the end of the lap out of the pits, among the cars that ended both. The same everywhere."""
    a, b = crossing(d, lap - 1).drv.tolist(), crossing(d, lap + 1).drv.tolist()
    if drv not in a or drv not in b:
        return None
    return [c for c in a if c in b].index(drv) - [c for c in b if c in a].index(drv)


def costs(d: pd.DataFrame, stops: pd.DataFrame, found: list[dict]) -> tuple[list[int], list[int]]:
    """What each stop cost: those made in one of the periods, and those on a clear track (three laps in a row without a flag)."""
    flag = d[d.finished].groupby("lap").flag.agg(lambda s: s.mode().iloc[0])
    under, clear = [], []
    for r in stops[stops.changed & (stops.kind == "stop") & (stops.lap >= 3)].itertuples():
        n = int(r.lap)
        to = under if any(p["first"] <= n <= p["last"] for p in found) else clear if all(flag.get(k) == "clear" for k in (n - 1, n, n + 1)) else None
        v = cost(d, r.drv, n) if to is not None else None
        if v is not None:
            to.append(v)
    return under, clear
