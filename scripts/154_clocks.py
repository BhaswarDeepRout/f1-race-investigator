"""The rule of DECISIONS.md, 2026-12-30, for a car whose clock is shifted in the timing source.

    python scripts/154_clocks.py list      every car that the rule would touch, over all races in the app and all that were left out. Repairs nothing

For the website only: no score, no locked test and no check against facts uses it. The published order is never read here.
"""

import json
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


def repaired(race, stops):
    """The two tables of one race with the shift taken out, and the cars that were repaired."""
    done = {d: r["shift"] for d, r in shifts(race).items() if r["repair"]}
    race, stops = race.copy(), stops.copy()
    for drv, by in done.items():
        mine = race.drv == drv
        for c in ("sesT", "pin", "pout"):
            race.loc[mine, c] -= by
        race.loc[mine & (race.lap > 1), "lST"] -= by
        for c in ("pit_in", "pit_out"):
            stops.loc[stops.drv == drv, c] -= by
    return race, stops, done


def main():
    import pandas as pd
    sys.path.insert(0, str(ROOT / "src"))
    from f1ri.text import event_key
    data = Path.home() / "f1data"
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


if __name__ == "__main__":
    main()
