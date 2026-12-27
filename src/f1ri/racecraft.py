"""Racecraft: places won and lost at the start, by overtaking and by defending. Counts of what happened, never a judgement about a driver."""

import re

import numpy as np
import pandas as pd

HELD = 1.0  # seconds behind at the start of a lap: the car ahead had to defend on it


def grid(text: str, cars) -> dict[int, int]:
    """The FIA's starting grid: place to car number. Cars that start from the pit lane are not on it."""
    text = re.sub(r"\d:\d\d\.\d{3}", "", re.split(r"NOTES|\bNote", text)[0])
    out: dict[int, int] = {}
    for a, b in re.findall(r"(?<![\d.:])(\d{1,2})\s+(\d{1,2})\s+(?=[A-ZÀ-Ý][\w'’.-]*\s)", re.sub(r"[#*|_]", " ", text)):
        place, car = int(a), int(b)
        if 1 <= place <= max(20, len(cars)) and car in cars and place not in out and car not in out.values():
            out[place] = car
    return out


def starts(grid: dict[str, int], after_lap_1: list[str]) -> dict[str, dict]:
    """Places won on lap 1 among the cars that were on the grid and finished the lap, so that nobody gains one because another car stopped, or because a place on the grid was empty.

    `grid` has the FIA's own grid number of each car, also behind an empty place.
    """
    left = [c for c in sorted(grid, key=grid.get) if c in after_lap_1]
    now = [c for c in after_lap_1 if c in left]
    return {c: dict(grid=grid[c], after=after_lap_1.index(c) + 1, won=left.index(c) - now.index(c)) for c in left}


def passes_of(swaps: pd.DataFrame) -> pd.DataFrame:
    """Only real overtakes, each with where it left the two cars."""
    return swaps[swaps.why == "pass"].reset_index(drop=True)


COUNTED = ("pass", "car failing")


def counted_as_overtakes(swaps: pd.DataFrame) -> pd.DataFrame:
    """What the page counts since round 2: every change of order without a pit stop, except under a yellow flag or between teammates who moved over. Leaving out failing cars too was no better."""
    return swaps[swaps.why.isin(COUNTED)].reset_index(drop=True)


def defending(chances: pd.DataFrame, code: str) -> dict:
    """Laps on which a car began less than a second behind this driver, and on how many of them the driver was still ahead at the line."""
    q = chances[(chances.front == code) & (chances.why.isin(("", "pass")))]
    return dict(laps=len(q), held=int((~q.passed).sum()))


def attacking(chances: pd.DataFrame, code: str) -> dict:
    q = chances[(chances.back == code) & (chances.why.isin(("", "pass")))]
    return dict(laps=len(q), passed=int(q.passed.sum()))


def agree(labels: list[dict], swaps: dict) -> list[dict]:
    """What the feature says about each labelled event. `swaps` maps a race to its changes of order."""
    out = []
    for e in labels:
        s = swaps[e["race"]]
        q = s[(s.lap == e["lap"]) & (s.by == e["back"]) & (s.on == e["front"])]
        why = q.why.iloc[0] if len(q) else "kept the order"
        out.append(e | dict(feature="overtake" if why == "pass" else "no overtake", why=why, same=("overtake" if why == "pass" else "no overtake") == e["label"]))
    return out


def order_after(d: pd.DataFrame, lap: int) -> list[str]:
    q = d[(d.lap == lap) & d.finished & d.sesT.notna()]
    return q.sort_values("sesT").drv.tolist()


def rate(part: np.ndarray, whole: np.ndarray, prior: float, hold: float) -> np.ndarray:
    """A share, pulled towards a usual one as if there were `hold` cases more."""
    return (np.asarray(part, float) + hold * prior) / (np.asarray(whole, float) + hold)
