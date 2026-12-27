"""Fetches the laps on which race control wrote "spun and continued" or "off track and continued", two other laps for each, and the good laps they are compared with.

    python scripts/110_noted_laps.py 2018 2019 2020 2021 2022 2023

One small file a race in f1data/shared/noted. The raw files are deleted after each race.
"""

import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import gitstore as g
from f1ri import noted as D
from f1ri import telemetry as tel
from f1ri import text as t
from f1ri import windows as W
from f1ri.power import wait_for_battery

FIELDS = ["speed", "throttle", "brake", "gear", "rpm", "x", "y"]


def pick(job):
    return D.choose(*job)


def build(job):
    (y, key), want, times = job
    file = D.OUT / f"{y}-{key}.npz"
    if file.exists():
        return y, key, 0, 0, 0.0, "done before"
    wait_for_battery()
    began, tree = time.time(), g.tree(str(y))
    event = next(p.split("/")[0] for p in tree if t.event_key(y, p.split("/")[0]) == key)
    need = sorted({(r.drv, n) for r in want.itertuples() for n in [r.lap, *r.good]})
    paths = {f"{event}/Race/{c}/{n}_tel.json": (c, n) for c, n in need}
    paths, corners = {p: k for p, k in paths.items() if p in tree}, f"{event}/Race/corners.json"
    store = g.scratch(str(y), f"noted-{y}-{key}")
    try:
        ids = [tree[p] for p in (*paths, corners)]
        for i in range(0, len(ids), 120):
            for again in range(4):
                try:
                    g.fetch(store, ids[i : i + 120])
                    break
                except subprocess.CalledProcessError:
                    if again == 3:
                        raise
                    time.sleep(3)
        size = sum(f.stat().st_size for f in g.repo_dir(store).rglob("*.pack")) / 1e6
        raw, data = tel.read_json(store, tree, [*paths, corners]), {}
        for p, k in paths.items():
            d = raw[p].get("tel", raw[p])
            data[k] = pd.DataFrame({"t": tel.num(d["time"]), "distance": tel.num(d["distance"]), **{c: tel.num(d[c]) for c in FIELDS}})
        good = {(r.drv, n) for r in want.itertuples() for n in r.good}
        quick = [data[k] for k in sorted((k for k in data if k in good), key=lambda k: times[k])[:40]]
        line = C.outline([q for q in (C.lap_path(*(d[c].to_numpy() for c in ("x", "y", "distance"))) for d in quick) if q is not None],
                         np.vstack([C.real_readings(d.x.to_numpy(), d.y.to_numpy()) for d in quick]))
        length, points, rows = C.closed_length(line), [], []
        for k, d in data.items():
            q = W.lap_points(d.assign(x=d.x / 10, y=d.y / 10), line, float(times[k]), length)
            if q is not None:
                points.append(q)
                rows.append(k)
        at = C.corners_on(line, raw[corners])[0]
        part = file.with_suffix(".part.npz")
        np.savez_compressed(part, points=np.stack(points), turning=W.turning(line, points[0].shape[0]), length=length, driver=[a for a, _ in rows], lap=[b for _, b in rows],
                            corners=[c["at"] for c in at], names=[c["name"] for c in at])
        part.rename(file)
        return y, key, len(points), len(need), size, f"{time.time() - began:.0f} s, {len(at)} corners, {length:.0f} m"
    except Exception as e:  # noqa: BLE001
        return y, key, 0, len(need), 0.0, f"FAILED: {type(e).__name__} {e}"
    finally:
        g.drop_scratch(store)


if __name__ == "__main__":
    years = sorted(int(a) for a in sys.argv[1:] if a.isdigit())
    D.OUT.mkdir(exist_ok=True)
    said, laps = D.messages(years), pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[laps.year.isin(years) & (laps.session == "Race")]
    jobs, lists = [], []
    races = [(k, q, laps[(laps.year == k[0]) & (laps.event == k[1])]) for k, q in said.groupby(["year", "event"])]
    with ProcessPoolExecutor(5) as ex:
        for (k, _, d), want in zip(races, ex.map(pick, races)):
            if len(want):
                lists.append(want)
                jobs.append((k, want, dict(zip(zip(d.drv, d.lap.astype(int)), d.time))))
    every = pd.concat(lists, ignore_index=True)
    print(len(said), "messages,", len(jobs), "races,", every.label.value_counts().to_dict(), every[every.label == "noted"].groupby("year").size().to_dict(),
          sum(len({(r.drv, n) for r in w.itertuples() for n in [r.lap, *r.good]}) for _, w, _ in jobs), "laps to fetch", flush=True)
    if "count" in sys.argv:
        sys.exit()
    jobs = jobs[:1] if "one" in sys.argv else jobs
    g.check_disk(0.5)
    with ProcessPoolExecutor(5) as ex:
        for r in ex.map(build, jobs):
            print("{} {}: {} of {} laps, {:.1f} MB raw, {}".format(*r), flush=True)
    if "one" not in sys.argv:
        every.to_parquet(D.OUT / f"laps-{years[0]}-{years[-1]}.parquet")
