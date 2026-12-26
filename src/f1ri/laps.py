"""Every lap of one race with its telemetry worked out once, for all features that compare laps."""

import json

import numpy as np
import pandas as pd

from . import circuit as C
from . import gitstore as g
from . import replay as R
from . import text as t

GRID = np.arange(R.SAMPLES) / (R.SAMPLES - 1)


CLEAR = 2.0  # seconds to the car ahead when a lap began: with more than this the road is clear


def with_traffic(race: pd.DataFrame) -> pd.DataFrame:
    """Every lap of a race with the seconds to the car ahead on the road, whatever lap that car was on, when the lap began."""
    d = race[race.lST.notna()].sort_values("lST", kind="stable").copy()
    d["ahead_s"] = d.lST.diff().fillna(np.inf)
    return d


def of_race(table: pd.DataFrame, race: dict) -> pd.DataFrame:
    return table[(table.year == race["year"]) & (table.event == t.event_key(race["year"], race["event"])) & (table.session == "Race")]


def race_laps(race: dict, only_clean: bool = False) -> dict:
    """(driver, lap) -> what is needed to compare that lap: time, readings, place on the lap at each reading, and the share that is missing."""
    laps = of_race(pd.read_parquet(g.DATA / "shared" / "laps.parquet"), race)
    laps = laps[laps.finished & laps.time.notna() & (laps.lap > 1)]
    laps = laps[laps.clean] if only_clean else laps
    line = np.load(g.DATA / "circuits" / f"{race['id']}.npy")
    official = json.loads((g.ROOT / "web" / "public" / "data" / "circuits" / f"{race['id']}.json").read_text(encoding="utf-8"))["length"]
    data = pd.read_parquet(g.DATA / "races" / f"{race['id']}.parquet")
    data = data[data.x.notna() & data.y.notna()]
    data["share"] = C.project(line, data[["x", "y"]].to_numpy(float) / 10)[0]
    by_lap, out = dict(tuple(data.groupby(["drv", "lap"]))), {}
    for r in laps.itertuples():
        d = by_lap.get((r.drv, r.lap))
        if d is None or len(d) < 100:
            continue
        when = d.t.to_numpy(float)
        metres = np.maximum.accumulate(R.progress(d.share.to_numpy(), 1, 0, when, r.time)) * official
        v, real = R.read_speed(d, metres)
        if real.sum() < 50:
            continue
        out[r.drv, int(r.lap)] = dict(row=r, t=when, time=float(r.time), raw=d, metres=metres, speed=v, real=real, missing=R.missing_share(when, real, r.time))
    return out


def sector_ends(laps: dict, most: int = 150) -> list[float]:
    """Where the sectors end on this circuit: the middle place at which the fastest clean laps reached their official sector times."""
    rows = sorted((x for x in laps.values() if x["row"].clean and x["row"].s1 > 0 and x["row"].s2 > 0), key=lambda x: x["time"])[:most]
    at = [np.interp([x["row"].s1, x["row"].s1 + x["row"].s2], x["t"], R.lap_places(x["t"], x["speed"], x["time"])) for x in rows]
    return [round(float(v), 4) for v in np.median(at, axis=0)]


def places_of(x: dict, speed: np.ndarray, sectors: list[float] | None) -> np.ndarray:
    """Place on the lap at each reading, shifted to the official sector times when `sectors` is given."""
    p, r = R.lap_places(x["t"], speed, x["time"]), x["row"]
    return R.pin(p, x["t"], [r.s1, r.s1 + r.s2], sectors) if sectors and r.s1 > 0 and r.s2 > 0 else p


def again(x: dict, real: np.ndarray, sectors: list[float] | None) -> np.ndarray:
    """Time at each of the evenly spaced places when only the readings marked in `real` are known."""
    d, at = x["raw"], np.flatnonzero(real)
    v = x["speed"].copy()
    for a, b in zip(np.r_[0, at], np.r_[at, len(v) - 1]):
        if b - a > 1 and not real[a + 1 : b].any() and x["real"][a + 1 : b].any():
            v[a : b + 1] = np.interp(x["t"][a : b + 1], x["t"][at], d.speed.to_numpy(float)[at])
    v = R.rebuild(x["t"], v, real, x["metres"], R.whole(d[["x", "y"]].to_numpy(float)).all(axis=1))
    return times(places_of(x, v, sectors), x["t"], x["time"])


def times(places: np.ndarray, when: np.ndarray, lap_time: float) -> np.ndarray:
    keep = np.r_[True, np.diff(places) > 0]
    return np.interp(GRID, places[keep], np.minimum(when[keep], lap_time))


STOP, START = 300, 200  # km/h per second between two neighbouring points of a trace; a car can do neither, so such a lap holds a stray reading


def stray(speed: np.ndarray, when: np.ndarray) -> np.ndarray:
    """Laps with a change of speed that no car can make."""
    a = np.diff(speed, axis=-1) / np.maximum(np.diff(when, axis=-1), 1e-3)
    return ((a < -STOP) | (a > START)).any(axis=-1)


class Race:
    """Traces of one race beside its lap table. `table` has one row a lap in the order of `speed`, `time` and `hole`, with `usable` for laps that can be compared."""

    def __init__(self, race: dict):
        z = np.load(g.DATA / "shared" / "traces" / f"{race['id']}.npz")
        self.speed, self.time, self.hole, self.sectors = z["speed"], z["time"], z["hole"], z["sectors"].tolist()
        laps = with_traffic(of_race(pd.read_parquet(g.DATA / "shared" / "laps.parquet"), race)).set_index(["drv", "lap"])
        self.table = laps.loc[list(zip(z["driver"], z["lap"]))].reset_index()
        self.table["missing"], self.table["stray"] = z["missing"], stray(self.speed, self.time)
        self.table["clear"] = self.table.ahead_s > CLEAR
        self.table["usable"] = (self.table.missing <= R.LIMIT) & ~self.table.stray
        circuit = json.loads((g.ROOT / "web" / "public" / "data" / "circuits" / f"{race['id']}.json").read_text(encoding="utf-8"))
        self.id, self.year, self.length, self.corners = race["id"], race["year"], circuit["length"], circuit["corners"]


def races(name: str) -> list[dict]:
    """The races in the app ("replay_races") or the ones used only for checks ("check_races")."""
    d = json.loads((g.ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
    return d["races"] if isinstance(d, dict) else d


def blocks(order: np.ndarray, size: int, rng) -> np.ndarray:
    """Indices of a resample of whole blocks of neighbouring rows."""
    n = len(order)
    parts = [order[i : i + size] for i in range(0, n, size)]
    return np.concatenate([parts[i] for i in rng.integers(len(parts), size=len(parts))])
