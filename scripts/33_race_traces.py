"""Speed and time at 512 places of every timed lap of the six races with full telemetry, worked out once for all features. Kept outside the repo."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L

OUT = g.DATA / "shared" / "traces"


def build(race):
    every = L.race_laps(race)
    ends = L.sector_ends(every)
    keys, speed, when, hole, missing = [], [], [], [], []
    for k, x in every.items():
        p = L.places_of(x, x["speed"], ends)
        mask = np.zeros(L.R.SAMPLES, bool)
        for a, b, *_ in L.R.holes(x["t"], x["real"], L.R.HOLE):
            mask |= (L.GRID > p[a]) & (L.GRID < p[b])
        keys.append(k)
        speed.append(L.R.trace(p, x["speed"]))
        when.append(L.times(p, x["t"], x["time"]))
        hole.append(mask)
        missing.append(x["missing"] if x["speed"].max() > 0 else 1.0)  # a sensor that sent only zeros has no reading at all
    np.savez_compressed(OUT / f"{race['id']}.npz", driver=[k[0] for k in keys], lap=[k[1] for k in keys], speed=np.array(speed, np.float32), time=np.array(when, np.float32), hole=np.array(hole),
                        missing=np.array(missing), sectors=ends)
    return race["id"], len(keys), sum(m > L.R.LIMIT for m in missing), ends


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    races = json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")) + json.loads((g.ROOT / "configs" / "check_races.json").read_text(encoding="utf-8"))["races"]
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(build, races):
            print("{}: {} laps, {} over the limit, sectors end at {}".format(*r), flush=True)
