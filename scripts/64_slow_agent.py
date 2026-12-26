"""Trains the agent behind "why is this car slow?" on this laptop and compares it. No GPU.

    python scripts/64_slow_agent.py choose   three seeds on 2018 to 2022, compared on 2023: copying against reinforcement learning. Saves the networks to f1data and results/slow_choice.json
    python scripts/64_slow_agent.py limit    how sure the network must be to name a cause, and where the agent starts, on real laps of the development races. Writes results/slow_limit.json
    python scripts/64_slow_agent.py page     what the page says in each race: facts of the timing data, causes named by the network, and "not enough evidence". Writes results/slow_page_check.json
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


def alone(race, namer, picker, start):
    """The network alone on real laps with a known cause, with ruled-out causes taken away. Every cause counts equally."""
    z = np.load(CASES / "real" / f"{race}.npz")
    q = A.Cases(z["x"], z["can"], z["cause"])
    _, p = A.run(picker, namer, q, start=start, out=z["out"])
    return p, z["cause"]


def equally(ok, cause):
    v = [ok[cause == k].mean() for k in sorted(set(cause))]
    return round(float(np.mean(v)), 3) if v else None


def limit():
    choice = json.loads((g.ROOT / "results" / "slow_choice.json").read_text(encoding="utf-8"))
    namer, picker = nets(choice["middle_seed"], choice["picker"])
    out = dict(needed=0.75, chosen_on=S.RACES["develop"], starts={})
    for name, start in (("nothing open", ()), ("timing checks open", F.FIRST)):
        runs = {r: alone(r, namer, picker, start) for r in S.RACES["develop"]}
        table = {}
        for k in range(50, 100, 5):
            said = {r: (A.answers(p, k / 100).numpy(), c) for r, (p, c) in runs.items()}
            table[str(k)] = {r: dict(named=int((a != NONE).sum()), right=equally((a == c)[a != NONE], c[a != NONE])) for r, (a, c) in said.items()}
        enough = [int(k) for k, v in table.items() if all(q["right"] is not None and q["right"] >= 0.75 for q in v.values())]
        right = {r: equally(p.argmax(1).numpy() == c, c) for r, (p, c) in runs.items()}
        out["starts"][name] = dict(right_without_a_limit=right, average=round(float(np.mean(list(right.values()))), 3), by_limit=table, lowest_enough=min(enough) if enough else None)
    a, b = (out["starts"][k]["average"] for k in ("nothing open", "timing checks open"))
    used = "timing checks open" if b >= a else "nothing open"
    found = out["starts"][used]["lowest_enough"]
    write("slow_limit.json", out | dict(start=used, rule_met=found is not None, limit=(found or 95) / 100))


def page():
    """Counts for every slow lap of the app, and the network's own score where the truth is known without it."""
    choice, rule = (json.loads((g.ROOT / "results" / f"{n}.json").read_text(encoding="utf-8")) for n in ("slow_choice", "slow_limit"))
    namer, picker = nets(choice["middle_seed"], choice["picker"])
    start = F.FIRST if rule["start"] == "timing checks open" else ()
    out = dict(limit=rule["limit"], start=rule["start"], app_races={}, network_alone_on_real_laps={}, network_on_artificial_faults={})
    for r in S.RACES["app"]:
        laps = json.loads((g.ROOT / "web" / "public" / "data" / "races" / f"{r}-slow.json").read_text(encoding="utf-8"))["laps"]
        rest = [q for q in laps if not q["facts"]]
        gone = np.array([[k in q["out"] for k in range(len(F.CAUSES))] for q in rest])
        opened, p = A.run(picker, namer, A.Cases([q["x"] for q in rest], [q["can"] for q in rest], [0] * len(rest)), start=start, out=gone)
        a = A.answers(p, rule["limit"]).numpy()
        first = [q["facts"][0] for q in laps if q["facts"]]
        out["app_races"][r] = dict(slow_laps=len(laps), facts=len(first), by_fact={k: first.count(k) for k in F.FACTS if k in first}, named=int((a != NONE).sum()),
                                   named_causes={F.CAUSES[k]: int((a == k).sum()) for k in sorted(set(a)) if k != NONE}, not_enough_evidence=int((a == NONE).sum()),
                                   named_although_ruled_out=int(gone[np.arange(len(a)), a].sum()))
    # Without being told the facts, so that the score says something about the network. The facts themselves are true by the rule that defines them.
    for r in S.RACES["unseen"] + S.RACES["app"]:
        p, c = alone(r, namer, picker, ())
        a = A.answers(p, rule["limit"]).numpy()
        out["network_alone_on_real_laps"][r] = dict(laps=len(c), named=int((a != NONE).sum()), right_when_named=round(float((a == c)[a != NONE].mean()), 3) if (a != NONE).any() else None,
                                                    traffic=dict(laps=int((c == 1).sum()), named=int(((a != NONE) & (c == 1)).sum()), right=int(((a == c) & (c == 1)).sum())))
    hidden = [k for k, v in enumerate(F.CAUSES) if v not in F.FACTS and k != NONE]  # causes that the timing data cannot show
    for group in ("unseen", "app"):
        c, _, size = load([CASES / f"{r}.npz" for r in S.RACES[group] if (CASES / f"{r}.npz").exists()])
        c = c[torch.tensor((size == "held out") & np.isin(c.cause.numpy(), hidden))]
        _, p = A.run(picker, namer, c, start=start)
        a = A.answers(p, rule["limit"])
        said = a != NONE
        out["network_on_artificial_faults"][group] = dict(cases=len(c), named=round(float(said.float().mean()), 3), right_when_named=round(float((a == c.cause)[said].float().mean()), 3))
    write("slow_page_check.json", out)


