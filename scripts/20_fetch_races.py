"""Fetch every lap of telemetry for the races in configs/replay_races.json, and save one compact file per race.

With --check: the races in configs/frozen_check.json. With --unseen: those in configs/check_races.json.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import telemetry as tel

FIELDS = ["speed", "throttle", "brake", "gear", "rpm", "drs", "x", "y"]
OUT = g.DATA / "races"


def job(race):
    y, ev = str(race["year"]), race["event"]
    tree = g.tree(y)
    want = {p: b for p, b in tree.items() if p.startswith(f"{ev}/Race/") and p.endswith("_tel.json")}
    new = g.fetch(y, list(want.values()))
    parts = []
    for p, body in g.read_many(y, want):
        d = json.loads(body)
        d = d.get("tel", d)
        _, _, drv, name = p.split("/")
        f = {k: tel.num(d[k]).astype(np.float32) if k in d else np.full(len(d["time"]), np.nan, np.float32) for k in FIELDS}  # a season may lack a channel
        parts.append(pd.DataFrame(dict(drv=drv, lap=int(name.split("_")[0]), t=tel.num(d["time"]), dist=tel.num(d["distance"]).astype(np.float32), **f)))
    df = pd.concat(parts, ignore_index=True).sort_values(["drv", "lap", "t"])
    df.to_parquet(OUT / f"{race['id']}.parquet")
    return race["id"], len(want), new, len(df)


if __name__ == "__main__":
    name = "frozen_check" if "--check" in sys.argv else "check_races" if "--unseen" in sys.argv else "replay_races"
    races = json.loads((g.ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))
    races = races["races"] if isinstance(races, dict) else races
    g.check_disk(0.5)
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(job, races):
            print("{}: {} lap files, {} newly fetched, {} rows".format(*r), flush=True)
    print(f"f1data {g.data_size_gb():.2f} GB")
