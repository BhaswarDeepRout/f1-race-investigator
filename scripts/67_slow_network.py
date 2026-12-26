"""Can the telemetry network of Milestone 4 read the four telemetry checks better than our own numbers?

Trained on artificial faults of 2021 and 2022, compared on those of 2023 and on real laps of the three development races. Writes results/slow_network_check.json.
"""

import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import agent as A
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import slow as S

CASES, PARTS = g.DATA / "shared" / "slow", 8  # main directions kept for each telemetry check
TELE = np.isin(A.OWNER, [F.NAMES.index(k) for k in F.TELEMETRY])


def load(year):
    files = [f for f in sorted(CASES.glob(f"{year}-*.npz")) if (CASES / "net" / f.name).exists()]
    z = [np.load(f) for f in files]
    x, can, cause = (np.concatenate([q[k] for q in z]) for k in ("x", "can", "cause"))
    seen = np.concatenate([np.load(CASES / "net" / f.name)["seen"] for f in files]).astype(np.float32)
    ok = can[:, F.NAMES.index("braking")][:, None]
    return x[:, : F.START], x[:, F.START :][:, ~TELE], x[:, F.START :][:, TELE] * ok, seen * ok[:, :, None], can, cause, np.repeat([f.stem for f in files], [len(q["cause"]) for q in z])


def real(race):
    """Real laps with a known cause, read by the network in the same way."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    read, f, z = importlib.import_module("62_slow_cases").network, S.Full(race), np.load(CASES / "real" / f"{race}.npz")
    good = {(q.drv, int(q.lap)): q.good for q in f.table.itertuples()}
    can, at = z["can"][:, F.NAMES.index("braking")] > 0, [c["at"] for c in f.corners]
    seen = np.zeros((len(can), 4, 96), np.float32)
    laps = [(f.lap(d, n), f.usual(d, good[d, int(n)])) for d, n, k in zip(z["driver"], z["lap"], can) if k]
    for i in range(0, len(laps), 48):
        now, usual = (np.stack(v) for v in zip(*laps[i : i + 48]))
        seen[np.flatnonzero(can)[i : i + 48]] = read(now, usual, [F.shape(u, at, f.step) for u in usual], f.turning, f.step)
    x, ok = z["x"], can[:, None]
    return x[:, : F.START], x[:, F.START :][:, ~TELE], x[:, F.START :][:, TELE] * ok, seen, z["can"], z["cause"], np.full(len(x), race)


def learn(x, y, seed):
    torch.manual_seed(seed)
    net, rng = nn.Sequential(nn.Linear(x.shape[1], 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, len(F.CAUSES))), np.random.default_rng(seed)
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-2)
    x, y = torch.tensor(x, dtype=torch.float32), torch.tensor(y, dtype=torch.long)
    for _ in range(30):
        for i in np.array_split(rng.permutation(len(x)), len(x) // 256):
            opt.zero_grad()
            nn.functional.cross_entropy(net(x[i]), y[i], label_smoothing=0.02).backward()
            opt.step()
    return net.eval()


if __name__ == "__main__":
    torch.set_num_threads(3)
    a, b = [np.concatenate(v) for v in zip(load(2021), load(2022))], load(2023)
    with ProcessPoolExecutor(3) as ex:
        c = [np.concatenate(v) for v in zip(*ex.map(real, S.RACES["develop"]))]
    middle, spread = a[3].mean(0), a[3].std(0) + 1e-6
    turn = [np.linalg.svd(((a[3] - middle) / spread)[:, k][::4], full_matrices=False)[2][:PARTS].T for k in range(a[3].shape[1])]
    small = [np.concatenate([((q[3] - middle) / spread)[:, k] @ t / 10 for k, t in enumerate(turn)], 1) for q in (a, b, c)]
    inputs = dict(own_numbers=[np.c_[q[0], q[1], q[2], q[4]] for q in (a, b, c)], network=[np.c_[q[0], q[1], s, q[4]] for q, s in zip((a, b, c), small)])
    made, laps = {}, {}
    for name, (x, new, true) in inputs.items():
        m, s = x.mean(0), x.std(0) + 1e-6
        nets = [learn((x - m) / s, a[5], seed) for seed in (0, 1, 2)]
        made[name], laps[name] = (np.mean([n(torch.tensor((q - m) / s, dtype=torch.float32)).argmax(1).numpy() == y for n in nets], 0) for q, y in ((new, b[5]), (true, c[5])))
    races = sorted(set(b[6]))
    d = np.array([(made["network"] - made["own_numbers"])[b[6] == r].mean() for r in races])
    boot = d[np.random.default_rng(0).integers(len(d), size=(10_000, len(d)))].mean(1)

    def causes(v, r):
        return float(np.mean([v[(c[6] == r) & (c[5] == k)].mean() for k in sorted(set(c[5][c[6] == r]))]))

    each = {k: {r: round(causes(v, r), 3) for r in S.RACES["develop"]} for k, v in laps.items()}
    out = dict(trained_on=[2021, 2022], artificial_faults_of_2023=dict(cases=len(b[5]), right={k: round(float(v.mean()), 3) for k, v in made.items()},
               network_better_by=dict(value=round(float(d.mean()), 3), low=round(float(np.quantile(boot, 0.025)), 3), high=round(float(np.quantile(boot, 0.975)), 3))),
               real_laps_of_the_development_races=dict(laps=len(c[5]), average_over_causes={k: round(float(np.mean(list(v.values()))), 3) for k, v in each.items()}, by_race=each))
    (g.ROOT / "results" / "slow_network_check.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out)
