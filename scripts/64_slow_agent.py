"""Trains the agent behind "why is this car slow?" on this laptop and compares it. No GPU.

    python scripts/64_slow_agent.py choose   three seeds on 2018 to 2022, compared on 2023: copying against reinforcement learning. Saves the networks to f1data and results/slow_choice.json
    python scripts/64_slow_agent.py export   the two networks for the website, and 200 cases with Python's answers to test the browser with
    python scripts/64_slow_agent.py check    the unseen races, the three of the app and real events. Writes results/slow_check.json
"""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import agent as A
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import slow as S

CASES, MODELS, SEEDS = g.DATA / "shared" / "slow", g.DATA / "models" / "slow", (0, 1, 2)
NONE = F.CAUSES.index("not enough evidence")


def load(files):
    z = [np.load(f) for f in files]
    race = np.concatenate([[f.stem] * len(q["cause"]) for f, q in zip(files, z)])
    return A.Cases(*(np.concatenate([q[k] for q in z]) for k in ("x", "can", "cause", "also"))), race, np.concatenate([q["size"] for q in z])


def years(*ys):
    return [f for y in ys for f in sorted(CASES.glob(f"{y}-*.npz")) if f.stem not in [r for v in S.RACES.values() for r in v]]


def ranged(v, race, rounds=4000):
    """Average over races, with a 95% range from resampling races."""
    v = np.asarray(v, float)
    m = np.array([v[race == r].mean() for r in sorted(set(race))])
    s = m[np.random.default_rng(0).integers(len(m), size=(rounds, len(m)))].mean(1)
    return dict(value=round(float(m.mean()), 3), low=round(float(np.quantile(s, 0.025)), 3), high=round(float(np.quantile(s, 0.975)), 3))


def write(name, data):
    (g.ROOT / "results" / name).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(data, indent=None))


def one_seed(seed):
    torch.set_num_threads(2)
    began = time.time()
    c, _, _ = load(years(2018, 2019, 2020, 2021, 2022))
    v, race, _ = load(years(2023))
    namer = A.train_namer(c, seed)
    copy = A.train_copy(namer, c, seed)
    better = A.improve(copy, namer, c, seed)
    MODELS.mkdir(parents=True, exist_ok=True)
    torch.save(dict(namer=namer.state_dict(), copy=copy.state_dict(), better=better.state_dict()), MODELS / f"seed-{seed}.pt")
    r = {k: A.reward(p, namer, v).numpy() for k, p in (("copy", copy), ("better", better))}
    o = {k: A.run(p, namer, v) for k, p in (("copy", copy), ("better", better))}
    every = A.right(A.names(namer, v, torch.ones(len(v), A.K)), v).float().mean()
    return dict(seed=seed, seconds=round(time.time() - began), cases=len(c), **{f"{k}_reward": ranged(x, race) for k, x in r.items()}, gain=ranged(r["better"] - r["copy"], race),
                **{f"{k}_right": round(float(A.right(p, v).float().mean()), 3) for k, (_, p) in o.items()}, **{f"{k}_checks": round(float(q.sum(1).mean()), 2) for k, (q, _) in o.items()},
                all_checks_right=round(float(every), 3))


def nets(seed, picker):
    d = torch.load(MODELS / f"seed-{seed}.pt", weights_only=True)
    a, b = A.Small(len(F.CAUSES)), A.Small(A.K + 1)
    a.load_state_dict(d["namer"])
    b.load_state_dict(d[picker])
    return a.eval(), b.eval()


def trees(c):
    """A decision tree on all readings, one for each depth from 1 to 6. A path of that length opens at most as many checks."""
    x = np.concatenate([c.x[:, : F.START].numpy(), (c.x[:, F.START :] * c.can[:, A.OWNER]).numpy(), c.can.numpy()], 1)
    return {k: DecisionTreeClassifier(max_depth=k, min_samples_leaf=50, random_state=0).fit(x, c.cause.numpy()) for k in range(1, 7)}


def tree_right(t, c):
    x = np.concatenate([c.x[:, : F.START].numpy(), (c.x[:, F.START :] * c.can[:, A.OWNER]).numpy(), c.can.numpy()], 1)
    q = t.predict(x)
    return (q == c.cause.numpy()) | (q == c.also.numpy())


def real(race, namer, picker):
    """The agent on the real events of one race."""
    z = np.load(CASES / "real" / f"{race}.npz")
    q = A.Cases(z["x"], z["can"], z["cause"])
    opened, p = A.run(picker, namer, q)
    ok, kind = A.right(p, q).numpy(), np.array([F.CAUSES[i] for i in z["cause"]])
    every = A.right(A.names(namer, q, torch.ones(len(q), A.K)), q).numpy()
    said = np.array([F.CAUSES[i] for i in p.argmax(1)])
    return dict(slow_laps=int(z["slow_laps"]), events=len(q), right=round(float(ok.mean()), 3), all_ten_checks_right=round(float(every.mean()), 3),
                checks=round(float(opened.sum(1).mean()), 2),
                average_over_causes=round(float(np.mean([ok[kind == k].mean() for k in sorted(set(kind))])), 3),
                by_cause={k: dict(events=int((kind == k).sum()), right=round(float(ok[kind == k].mean()), 3), all_ten_checks_right=round(float(every[kind == k].mean()), 3),
                                  usually_said=max(sorted(set(said[kind == k])), key=lambda v: (said[kind == k] == v).sum())) for k in sorted(set(kind))})