def export():
    """The networks with 4 decimals, and what they answer on 100 artificial faults of unseen races and 100 real laps of the app."""
    choice = json.loads((g.ROOT / "results" / "slow_choice.json").read_text(encoding="utf-8"))
    two = nets(choice["middle_seed"], choice["picker"])
    for n in two:
        for p in n.parameters():
            p.data = torch.tensor(np.round(p.detach().double().numpy(), 4), dtype=torch.float64)
    layers = [[dict(w=v.weight.detach().numpy().ravel().round(4).tolist(), b=v.bias.detach().numpy().round(4).tolist()) for v in (n.a, n.b, n.c)] for n in two]
    rule = json.loads((g.ROOT / "results" / "slow_limit.json").read_text(encoding="utf-8"))
    start = list(F.FIRST) if rule["start"] == "timing checks open" else []
    brain = dict(limit=rule["limit"], start=[F.NAMES.index(k) for k in start], checks=F.CHECKS, causes=F.CAUSES, opening=F.START, hidden=A.HIDDEN, namer=layers[0], picker=layers[1])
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
    gone = np.random.default_rng(6).random((200, len(F.CAUSES))) < 0.25  # any causes may be ruled out, except "not enough evidence"
    gone[:, NONE] = False
    opened, p = A.run(two[1], two[0], c, start=start, out=gone)
    a = A.answers(p, rule["limit"])
    for i in range(200):
        out.append(dict(x=x[at[i]].tolist(), can=[int(v) for v in can[at[i]]], opened=[int(k) for k in torch.nonzero(opened[i])[:, 0]],
                        out=np.flatnonzero(gone[i]).tolist(), cause=int(p[i].argmax()), answer=int(a[i]), chance=round(float(p[i].max()), 5)))
    (g.ROOT / "results" / "slow_browser_cases.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print("networks and 200 cases written")


if __name__ == "__main__":
    if sys.argv[1] in ("export", "limit", "page"):
        dict(export=export, limit=limit, page=page)[sys.argv[1]]()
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
