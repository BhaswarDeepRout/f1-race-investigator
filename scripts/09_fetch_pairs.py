"""Fetch telemetry of both cars for the 30 minutes before each two-car note, and save it cut off at the note. No outcomes are read."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import telemetry as tel


def plan(y):
    tree = g.tree(str(y))
    rows = notes[notes.year == y]
    want, jobs = set(), []
    for (ev, se), grp in rows.groupby(["event", "session"]):
        raw = tel.read_json(str(y), tree, [f"{ev}/{se}/session_laptimes.json", f"{ev}/{se}/session_info.json"])
        laps = tel.lap_table(raw[f"{ev}/{se}/session_laptimes.json"])
        t0 = pd.Timestamp(raw[f"{ev}/{se}/session_info.json"]["t0_date"])
        for r in grp.itertuples():
            s = (r.note_time - t0).total_seconds()
            cars = {}
            for d in r.drivers:
                need = tel.laps_needed(laps, d, s)
                cars[d] = [(int(k.lap), k.lST, f"{ev}/{se}/{d}/{int(k.lap)}_tel.json") for k in need.itertuples()]
                want |= {p for *_, p in cars[d] if p in tree}
            jobs.append((r.id, s, cars))
    return y, tree, want, jobs


def build(item):
    y, tree, want, jobs = item
    new = g.fetch(str(y), [tree[p] for p in want])
    data = {}
    for p, b in g.read_many(str(y), {p: tree[p] for p in sorted(want)}):
        d = tel.json.loads(b)
        d = d.get("tel", d)
        data[p] = {k: tel.num(d[k]) for k in ["time", *tel.FIELDS]}
    for i, s, cars in jobs:
        out = dict(note_s=s)
        for c, laps in enumerate(cars.values()):
            parts = [np.column_stack([data[p]["time"] + start, np.full(len(data[p]["time"]), lap), *(data[p][k] for k in tel.FIELDS)])
                     for lap, start, p in laps if p in data and np.isfinite(start)]
            a = np.concatenate(parts) if parts else np.empty((0, 2 + len(tel.FIELDS)))
            a = a[np.isfinite(a[:, 0]) & np.isfinite(a[:, 2]) & (a[:, 0] <= s)]  # nothing after the note
            out[f"car{c}"] = a[np.argsort(a[:, 0], kind="stable")].astype(np.float64)
        part = tel.CACHE / f"{i}.part.npz"
        np.savez_compressed(part, **out)
        part.replace(tel.CACHE / f"{i}.npz")
    return y, len(jobs), len(want), new


notes = tel.two_car_notes()
if "--new" in sys.argv:  # only what is not there yet
    notes = notes[[not (tel.CACHE / f"{i}.npz").exists() for i in notes.id]]
with ThreadPoolExecutor(4) as ex:
    plans = list(ex.map(plan, range(2022, g.LAST + 1)))
n = sum(len(p[2]) for p in plans)
gb = n * 65 / 1150 / 1024
print(f"{len(notes)} notes, {n} lap files, about {gb:.2f} GB", flush=True)
if "--go" in sys.argv:
    g.check_disk(gb * 1.5)
    tel.CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(build, plans):
            print("season {}: {} notes, {} lap files, {} newly fetched".format(*r), flush=True)
    print(f"f1data {g.data_size_gb():.2f} GB")
