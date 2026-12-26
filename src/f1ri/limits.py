"""Lap times deleted for leaving the track: from race control messages, and from the FIA's own lists to check them."""

import re

import pandas as pd

DELETED = re.compile(r"CAR (\d+) \(([A-Z]{3})\) (?:TIME ([\d:.]+)|LAP) DELETED - TRACK LIMITS AT TURN (\d+)(?: LAP (\d+))?")
BACK = re.compile(r"CAR (\d+) \(([A-Z]{3})\) TIME ([\d:.]+) (?:DELETED.*)?WILL BE REINSTATED")
TIME = re.compile(r"\b\d:\d\d\.\d{3}\b")
SESSION = re.compile(r"^Session (.+?)\s*$", re.M)


def seconds(s) -> float | None:
    m = re.fullmatch(r"(?:(\d+):)?(\d+\.\d+)", str(s or "").strip())
    return round(int(m[1] or 0) * 60 + float(m[2]), 3) if m else None


def from_messages(rcm: pd.DataFrame) -> pd.DataFrame:
    """One row for each lap that race control deleted and did not give back. The same lap named twice counts once."""
    rows, back = [], set()
    for r in rcm.itertuples():
        m = str(r.msg).upper()
        if b := BACK.search(m):
            back.add((r.year, r.event, r.session, int(b[1]), seconds(b[3])))
        elif d := DELETED.search(m):
            rows.append(dict(year=r.year, event=r.event, session=r.session, car=int(d[1]), code=d[2], time=seconds(d[3]), turn=int(d[4]), lap=int(d[5]) if d[5] else None, at=r.time))
    d = pd.DataFrame(rows)
    keep = [(r.year, r.event, r.session, r.car, r.time) not in back or r.time is None for r in d.itertuples()]
    d = d[keep]
    named = d[d.time.notna()].drop_duplicates(["year", "event", "session", "car", "time"])
    return pd.concat([named, d[d.time.isna()]]).sort_values(["year", "at"], kind="stable").reset_index(drop=True)


def from_list(text: str) -> tuple[str | None, list[tuple[int, float]]]:
    """Session and (car, lap time) of every row in one of the FIA's lists. A cell can hold two times, when the next lap was deleted as well."""
    rows, car = [], None
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if "Car" in cells:
            car = cells.index("Car")
        elif car is not None and car < len(cells) and re.fullmatch(r"\d{1,2}", cells[car]):
            rows += [(int(cells[car]), seconds(x)) for x in TIME.findall(" ".join(cells[car + 1 :]))]
    m = SESSION.search(text)
    return (m[1].strip() if m else None), rows


NAMES = {"Free Practice 1": "Practice 1", "Free Practice 2": "Practice 2", "Free Practice 3": "Practice 3", "P1": "Practice 1", "P2": "Practice 2", "P3": "Practice 3"}


def against_lists(mine: pd.DataFrame, lists: list[tuple[int, str, str, list]]) -> pd.DataFrame:
    """For each session with a list: how many laps are in it, how many of them race control also gave, and how many only race control gave. Lists of one session are put together."""
    whole: dict = {}
    for y, key, session, rows in lists:
        whole.setdefault((y, key, session), set()).update(rows)
    own = {k: set(zip(q.car, q.time)) for k, q in mine[mine.time.notna()].groupby(["year", "key", "session"])}
    out = []
    for (y, key, session), rows in sorted(whole.items()):
        me = own.get((y, key, session), set())
        out.append(dict(year=y, key=key, session=session, listed=len(rows), both=len(rows & me), only_listed=sorted(rows - me), only_messages=sorted(me - rows)))
    return pd.DataFrame(out)
