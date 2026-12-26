"""Laps with artificial faults for "why is this car slow?", and what the ten checks read on each of them. Kept outside the repo.

    python scripts/62_slow_cases.py train   2018 to 2022 to learn from and 2023 to choose with, without the circuits of the app and of the unseen races
    python scripts/62_slow_cases.py real    real slow laps of all nine races whose cause the timing data shows
    python scripts/62_slow_cases.py net     the training laps again, read by the telemetry network of Milestone 4 instead of our own numbers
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


def load(y, key, race):
    """Points, table and circuit of one race, from the compact laps or from the races with every lap."""
    if race:
        f = S.Full(race)
        return f.points, f.row, f.table, [c["at"] for c in f.corners], f.step, f.turning
    z = np.load(g.DATA / "points" / str(y) / f"{key}.npz")
    row = {(str(a), int(b)): i for i, (a, b) in enumerate(zip(z["driver"], z["lap"]))}
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.year == y) & (laps.event == key) & (laps.session == "Race")]
    return z["points"], row, S.loss_table(laps, have=set(row)), z["corners"].tolist(), float(z["length"]) / z["points"].shape[1], z["turning"]


_reader = {}


def network(now, usual, shapes, turning, step):
    """What the pre-trained telemetry network sees differently on each lap: its features on the lap minus those on the usual lap, averaged over the places that each telemetry check looks at."""
    import torch

    from f1ri import net as N

    torch.set_num_threads(1)
    if not _reader:
        _reader["net"] = N.Net().eval()
        _reader["net"].load_state_dict(torch.load(g.DATA / "models" / "pretrain-1.pt", map_location="cpu", weights_only=False)["net"])
    n = now.shape[1]

    def features(q):
        known = np.isfinite(q[..., 0])
        car = np.where(known[..., None], (np.nan_to_num(q[..., : N.CAR]) - N.MEAN) / N.SPREAD, 0).astype(np.float32).transpose(0, 2, 1)
        turn = np.broadcast_to(turning.astype(np.float32), (len(q), n)).copy()
        with torch.no_grad():
            return np.concatenate([_reader["net"].features(N.together(car[i : i + 64], known[i : i + 64], turn[i : i + 64])).numpy() for i in range(0, len(q), 64)])

    d, x, out = features(now) - features(usual), np.arange(n), []
    for row, z in zip(d, shapes):
        corner = np.abs(x[:, None] - z["spots"][None]).min(1) * step <= 80
        straight = np.zeros(n, bool)
        for a, b in z["straights"]:
            straight[a:b] = True
        brake = np.zeros(n, bool)
        for a, b in z["brakes"]:
            brake[a : b + 1] = True
        out.append(np.stack([row[:, m].mean(1) if m.any() else np.zeros(len(row)) for m in (straight & ~corner, corner, brake, np.ones(n, bool))]))
    return np.stack(out).astype(np.float16)


def real(race):
    """The readings of every slow lap whose cause the timing data shows by the written rule."""
    f, rows, n = S.Full(race), [], 0
    for r, x, can, info in F.real_laps(f, f.table, f.rain):
        n += 1
        if cause := F.known_cause(r, info):
            rows.append((x, can, F.CAUSES.index(cause), r.drv, int(r.lap), [c in F.ruled_out(r, info) for c in F.CAUSES]))
    x, can, cause, driver, lap, out = zip(*rows)
    np.savez_compressed(OUT / "real" / f"{race}.npz", x=np.array(x, np.float32), can=np.array(can, np.float32), cause=cause, driver=driver, lap=lap, slow_laps=n, out=np.array(out))
    return race, "", n, f"{len(rows)} with a known cause"


def build(job):
    y, key, race, sizes, net = job
    wait_for_battery()
    began, rng = time.time(), np.random.default_rng([y, sum(map(ord, key))])
    points, row, table, corners, step, turning = load(y, key, race)
    if len(corners) < 5:
        return key, y, 0, "no corners"
    d = S.beside(table)
    d = d[d.clean & d.loss.between(-0.4, 0.7) & d.good.notna() & ~d.compound.isin(["INTERMEDIATE", "WET"])]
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
    out, seen = [], []
    plans = [([c], s) for c in F.CAUSES for s in sizes] + ([(list(F.HELD_PAIR), "pair")] if race else [])
    for causes, size in plans:
        at = rng.integers(0, len(keep), EACH)
        cause = causes[0]
        blind = cause == "not enough evidence"  # half of these are a real fault that nobody can see, because the telemetry is missing
        hide = blind & (np.arange(EACH) % 2 == 0) | (cause in F.SHOWN_BY_TIMING) & (rng.random(EACH) < 0.2)
        w = F.wanted(cause, "train" if size == "pair" else size, EACH, rng)
        laps = F.put_in(causes, base[at], [shapes[i] for i in at], step, w["want"], gain, fall, rng, w["whole"], w["into"])
        if net:
            seen.append(network(laps, np.stack([usual[i] for i in at]), [shapes[i] for i in at], turning, step))
        for k, i in enumerate(at):
            r = keep[i]
            now, u = laps[k], usual[i]
            took = step * 3.6 / np.maximum(now[:, 0], 15)
            lost = took - S.seconds(u[:, 0], float((step * 3.6 / np.maximum(base[i][:, 0], 15)).sum()) - r.loss, step)
            loss = float(lost.sum())
            if cause == "pit stop":
                now = now.copy()
                now[(slice(-40, None) if w["into"][k] else slice(0, 40)), :5] = np.nan
            side, before = F.surroundings(causes[0], r, loss, rng, w["whole"][k], w["into"][k])
            for c in causes[1:]:
                more, _ = F.surroundings(c, r, loss, rng)
                side |= {a: b for a, b in more.items() if a in ("ahead", "ahead_end")}
            x, can = F.row(None if hide[k] else F.telemetry(now, u, shapes[i], lost, step), F.timing(**side))
            out.append((np.r_[F.opening(loss, before), x], can, F.CAUSES.index(cause), F.CAUSES.index(causes[-1]), size, loss, r.drv, int(r.lap)))
    name = race or f"{y}-{key}"
    if net:
        np.savez_compressed(OUT / "net" / f"{name}.npz", seen=np.concatenate(seen))
        return key, y, len(out), f"{time.time() - began:.0f} s"
    np.savez_compressed(OUT / f"{name}.npz", x=np.array([o[0] for o in out], np.float32), can=np.array([o[1] for o in out], np.float32), cause=[o[2] for o in out], also=[o[3] for o in out],
                        size=[o[4] for o in out], loss=[o[5] for o in out], driver=[o[6] for o in out], lap=[o[7] for o in out])
    return key, y, len(out), f"{time.time() - began:.0f} s"


if __name__ == "__main__":
    (OUT / "net").mkdir(parents=True, exist_ok=True)
    (OUT / "real").mkdir(exist_ok=True)
    if sys.argv[1] == "real":
        with ProcessPoolExecutor(5) as ex:
            for q in ex.map(real, [r for v in S.RACES.values() for r in v]):
                print(*q, flush=True)
        sys.exit()
    if sys.argv[1] in ("train", "net"):
        years = range(2021 if sys.argv[1] == "net" else 2018, 2024)  # the network needs far longer to read a lap, so it gets fewer seasons
        files = [(y, f.stem) for y in years for f in sorted((g.DATA / "points" / str(y)).glob("*.npz")) if f.stem not in F.HELD_TRACKS]
        jobs = [(y, n, None, ("train",), sys.argv[1] == "net") for y, n in files]
    else:
        jobs = [(*S.key_of(r), r, ("train", "held out"), False) for k in ("unseen", "app") for r in S.RACES[k]]
    jobs = jobs[: int(sys.argv[2])] if len(sys.argv) > 2 else jobs
    began, n = time.time(), 0
    with ProcessPoolExecutor(5 if sys.argv[1] == "net" else 7) as ex:
        for f in as_completed([ex.submit(build, j) for j in jobs]):
            r = f.result()
            n += r[2]
            if not r[2] or "-v" in sys.argv:
                print(*r, flush=True)
    print(len(jobs), "races,", n, "cases,", round(time.time() - began), "s")
