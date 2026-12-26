"""Labelled windows for the driver fingerprint: one window a corner, from six laps a driver and race. Windows with any missing reading are left out, so that gaps cannot give a car away."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import fingerprint as F
from f1ri import gitstore as g
from f1ri import net as N
from f1ri import windows as W

laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
laps = laps[(laps.session == "Race") & laps.clean].sort_values(["drv", "lap"])
info = {}
(g.DATA / "models").mkdir(exist_ok=True)
for y in [int(a) for a in sys.argv[1:]] or range(2022, 2026):
    assert y <= 2025, "2026 is locked"
    car, turn, rows, dropped, total = [], [], [], 0, 0
    for f in sorted((g.DATA / "points" / str(y)).glob("*.npz")):
        z = np.load(f)
        mine = laps[(laps.year == y) & (laps.event == f.stem)]
        want = {(r.drv, r.lap) for r in mine.groupby("drv", group_keys=False)[mine.columns.tolist()].apply(F.spread).itertuples()}
        keep = [i for i, k in enumerate(zip(z["driver"].tolist(), z["lap"].tolist())) if k in want]
        n = z["points"].shape[1]
        for c, first in enumerate(F.corner_starts(z["corners"], n)):
            q = z["points"][keep, first : first + W.WINDOW, : N.CAR]
            whole = (q[..., 0] != W.MISSING).all(1)
            total, dropped = total + len(q), dropped + int((~whole).sum())
            car.append((q[whole] / W.SCALE[: N.CAR]).astype(np.float32).transpose(0, 2, 1))
            turn.append(np.repeat(z["turning"][None, first : first + W.WINDOW], whole.sum(), 0))
            rows += [(z["driver"][i], z["team"][i], f.stem, int(z["lap"][i]), c) for i, ok in zip(keep, whole) if ok]
    r = pd.DataFrame(rows, columns=["driver", "team", "event", "lap", "corner"]).assign(year=y)
    r.to_parquet(g.DATA / "models" / f"corners-{y}.parquet")
    np.savez(g.DATA / "models" / f"corners-{y}.npz", car=np.concatenate(car), turn=np.concatenate(turn))
    info[y] = dict(windows=len(r), races=int(r.event.nunique()), drivers=int(r.driver.nunique()), laps=len(r.drop_duplicates(["event", "driver", "lap"])),
                   left_out_for_missing_readings=round(dropped / total, 3))
    print(y, info[y])
(g.ROOT / "results" / "fingerprint_windows.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")
