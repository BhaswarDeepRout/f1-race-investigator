"""Every lap of the nine races with full telemetry as 8 metre points, for "why is this car slow?" and the mistake finder. Kept outside the repo. No new telemetry is downloaded."""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import gitstore as g
from f1ri import slow as S
from f1ri import windows as W


def build(race):
    y, e = S.key_of(race)
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.year == y) & (laps.event == e) & (laps.session == "Race")]
    d = pd.read_parquet(g.DATA / "races" / f"{race}.parquet")
    line = S.outline_of(race, d, laps[laps.clean].nsmallest(40, "time"))
    length, points, rows = C.closed_length(line), [], []
    by = dict(tuple(d.groupby(["drv", "lap"])))
    for r in laps[laps.finished & laps.time.notna()].itertuples():
        q = by.get((r.drv, r.lap))
        if q is None:
            continue
        p = W.lap_points(q.assign(x=q.x / 10, y=q.y / 10), line, float(r.time), length)
        if p is not None:
            points.append(p)
            rows.append((r.drv, int(r.lap)))
    corners = S.corners_of(race, line)
    np.savez_compressed(S.FULL / f"{race}.npz", points=np.stack(points), turning=W.turning(line, points[0].shape[0]), length=length, driver=[a for a, _ in rows], lap=[b for _, b in rows],
                        corners=[c["at"] for c in corners], names=[c["name"] for c in corners])
    return race, len(points), int((laps.finished & laps.time.notna()).sum()), round(float(np.isnan(W.unpack(np.stack(points))[..., 0]).mean()), 3), len(corners), round(length)


if __name__ == "__main__":
    S.FULL.mkdir(exist_ok=True)
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(build, [x for v in S.RACES.values() for x in v]):
            print("{}: {} of {} laps, {} missing, {} corners, {} m".format(*r), flush=True)
