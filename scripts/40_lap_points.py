"""Clean race laps of 2018 to 2025 as compact 16-bit points, one file a race. Raw files go to a store of their own for each race and are deleted once the points are checked.

    python scripts/40_lap_points.py pretrain   2018 to 2023, every second clean lap of each driver
    python scripts/40_lap_points.py label      2024 and 2025, six clean laps a driver and race
    python scripts/40_lap_points.py one 2019 german-grand-prix
"""

import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import fingerprint as F
from f1ri import gitstore as g
from f1ri import telemetry as tel
from f1ri import text as t
from f1ri import windows as W
from f1ri.power import wait_for_battery

OUT = g.DATA / "points"
FIELDS = ["speed", "throttle", "brake", "gear", "rpm", "x", "y"]
WORKERS = 5


def build(job):
    y, key, few = job
    began, file = time.time(), OUT / str(y) / f"{key}.npz"
    if file.exists():
        return y, key, 0, 0, 0.0, "done before"
    wait_for_battery()
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    mine = laps[(laps.year == y) & (laps.event == key) & (laps.session == "Race") & laps.clean].sort_values(["drv", "lap"])
    labelled = mine.groupby("drv", group_keys=False)[mine.columns.tolist()].apply(F.spread)
    # The outline needs the fastest laps. With every second lap there are enough of them among those.
    more = mine.nsmallest(40, "time") if few else mine[mine.groupby("drv").cumcount() % 2 == 0]
    want = pd.concat([more, labelled]).drop_duplicates(["drv", "lap"]).sort_values(["drv", "lap"])
    fast = want.nsmallest(40, "time")
    tree = g.tree(str(y))
    event = next(p.split("/")[0] for p in tree if t.event_key(y, p.split("/")[0]) == key)
    paths = {f"{event}/Race/{r.drv}/{int(r.lap)}_tel.json": r for r in want.itertuples()}
    paths = {p: r for p, r in paths.items() if p in tree}
    corners = f"{event}/Race/corners.json"
    store = g.scratch(str(y), f"{y}-{key}")
    try:
        ids = [tree[p] for p in (*paths, corners) if p in tree]
        for i in range(0, len(ids), 120):  # small batches, because long downloads are sometimes cut off
            for again in range(4):
                try:
                    g.fetch(store, ids[i : i + 120])
                    break
                except subprocess.CalledProcessError:
                    if again == 3:
                        raise
                    time.sleep(3)
        raw = tel.read_json(store, tree, [*paths, *([corners] if corners in tree else [])])
        data, best = {}, {(r.drv, r.lap) for r in fast.itertuples()}
        for p in paths:
            d = raw[p].get("tel", raw[p])
            data[p] = pd.DataFrame({"t": tel.num(d["time"]), "distance": tel.num(d["distance"]), **{c: tel.num(d[c]) for c in FIELDS}})
        quick = [data[p] for p, r in paths.items() if (r.drv, r.lap) in best]
        line = C.outline([q for q in (C.lap_path(*(d[c].to_numpy() for c in ("x", "y", "distance"))) for d in quick) if q is not None],
                         np.vstack([C.real_readings(d.x.to_numpy(), d.y.to_numpy()) for d in quick]))
        length, points, rows = C.closed_length(line), [], []
        for p, r in paths.items():
            d = data[p]
            q = W.lap_points(d.assign(x=d.x / 10, y=d.y / 10), line, float(r.time), length)
            if q is not None:
                points.append(q)
                rows.append((r.drv, r.team, int(r.lap)))
        good = C.corners_on(line, raw[corners])[0] if corners in raw else []
        back = W.unpack(np.stack(points))
        ok = np.nanmax(back[..., 0]) < 390 and np.nanmin(back[..., 0]) >= 0 and np.nanmax(back[..., 3]) <= 8 and len(points) > 0.5 * len(paths) and 3000 < length < 7500
        if not ok:
            raise ValueError(f"{len(points)} of {len(paths)} laps, top speed {np.nanmax(back[..., 0])}, length {length}")
        file.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(file.with_suffix(".part.npz"), points=np.stack(points), turning=W.turning(line, points[0].shape[0]), length=length, driver=np.array([r[0] for r in rows]),
                            team=np.array([r[1] for r in rows]), lap=np.array([r[2] for r in rows]), corners=np.array([c["at"] for c in good]), names=np.array([c["name"] for c in good]))
        file.with_suffix(".part.npz").rename(file)
        return y, key, len(points), len(paths), float(np.isnan(back[..., 0]).mean()), f"{time.time() - began:.0f} s"
    except Exception as e:  # noqa: BLE001
        return y, key, 0, len(paths), 0.0, f"FAILED: {type(e).__name__} {e}"
    finally:
        g.drop_scratch(store)


if __name__ == "__main__":
    kind = sys.argv[1]
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "session", "clean"])
    seasons = dict(pretrain=range(2018, 2024), label=[int(a) for a in sys.argv[2:]] or range(2024, 2026)).get(kind, [])
    jobs = [(int(sys.argv[2]), sys.argv[3], False)] if kind == "one" else [
        (y, e, kind == "label") for y in seasons for e in sorted(laps[(laps.year == y) & (laps.session == "Race")].event.unique())]
    assert max(j[0] for j in jobs) <= g.LAST, "2026 is locked"
    g.check_disk(1.5)
    began, rows = time.time(), []
    with ProcessPoolExecutor(min(WORKERS, len(jobs))) as ex:
        for f in as_completed([ex.submit(build, j) for j in jobs]):
            rows.append(f.result())
            y, key, n, of, missing, note = rows[-1]
            print(f"{len(rows)}/{len(jobs)}  {time.time() - began:5.0f} s  {y} {key}: {n} of {of} laps, {missing:.1%} missing, {note}", flush=True)
            g.check_disk(0.5)
    failed = [r for r in rows if r[5].startswith("FAILED")]
    print(f"{len(rows)} races, {sum(r[2] for r in rows)} laps, {len(failed)} failed, points {sum(f.stat().st_size for f in OUT.rglob('*.npz')) / g.GB:.2f} GB")
