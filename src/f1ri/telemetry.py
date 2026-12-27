"""Telemetry of the two cars in a note, cut off at the moment the note was sent."""

import json

import numpy as np
import pandas as pd

from . import gitstore as g
from . import text as t

BACK_MIN = 30  # how far before the note to look, in minutes
CACHE = g.DATA / "pairs"
FIELDS = ["x", "y", "speed", "throttle", "brake"]
# The only columns read from the lap files. `del`, `delR`, `iacc`, `pb` and `status` can change after the lap, so they are never loaded.
LAP_COLUMNS = ["drv", "lap", "lST", "sesT", "compound", "life", "pos", "pin", "pout"]
# The only incident columns that the finder and the features may see. None of them holds an outcome or anything sent after the note.
NOTE_COLUMNS = ["id", "year", "event", "session", "noted", "note_time", "lap", "turns", "cars", "n_cars", "offence", "note", "note_has_outcome"]


def two_car_notes() -> pd.DataFrame:
    df = pd.read_parquet(g.DATA / "tables" / "incidents.parquet", columns=NOTE_COLUMNS)
    df = df[df.noted & ~df.note_has_outcome & (df.n_cars == 2) & df.session.isin(["Race", "Sprint"]) & df.year.between(2022, g.LAST)]
    df["drivers"] = [[c for _, c in sorted((int(n), c) for n, c in t.CAR.findall(s))] for s in df.note]
    return df.reset_index(drop=True)


def num(v) -> np.ndarray:
    return pd.to_numeric(pd.Series(v), errors="coerce").to_numpy(float)


def read_json(repo: str, tree: dict, paths: list[str]) -> dict:
    return {p: json.loads(b) for p, b in g.read_many(repo, {p: tree[p] for p in paths if p in tree})}


def lap_table(raw: dict) -> pd.DataFrame:
    """Laps with start and end in session seconds. A missing start is the end of the lap before."""
    d = pd.DataFrame({c: raw[c] for c in LAP_COLUMNS})
    for c in ("lap", "lST", "sesT", "life", "pos", "pin", "pout"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.sort_values(["drv", "lap"]).reset_index(drop=True)
    d["lST"] = d.lST.fillna(d.groupby("drv").sesT.shift())
    return d


def laps_needed(laps: pd.DataFrame, driver: str, note_s: float) -> pd.DataFrame:
    """Laps of one driver that overlap the search window before the note."""
    d = laps[(laps.drv == driver) & (laps.lST < note_s)]
    end = d.sesT.fillna(np.inf)
    return d[end > note_s - 60 * BACK_MIN]
