"""Draw every circuit the website shows or that a check needs, from the position data of that weekend.

    python scripts/24_circuits.py          all of them
    python scripts/24_circuits.py rain     only the races with a rain switch point, added to the others
"""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import f1db as F
from f1ri import gitstore as g
from f1ri import places as W
from f1ri import replay as R
from f1ri import telemetry as tel
from f1ri import text as t
from f1ri.places import known_as

OUT = g.ROOT / "web" / "public" / "data"
KEEP = g.DATA / "circuits"
BEFORE = [(2024, "Mexico City Grand Prix"), (2025, "Emilia Romagna Grand Prix")]  # the race before a replay race, where no other list has it
RAIN = [(2020, "Turkish Grand Prix"), (2021, "Emilia Romagna Grand Prix"), (2022, "Monaco Grand Prix"), (2022, "Singapore Grand Prix"), (2023, "Dutch Grand Prix")]
LAPS, SAMPLES = 40, 300  # laps used for one outline; points of the speed trace
laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
fia = json.loads((g.DATA / "reference" / "fia.json").read_text(encoding="utf-8"))


def name_of(y, key):
    return f"{y}-{key.replace('-grand-prix', '')}"


def f1db_length(y, key):
    """The official length of the circuit of one race, in metres. By the date of the race and not by its name."""
    for f in sorted((g.DATA / "f1db" / "src" / "data" / "seasons" / str(y) / "races").glob("*/race.yml")):
        r = F.read(f)[0]
        if W.named(y, r["date"], F.event(y, f.parent.name[3:])) == key:
            return 1000 * float(r["courseLength"])
    return None


def speed_trace(line, d, lap_time, length):
    """Speed at evenly spaced places around the outline, for one lap, without frozen readings."""
    d = pd.DataFrame(d)
    d = d[np.isfinite(d[["x", "y", "speed"]]).all(axis=1)].reset_index(drop=True)
    share, _ = C.project(line, d[["x", "y"]].to_numpy() / 10)
    speed, _ = R.read_speed(d, np.maximum.accumulate(R.progress(share, 1, 0, d.t.to_numpy(), lap_time)) * length)
    s = np.maximum.accumulate(np.unwrap(share, period=1) - np.round(share[0]))
    keep = np.concatenate([[True], np.diff(s) > 0])
    return np.interp(np.arange(SAMPLES) / (SAMPLES - 1), s[keep], speed[keep])


def build(job):
    y, event = job
    key, tree = t.event_key(y, event), g.tree(str(y))
    mine = laps[(laps.year == y) & (laps.event == key) & (laps.session == "Race") & laps.clean].nsmallest(LAPS, "time")
    paths = {(r.drv, r.lap): f"{event}/Race/{r.drv}/{int(r.lap)}_tel.json" for r in mine.itertuples()}
    paths = {k: p for k, p in paths.items() if p in tree}
    cf = f"{event}/Race/corners.json"
    g.fetch(str(y), [tree[p] for p in paths.values()] + [tree[cf]])
    raw = tel.read_json(str(y), tree, [*paths.values(), cf])
    raw = {p: d.get("tel", d) if p != cf else d for p, d in raw.items()}
    names = dict(x="x", y="y", distance="distance", speed="speed", rpm="rpm", throttle="throttle", brake="brake", t="time")
    lap = {k: {c: tel.num(raw[p][n]) for c, n in names.items()} for k, p in paths.items()}
    line = C.outline([q for q in (C.lap_path(d["x"], d["y"], d["distance"]) for d in lap.values()) if q is not None],
                     np.vstack([C.real_readings(d["x"], d["y"]) for d in lap.values()]))
    official = official_year = None
    for back in range(y, 2017, -1):  # the latest year up to this one whose FIA page is consistent
        tabs = {re.sub(r"^RACE ?- ?", "", k).replace("_", " "): v for k, v in fia.get(f"{back}/{key if back == y else known_as(y, key)}", {}).get("race_classification", {}).items()}
        official = C.lap_length(tabs.get("FASTEST LAPS", []))
        if official:
            official_year = back
            break
    if official is None and y == g.LAST:  # a circuit without a past in the FIA's pages: the length that F1DB gives for this race
        official, official_year = f1db_length(y, key), y
    good, bad = C.corners_on(line, raw[cf])
    np.save(KEEP / f"{name_of(y, key)}.npy", line)
    best = mine[[k in lap for k in zip(mine.drv, mine.lap)]].iloc[0]
    crew = laps[(laps.year == y) & (laps.event == key) & (laps.session == "Race") & (laps.team == best.team)].drv.unique()
    second = bool(best.drv != min(crew))  # the second driver of a team has the hollow marks and the swapped helmet, everywhere
    a = np.deg2rad(raw[cf].get("Rotation") or 0)  # the usual way up on maps
    xy = (line - line.mean(axis=0)) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    data = dict(id=name_of(y, key), event=event, year=y, length=round(official) if official else None, outline_length=round(C.closed_length(line)),
                points=np.round(xy, 1).ravel().tolist(), corners=[dict(name=c["name"], at=round(c["at"], 4)) for c in good],
                lap=dict(driver=best.drv, team=best.team, second=second, number=int(best.lap),
                         time=round(float(best.time), 3), speed=np.round(speed_trace(line, lap[best.drv, best.lap], float(best.time), official or C.closed_length(line))).astype(int).tolist()))
    (OUT / "circuits" / f"{data['id']}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return dict(id=data["id"], laps=len(lap), outline_m=data["outline_length"], official_m=data["length"], official_from=official_year, corners=len(good), corners_left_out=[c["name"] for c in bad],
                worst_corner_m=round(max((c["off"] for c in good), default=0), 1))


if __name__ == "__main__":
    calendar = json.loads((g.ROOT / "configs" / "calendar.json").read_text(encoding="utf-8"))
    races = json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8"))
    unseen = json.loads((g.ROOT / "configs" / "check_races.json").read_text(encoding="utf-8"))["races"]
    jobs = dict.fromkeys([(r["outline_year"], r["outline_event"]) for r in calendar["races"] if r["outline_year"]] + [(r["year"], r["event"]) for r in races + unseen] + BEFORE + RAIN)
    only = "rain" in sys.argv
    jobs = RAIN if only else list(jobs)
    assert max(y for y, _ in jobs) <= g.LAST, f"{g.LAST + 1} is locked"
    (OUT / "circuits").mkdir(parents=True, exist_ok=True)
    KEEP.mkdir(exist_ok=True)
    g.check_disk(0.1)
    with ThreadPoolExecutor(4) as ex:
        rows = pd.DataFrame(ex.map(build, jobs))
    rows["difference_%"] = (100 * (rows.outline_m / rows.official_m - 1)).round(2)
    if only:
        old = pd.read_json(g.ROOT / "results" / "circuits.json", orient="records")
        rows = pd.concat([old[~old.id.isin(rows.id)], rows], ignore_index=True)
    rows.to_json(g.ROOT / "results" / "circuits.json", orient="records", indent=1)
    for r in [] if only else calendar["races"]:
        y, e = r.pop("outline_year"), r.pop("outline_event")
        r["circuit"] = name_of(y, t.event_key(y, e)) if y else None
    if not only:
        (OUT / "calendar.json").write_text(json.dumps(calendar, ensure_ascii=False, indent=1), encoding="utf-8")
    print(rows.to_string())
