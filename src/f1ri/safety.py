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
    """Who ended a lap, in the order of the times at the line, with the official place beside it."""
    q = d[(d.lap == lap) & d.finished & d.sesT.notna()].sort_values("sesT", kind="stable")
    return pd.DataFrame(dict(drv=q.drv.to_numpy(), at=q.sesT.to_numpy(float), official=q.pos.to_numpy(float)))


def luck(d: pd.DataFrame, p: dict) -> list[dict]:
    """For every car that ended the lap before and the last lap of the period: places among these cars, the gap to the first of them, and when it stopped."""
    a, b = crossing(d, p["before"]), crossing(d, p["last"])
    both = set(a.drv) & set(b.drv)
    a, b = (q[q.drv.isin(both)].reset_index(drop=True) for q in (a, b))
    rows = []
    for i, r in a.iterrows():
        k = int(b.index[b.drv == r.drv][0])
        stops = d[(d.drv == r.drv) & d.in_lap].lap
        inside = stops[(stops >= p["first"]) & (stops <= p["last"])]
        ago = p["before"] - stops[stops <= p["before"]]
        rows.append(dict(drv=r.drv, before=i + 1, after=k + 1, places=i - k, gap_before=float(r["at"] - a["at"][0]), gap_after=float(b["at"][k] - b["at"][0]), stopped=len(inside) > 0,
                         just_before=bool(len(ago) and ago.min() < JUST and not len(inside))))
    return rows


def official(d: pd.DataFrame, p: dict) -> tuple[int, int]:
    """How many places before and after agree with the official ones, and how many there are."""
    same = every = 0
    for lap in (p["before"], p["last"]):
        q = crossing(d, lap)
        q = q[q.official.notna()]
        same += int((q.official.rank(method="first").to_numpy() == range(1, len(q) + 1)).sum())
        every += len(q)
    return same, every


def usual_stops(d: pd.DataFrame) -> list[int]:
    """Places that each stop on a clear track cost: from the lap before the pits to the end of the lap out of them, among the cars that ended both."""
    flag, out = d[d.finished].groupby("lap").flag.agg(lambda s: s.mode().iloc[0]), []
    order = {int(n): crossing(d, int(n)).drv.tolist() for n in flag.index}
    for r in d[d.in_lap].itertuples():
        n = int(r.lap)
        if n < 3 or n + 1 not in order or any(flag.get(k) != "clear" for k in (n - 1, n, n + 1)):
            continue
        both = set(order[n - 1]) & set(order[n + 1])
        if r.drv in both:
            a, b = ([c for c in order[k] if c in both] for k in (n - 1, n + 1))
            out.append(a.index(r.drv) - b.index(r.drv))
    return out
