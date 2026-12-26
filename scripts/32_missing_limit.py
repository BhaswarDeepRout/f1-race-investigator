"""How much of a lap may be missing before it is no longer worth comparing? Works out the limit used by every feature that compares laps.

    python scripts/32_missing_limit.py            the three races in the app, from which the limit is chosen
    python scripts/32_missing_limit.py --unseen   the races in configs/check_races.json, with the limit already fixed

Real patterns of missing readings are copied from laps that have them onto laps of the same race that have almost none. The time at every place of the lap is then worked out
as the website does it, and compared with the same lap without the holes.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L

STEPS = np.arange(0, 0.65, 0.05)
WHOLE = 0.02  # laps with less than this missing receive the patterns
EACH = 200  # laps with copied holes in each step and race
GOOD, SHARE = 0.2, 0.9  # the limit is the highest step in which this share of laps has its time within so many seconds at every place
RESULT = g.ROOT / "results" / "missing_limit.json"


def errors(race):
    rng, d = np.random.default_rng(4), L.race_laps(race, only_clean=True)
    sectors = L.sector_ends(d)
    whole = [x for x in d.values() if x["missing"] < WHOLE]
    patterns = [[(x["t"][a] / x["time"], x["t"][b] / x["time"]) for a, b, *_ in L.R.holes(x["t"], x["real"], L.R.HOLE)] for x in d.values() if x["missing"] > WHOLE]
    share = np.array([sum(b - a for a, b in p) for p in patterns])
    rows = []
    for low, high in zip(STEPS, STEPS[1:]):
        pick = np.flatnonzero((share >= low) & (share < high))
        for k in rng.choice(pick, EACH) if len(pick) >= 5 else []:
            x = whole[rng.integers(len(whole))]
            real = x["real"].copy()
            for a, b in patterns[k]:
                real[(x["t"] > a * x["time"]) & (x["t"] < b * x["time"])] = False
            if real.sum() < 50:
                continue
            rows.append(dict(race=race["id"], missing=L.R.missing_share(x["t"], real, x["time"]), pattern=k, error=np.abs(L.again(x, real, sectors) - L.again(x, x["real"], sectors)).max()))
    every = L.race_laps(race)
    best = {drv: min((x for x in every.values() if x["row"].drv == drv), key=lambda x: x["time"]) for drv in {k[0] for k in every}}
    count = {n: dict(laps=len(v), removed=int(sum(x["missing"] > L.R.LIMIT for x in v)))
             for n, v in (("every timed lap after lap 1", every.values()), ("clean laps", d.values()), ("best laps", best.values()))}
    count["best_laps_removed"] = {k: dict(lap=int(x["row"].lap), missing=round(x["missing"], 3)) for k, x in sorted(best.items()) if x["missing"] > L.R.LIMIT}
    return race["id"], pd.DataFrame(rows), len(whole), len(patterns), count


if __name__ == "__main__":
    unseen = "--unseen" in sys.argv
    f = json.loads((g.ROOT / "configs" / ("check_races.json" if unseen else "replay_races.json")).read_text(encoding="utf-8"))
    parts, counts = [], {}
    with ProcessPoolExecutor(3) as ex:
        for name, d, whole, patterns, count in ex.map(errors, f["races"] if unseen else f):
            counts[name] = count | dict(laps_that_received_holes=whole, patterns_copied=patterns)
            parts.append(d)
    d = pd.concat(parts)
    d["step"] = pd.cut(d.missing, STEPS, right=False, labels=STEPS[1:])
    table = d.groupby("step", observed=True).error.agg(laps="size", middle="median", nine_of_ten=lambda v: v.quantile(SHARE))
    good = table.index[(table.nine_of_ten <= GOOD).cummin()]
    steps = [dict(missing=f"{100 * s - 5:.0f}% to {100 * s:.0f}%", laps=int(r.laps), middle_s=round(r.middle, 3), nine_of_ten_within_s=round(r.nine_of_ten, 3)) for s, r in table.iterrows()]
    out = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() else {}
    out["limit"] = L.R.LIMIT
    out["unseen races" if unseen else "races it was chosen on"] = dict(highest_step_within=round(float(good.max()), 2), allowed_error_s=GOOD, steps=steps, races=counts)
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out["unseen races" if unseen else "races it was chosen on"], indent=1))