def compared(c, race, namer, picker, copy, forest):
    """How often each way names the cause after 1 to 6 checks, and when the agent stops by itself."""
    def share(q):
        return round(float(q.float().mean()), 3)

    out = {}
    for k in range(1, 7):
        out[str(k)] = dict(agent=share(A.right(A.run(picker, namer, c, k, False)[1], c)), copy=share(A.right(A.run(copy, namer, c, k, False)[1], c)),
                           plan_order=share(A.right(A.names(namer, c, A.fixed(c, k, list(range(A.K)))), c)), random_order=share(A.right(A.names(namer, c, A.fixed(c, k)), c)),
                           decision_tree=round(float(tree_right(forest[k], c).mean()), 3))
    opened, p = A.run(picker, namer, c)
    said, is_none = p.argmax(1) == NONE, c.cause == NONE
    ok, k = A.right(p, c), max(1, round(float(opened.sum(1).mean())))
    plan = A.right(A.names(namer, c, A.fixed(c, k, list(range(A.K)))), c).numpy()
    return dict(cases=len(c), after=out, all_checks=share(A.right(A.names(namer, c, torch.ones(len(c), A.K)), c)),
                on_its_own=dict(right=ranged(ok.numpy(), race), checks=round(float(opened.sum(1).mean()), 2),
                                better_than_tree=ranged(ok.numpy().astype(float) - tree_right(forest[k], c), race), better_than_plan_order=ranged(ok.numpy().astype(float) - plan, race),
                                compared_after=k),
                not_enough_evidence=dict(said=share(said), said_and_true=share(is_none[said]) if said.any() else None, true=share(is_none),
                                         true_and_said=share(said[is_none]) if is_none.any() else None))


def export():
    """The networks with 4 decimals, and what they answer on 100 artificial faults of unseen races and 100 real laps of the app."""
    choice = json.loads((g.ROOT / "results" / "slow_choice.json").read_text(encoding="utf-8"))
    two = nets(choice["middle_seed"], choice["picker"])
    for n in two:
        for p in n.parameters():
            p.data = torch.tensor(np.round(p.detach().double().numpy(), 4), dtype=torch.float64)
    layers = [[dict(w=v.weight.detach().numpy().ravel().round(4).tolist(), b=v.bias.detach().numpy().round(4).tolist()) for v in (n.a, n.b, n.c)] for n in two]
    brain = dict(checks=F.CHECKS, causes=F.CAUSES, opening=F.START, hidden=A.HIDDEN, namer=layers[0], picker=layers[1])
    (g.ROOT / "web" / "public" / "data" / "slow-agent.json").write_text(json.dumps(brain, separators=(",", ":")), encoding="utf-8", newline="\n")
    made, _, _ = load([CASES / f"{r}.npz" for r in S.RACES["unseen"]])
    x, can = [made.x.numpy()], [made.can.numpy()]
    for r in S.RACES["app"]:
        z = np.load(CASES / "real" / f"{r}.npz")
        x, can = [*x, z["x"]], [*can, z["can"]]
    rng, out, cut = np.random.default_rng(4), [], len(made)
    x, can = np.concatenate(x).astype(float).round(2), np.concatenate(can)
    at = np.r_[rng.choice(cut, 100, False), cut + rng.choice(len(x) - cut, 100, False)]
    c = A.Cases(x[at], can[at], np.zeros(200))
    c.x, c.can = torch.tensor(x[at]), torch.tensor(can[at], dtype=torch.float64)
    opened, p = A.run(two[1], two[0], c)
    for i in range(200):
        out.append(dict(x=x[at[i]].tolist(), can=[int(v) for v in can[at[i]]], opened=[int(k) for k in torch.nonzero(opened[i])[:, 0]],
                        cause=int(p[i].argmax()), chance=round(float(p[i].max()), 5)))
    (g.ROOT / "results" / "slow_browser_cases.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print("networks and 200 cases written")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export()
    if sys.argv[1] == "choose":
        with ProcessPoolExecutor(3) as ex:
            seeds = list(ex.map(one_seed, SEEDS))
        middle = sorted(seeds, key=lambda s: s["gain"]["value"])[1]
        pick = "better" if middle["gain"]["low"] > 0 else "copy"
        write("slow_choice.json", dict(train="2018 to 2022", chosen_on="2023", cost_of_a_check=A.COST, seeds=seeds,
                                    middle_seed=middle["seed"], picker=pick,
                                    real_events_of_the_development_races={r: real(r, *nets(middle["seed"], pick)) for r in S.RACES["develop"]}))
    if sys.argv[1] == "check":
        choice = json.loads((g.ROOT / "results" / "slow_choice.json").read_text(encoding="utf-8"))
        namer, picker = nets(choice["middle_seed"], choice["picker"])
        _, copy = nets(choice["middle_seed"], "copy")
        forest = trees(load(years(2018, 2019, 2020, 2021, 2022))[0])
        out = dict(seed=choice["middle_seed"], picker=choice["picker"])
        for group in ("unseen", "app"):
            files = [CASES / f"{r}.npz" for r in S.RACES[group] if (CASES / f"{r}.npz").exists()]
            c, race, size = load(files)
            single = c.cause == c.also
            out[group] = dict(races=[f.stem for f in files],
                              fault_sizes_seen=compared(c[single & torch.tensor(size == "train")], race[single.numpy() & (size == "train")], namer, picker, copy, forest),
                              fault_sizes_never_seen=compared(c[single & torch.tensor(size == "held out")], race[single.numpy() & (size == "held out")], namer, picker, copy, forest),
                              tyre_wear_and_traffic_together=compared(c[~single], race[~single.numpy()], namer, picker, copy, forest))
            if group == "app":
                out[group]["by_race"] = {r: compared(c[single & torch.tensor(race == r)], race[single.numpy() & (race == r)], namer, picker, copy, forest)["on_its_own"]
                                         for r in sorted(set(race))}
        out["real_events"] = {r: real(r, namer, picker) for r in S.RACES["unseen"] + S.RACES["app"]}
        write("slow_check.json", out)
