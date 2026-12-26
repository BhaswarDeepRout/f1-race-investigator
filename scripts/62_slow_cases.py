"""Laps with artificial faults for "why is this car slow?", and what the ten checks read on each of them. Kept outside the repo.

    python scripts/62_slow_cases.py train   2018 to 2022 to learn from and 2023 to choose with, without the circuits of the app and of the unseen races
    python scripts/62_slow_cases.py test    the three unseen races and the three of the app: fault sizes seen in training, sizes never seen, and two causes at once
"""

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import slow as S
from f1ri import windows as W
from f1ri.power import wait_for_battery

OUT = g.DATA / "shared" / "slow"
EACH = 24  # laps for each cause, size and race


def beside(d: pd.DataFrame) -> pd.DataFrame:
    """What the timing says around each lap: the gap when it ended, and how much the field and the teammate lost on it."""
    d = d.copy()
    d["ahead_end"] = d.groupby("drv").ahead_s.shift(-1)
    racing = d[~d.in_lap & ~d.out_lap & d.loss.notna()]
    by_lap = {n: q for n, q in racing.groupby("lap")}
    field, mate = [], []
    for r in d.itertuples():
        q = by_lap.get(r.lap)
        o = q[q.drv != r.drv] if q is not None else None
        field.append(float(o.loss.median()) if o is not None and len(o) >= 3 else 0.0)
        m = o.loss[o.team == r.team] if o is not None else []
        mate.append(float(m.iloc[0]) if len(m) else np.nan)
    d["field"], d["mate"] = field, mate
    return d


def load(y, key, race):
    """Points, table and circuit of one race, from the compact laps or from the races with every lap."""
    if race:
        f = S.Full(race)
        return f.points, f.row, f.table, [c["at"] for c in f.corners], f.step
    z = np.load(g.DATA / "points" / str(y) / f"{key}.npz")
    row = {(str(a), int(b)): i for i, (a, b) in enumerate(zip(z["driver"], z["lap"]))}
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.year == y) & (laps.event == key) & (laps.session == "Race")]
    return z["points"], row, S.loss_table(laps, have=set(row)), z["corners"].tolist(), float(z["length"]) / z["points"].shape[1]


def build(job):
    y, key, race, sizes = job
    wait_for_battery()
    began, rng = time.time(), np.random.default_rng([y, sum(map(ord, key))])
    points, row, table, corners, step = load(y, key, race)
    if len(corners) < 5:
        return key, y, 0, "no corners"
    d = beside(table)
    d = d[d.clean & d.loss.abs().le(0.4) & d.good.notna() & ~d.compound.isin(["INTERMEDIATE", "WET"])]
    base, usual, shapes, keep = [], [], [], []
    for r in d.sample(frac=1, random_state=3).itertuples():  # ordinary dry laps in random order
        i = row.get((r.drv, int(r.lap)))
        have = [row[(r.drv, n)] for n in r.good if (r.drv, n) in row]
        if i is None or len(have) < S.LEAST:
            continue
        now = W.unpack(points[i])
        if np.isnan(now[:, 0]).mean() > 0.02 or len(keep) >= 400:
            continue
        with np.errstate(all="ignore"):
            u = np.nanmedian(W.unpack(points[have]), axis=0)
        n = np.arange(len(now))
        now = np.column_stack([np.interp(n, n[np.isfinite(c)], c[np.isfinite(c)]) for c in now.T])
        base.append(now)
        usual.append(u)
        shapes.append(F.shape(u, corners, step))
        keep.append(r)
    if len(keep) < 40:
        return key, y, 0, f"only {len(keep)} ordinary laps"
    base = np.stack(base)
    gain, fall = F.limits(base[:, :, 0], base[:, :, 1], base[:, :, 2])
    out = []
    plans = [([c], s) for c in F.CAUSES for s in sizes] + ([(list(F.HELD_PAIR), "pair")] if race else [])
    for causes, size in plans:
        at = rng.integers(0, len(keep), EACH)
        lo_hi = F.SIZES["train" if size == "pair" else size]
        want = np.array([rng.uniform(*lo_hi[k]) for k in rng.integers(0, 2, EACH)])
        cause = causes[0]
        blind = cause == "not enough evidence"  # half of these are a real fault that nobody can see, because the telemetry is missing
        hide = blind & (np.arange(EACH) % 2 == 0)
        if cause == "pit stop":
            want = want * 6
        laps = F.put_in(causes, base[at], [shapes[i] for i in at], step, want, gain, fall, rng)
        for k, i in enumerate(at):
            r = keep[i]
            now, u = laps[k], usual[i]
            took = step * 3.6 / np.maximum(now[:, 0], 15)
            lost = took - S.seconds(u[:, 0], float((step * 3.6 / np.maximum(base[i][:, 0], 15)).sum()) - r.loss, step)
            loss = float(lost.sum())
            if cause == "pit stop":
                now = now.copy()
                now[(slice(0, 40) if rng.random() < 0.5 else slice(-40, None)), :5] = np.nan
            side, before = F.surroundings(causes[0], r, loss, rng)
            for c in causes[1:]:
                more, _ = F.surroundings(c, r, loss, rng)
                side |= {a: b for a, b in more.items() if a in ("ahead", "ahead_end")}
            x, can = F.row(None if hide[k] else F.telemetry(now, u, shapes[i], lost, step), F.timing(**side))
            out.append((np.r_[F.opening(loss, before), x], can, F.CAUSES.index(cause), F.CAUSES.index(causes[-1]), size, loss, r.drv, int(r.lap)))
    name = race or f"{y}-{key}"
    np.savez_compressed(OUT / f"{name}.npz", x=np.array([o[0] for o in out], np.float32), can=np.array([o[1] for o in out], np.float32), cause=[o[2] for o in out], also=[o[3] for o in out],
                        size=[o[4] for o in out], loss=[o[5] for o in out], driver=[o[6] for o in out], lap=[o[7] for o in out])
    return key, y, len(out), f"{time.time() - began:.0f} s"


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if sys.argv[1] == "train":
        jobs = [(y, f.stem, None, ("train",)) for y in range(2018, 2024) for f in sorted((g.DATA / "points" / str(y)).glob("*.npz")) if f.stem not in F.HELD_TRACKS]
    else:
        jobs = [(*S.key_of(r), r, ("train", "held out")) for k in ("unseen", "app") for r in S.RACES[k]]
    jobs = jobs[: int(sys.argv[2])] if len(sys.argv) > 2 else jobs
    began, n = time.time(), 0
    with ProcessPoolExecutor(7) as ex:
        for f in as_completed([ex.submit(build, j) for j in jobs]):
            r = f.result()
            n += r[2]
            if not r[2] or "-v" in sys.argv:
                print(*r, flush=True)
    print(len(jobs), "races,", n, "cases,", round(time.time() - began), "s")
