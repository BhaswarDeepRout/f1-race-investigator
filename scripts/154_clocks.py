"""The rule of DECISIONS.md, 2026-12-30, for a car whose clock is shifted in the timing source.

    python scripts/154_clocks.py list      every car that the rule would touch, over all races in the app and all that were left out. Repairs nothing

It also compares every clock with the lights and with the sector clocks. That showed on the same day that the rule picks the wrong car at Sepang, so it was never used.

For the website only: no score, no locked test and no check against facts uses it. The published order is never read here.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEAST, STEADY, OTHERS, NEAR = 5.0, 0.5, 10, 1.0


def shifts(race):
    """One row for each car of a race, from its table of laps: how far its clock is shifted, and whether the rule repairs it."""
    first = race[(race.lap == 1) & race.finished & race.time.notna() & race.sesT.notna()].set_index("drv")
    began, out = first.sesT - first.time, {}
    for drv, laps in race.groupby("drv"):
        if drv not in began.index:
            out[drv] = dict(shift=None, repair=False, why="no time for lap 1")
            continue
        others = began.drop(drv)
        middle = others.median()
        later = laps[(laps.lap > 1) & laps.finished & laps.time.notna()].sort_values("lap")
        steady = float((later.sesT - later.lST - later.time).cumsum().abs().max()) if len(later) else 0.0
        shift = round(float(began[drv] - middle), 3)
        big, sure = abs(shift) >= LEAST, len(others) >= OTHERS and float(((others - middle).abs() <= NEAR).mean()) >= 0.9
        out[drv] = dict(shift=shift, repair=bool(big and sure and steady <= STEADY),
                        **(dict(why="its clock jumps" if steady > STEADY else "the other cars do not agree") if big and not (sure and steady <= STEADY) else {}))
    return out


def against_lights(year, event):
    """Which clock is the right one: the middle of own start minus the lights for each car, and the middle of the sector clock minus the lap clock. Both are close to zero for a right clock."""
    import pandas as pd

    from f1ri import gitstore as g
    from f1ri import telemetry as tel
    w = f"{event}/Race"
    raw = tel.read_json(str(year), g.tree(str(year)), [f"{w}/session_laptimes.json", f"{w}/session_info.json"])
    x, lights = raw[f"{w}/session_laptimes.json"], float(raw[f"{w}/session_info.json"]["session_start_time"])
    d = pd.DataFrame({k: x[k] for k in ("drv", "lap", "time", "sesT", "s3T")})
    for c in ("lap", "time", "sesT", "s3T"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    first = d[d.lap == 1].set_index("drv")
    return pd.DataFrame(dict(start=first.sesT - first.time - lights, sector=(d.s3T - d.sesT).groupby(d.drv).median()))


def main():
    import pandas as pd
    data = Path.home() / "f1data"
    os.environ |= dict(F1_LAST="2026", F1DATA=str(data / "site" / "2026" / "data"), F1_REPOS=str(data / "repos"))
    sys.path.insert(0, str(ROOT / "src"))
    from f1ri.text import event_key
    laps = pd.read_parquet(data / "site" / "2026" / "data" / "shared" / "laps.parquet", filters=[("year", ">=", 2024), ("session", "==", "Race")])
    listed = json.loads((ROOT / "configs" / "site" / "races.json").read_text(encoding="utf-8"))["races"]
    shown = {r["id"] for r in json.loads((ROOT / "web" / "src" / "lib" / "races.json").read_text(encoding="utf-8"))}
    touched, unknown, cars, most = [], [], 0, 0.0
    for r in listed:
        race = laps[(laps.year == r["year"]) & (laps.event == event_key(r["year"], r["event"]))]
        assert len(race), r["id"]
        for drv, x in shifts(race).items():
            cars += 1
            if x["shift"] is None:
                unknown.append(f"{r['id']} {drv}")
            elif x["repair"] or "why" in x:
                touched.append((r["id"], drv, x))
            else:
                most = max(most, abs(x["shift"]))
    print(len(listed), "races,", sum(r["id"] in shown for r in listed), "in the app;", cars, "cars; the largest shift that is left alone:", most, "s")
    print("touched:", *touched, sep="\n  ")
    print("cannot be judged:", len(unknown), unknown)
    print("\nagainst the lights and the sector clocks: cars that are 5 s or more off")
    for r in listed:
        x = against_lights(r["year"], r["event"])
        off = x[(x.start.abs() >= LEAST) | (x.sector.abs() >= LEAST)]
        if len(off):
            print(" ", r["id"], len(off), "of", len(x), "cars:", " ".join(off.index))
            print("   start", round(off.start.median(), 2), "s, sector", round(off.sector.median(), 2), "s; right:", " ".join(x.index.difference(off.index)))


if __name__ == "__main__":
    main()
