"""Perfect lap: a driver's own best sectors of one session put together, from official sector times. A best case, not a lap that anyone drove."""

import json
import re

import numpy as np
import pandas as pd

from . import gitstore as g
from . import text as t

SECTORS = ("s1", "s2", "s3")
ROW = re.compile(r"^\|(?:\s*\d+\s*\|)?\s*(\d{1,2})\s*\|\s*[^|]*[A-Za-z][^|]*\|\s*(\d+:)?(\d+\.\d{3})\s*\|", re.M)


def official(text: str) -> list[dict[int, float]]:
    """The FIA's list of best sector times: car number to seconds, for each of the three sectors. Empty when the list cannot be read as three columns."""
    parts, now = [], None
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            if now is None:
                now = {}
                parts.append(now)
            now[int(m[1])] = round(60 * int((m[2] or "0:")[:-1]) + float(m[3]), 3)
        elif not line.startswith("|"):
            now = None
    return parts if len(parts) == 3 else []


def session_laps(year: int, session: str, events: list[str] | None = None) -> pd.DataFrame:
    """Lap and sector times of one session, from the small lap time files of the source."""
    tree = g.tree(str(year))
    paths = {p: b for p, b in tree.items() if p.endswith("/laptimes.json") and p.split("/")[1] == session and (events is None or t.event_key(year, p.split("/")[0]) in events)}
    if not paths:
        return pd.DataFrame()
    g.fetch(str(year), list(paths.values()))
    out = []
    for p, b in g.read_many(str(year), paths):
        d = pd.DataFrame(json.loads(b))[["lap", "time", *SECTORS, "compound", "drv", "dNum", "team", "del", "pin", "pout"]]
        out.append(d.assign(event=t.event_key(year, p.split("/")[0]), year=year))
    d = pd.concat(out, ignore_index=True)
    for c in ("lap", "time", *SECTORS, "dNum"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["in_lap"], d["out_lap"] = (pd.to_numeric(d[c], errors="coerce").notna() for c in ("pin", "pout"))
    return on_track(d.rename(columns={"del": "deleted"}))


def on_track(d: pd.DataFrame) -> pd.DataFrame:
    """Without sectors driven through the pit lane, which can be shorter than the track, as at Silverstone: the last one into the pits and the first one out of them."""
    d = d.copy()
    d.loc[d.in_lap.astype(bool), "s3"] = np.nan
    d.loc[d.out_lap.astype(bool), "s1"] = np.nan
    return d


def best(laps: pd.DataFrame) -> dict | None:
    """The best sector times of one driver in one session and the laps they come from, with the best lap that was really driven. None without a whole lap or a sector."""
    whole = laps[laps.time.notna()]
    if whole.empty or laps[list(SECTORS)].notna().sum().min() == 0:
        return None
    at = [laps[s].idxmin() for s in SECTORS]
    real = whole.loc[whole.time.idxmin()]
    parts = [float(laps.at[i, s]) for i, s in zip(at, SECTORS)]
    return dict(sectors=parts, laps=[int(laps.at[i, "lap"]) for i in at], perfect=float(np.round(sum(parts), 3)), real=float(real.time),
                real_lap=int(real.lap), real_sectors=[float(real[s]) for s in SECTORS])
