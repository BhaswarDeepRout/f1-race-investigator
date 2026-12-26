"""What a slow lap looks like when the timing data does not explain it: three readers compared in exactly the set-up of the page.

    python scripts/68_slow_looks.py cases    adds the age of the tyres on the good laps to every artificial fault, which the page's rules need
    python scripts/68_slow_looks.py check    chooses the reader and the certainty on 2023, then scores them on the unseen races and the app's. Writes results/slow_looks.json
    python scripts/68_slow_looks.py export   the chosen reader for the website, and 200 cases with Python's answers
"""

import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import agent as A
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import looks as K
from f1ri import slow as S

M = importlib.import_module("64_slow_agent")
CASES, OUT = M.CASES, M.CASES / "ages"


def ages(f):
    """Middle age of the tyres on the good laps, for the lap that each fault was put into."""
    z, race = np.load(f), None if f.stem[:4].isdigit() and f.stem not in [r for v in S.RACES.values() for r in v] else f.stem
    y, e = S.key_of(race) if race else (int(f.stem[:4]), f.stem[5:])
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.year == y) & (laps.event == e) & (laps.session == "Race")]
    have = None
    if race is None:
        p = np.load(g.DATA / "points" / str(y) / f"{e}.npz")
        have = {(str(a), int(b)) for a, b in zip(p["driver"], p["lap"])}
    table = S.loss_table(laps, have=have)
    life, good = {(r.drv, r.lap): r.life for r in table.itertuples()}, {(r.drv, int(r.lap)): r for r in table.itertuples()}
    np.save(OUT / f"{f.stem}.npy", np.array([F.age_of(good[d, int(n)], life) for d, n in zip(z["driver"], z["lap"])]))
    return f.stem


def load(files):
    """Only the kinds of fault that can reach the network on the page, with what the page's rules leave out."""
    c, race, size = M.load(files)
    age = np.concatenate([np.load(OUT / f"{f.stem}.npy") for f in files])
    keep = np.isin(c.cause.numpy(), K.KINDS) & (c.cause == c.also).numpy()
    x = c.x.numpy()
    out = K.left_out(x[:, F.START] * 30, age)
    i = np.flatnonzero(keep)
    return x[i], c.can.numpy()[i], c.cause.numpy()[i], out[i], race[i], size[i]


def grown():
    x, can, cause, _, _, _ = load(M.years(2018, 2019, 2020, 2021, 2022))
    return DecisionTreeClassifier(max_depth=6, min_samples_leaf=50, random_state=0).fit(K.columns(x, can), cause)


def network():
    choice = json.loads((g.ROOT / "results" / "slow_choice.json").read_text(encoding="utf-8"))
    return M.nets(choice["middle_seed"], choice["picker"])


def readers(tree, nets, d):
    x, can, cause, out, _, _ = d
    opened, p = A.run(nets[1], nets[0], A.Cases(x, can, cause), start=F.FIRST, out=out)
    q = np.zeros((len(x), len(F.CAUSES)))
    q[:, tree.classes_] = tree.predict_proba(K.columns(x, can))
    asked = K.asked(tree, K.columns(x, can))
    return dict(rule=(K.by_rule(x, can, out), None), tree=(K.without(q, out), asked), network=(p.numpy(), opened.sum(1).numpy() - len(F.FIRST)))


def score(p, d, limit, more=None):
    cause, race = d[2], d[4]
    top, said = p.argmax(1), (p.max(1) >= limit) & (p.argmax(1) != K.NONE)
    r = dict(cases=len(cause), right=round(float((top == cause).mean()), 3), says_something=round(float(said.mean()), 3),
             right_when_it_does=round(float((top == cause)[said].mean()), 3) if said.any() else None)
    if more is not None:
        r["checks_after_the_four"] = round(float(np.mean(more)), 2)
    r["kinds"] = {F.CAUSES[k]: dict(cases=int((cause == k).sum()), said=int(((top == k) & said).sum()), right=int(((top == k) & said & (cause == k)).sum())) for k in K.KINDS if k != K.NONE}
    return r, race


def tables(tree):
    """The tree for the website: for every question its column and limit and where to go on, and at every place how often each kind was there in training."""
    t = tree.tree_
    v = t.value[:, 0] / t.value[:, 0].sum(1, keepdims=True)
    return [dict(f=int(t.feature[i]), t=round(float(t.threshold[i]), 6), l=int(t.children_left[i]), r=int(t.children_right[i]), v=[round(float(a), 5) for a in v[i]]) for i in range(t.node_count)]


def export():
    rule, tree = json.loads((g.ROOT / "results" / "slow_looks.json").read_text(encoding="utf-8")), grown()
    assert rule["reader"] == "tree"
    brain = dict(limit=rule["limit"], start=[F.NAMES.index(k) for k in F.FIRST], checks=F.CHECKS, causes=F.CAUSES, opening=F.START, kinds=tree.classes_.tolist(), nodes=tables(tree))
    (g.ROOT / "web" / "public" / "data" / "slow-reader.json").write_text(json.dumps(brain, separators=(",", ":")), encoding="utf-8", newline="\n")

    def read(x, can, out):
        c, p = K.columns(x, can), np.zeros((len(x), len(F.CAUSES)))
        p[:, tree.classes_] = tree.predict_proba(c)
        p = K.without(p, out)
        return p, np.where(p.max(1) >= rule["limit"], p.argmax(1), K.NONE), K.asked(tree, c)

    page, real = {}, []
    for r in S.RACES["app"]:
        laps = json.loads((g.ROOT / "web" / "public" / "data" / "races" / f"{r}-slow.json").read_text(encoding="utf-8"))["laps"]
        rest = [q for q in laps if not q["facts"]]
        x, can, out = np.array([q["x"] for q in rest]), np.array([q["can"] for q in rest]), np.array([[k in q["out"] for k in range(len(F.CAUSES))] for q in rest])
        _, a, _ = read(x, can, out)
        first = [q["facts"][0] for q in laps if q["facts"]]
        page[r] = dict(slow_laps=len(laps), facts=len(first), by_fact={k: first.count(k) for k in F.FACTS if k in first},
                       looks_like={F.CAUSES[k]: int((a == k).sum()) for k in sorted(set(a)) if k != K.NONE},
                       says_something=int((a != K.NONE).sum()), only_differences=int((a == K.NONE).sum()), left_out_but_said=int(out[np.arange(len(a)), a].sum()))
        real += list(zip(x, can, out))
    M.write("slow_page_check.json", dict(limit=rule["limit"], app_races=page))
    x, can, _, out, _, _ = load([CASES / f"{r}.npz" for r in S.RACES["unseen"]])
    rng = np.random.default_rng(4)
    some = [(x[i], can[i], out[i]) for i in rng.choice(len(x), 100, False)] + [real[i] for i in rng.choice(len(real), 100, False)]
    x, can, out = (np.array([q[k] for q in some]) for k in range(3))
    x = x.astype(float).round(2)
    p, a, n = read(x, can, out)
    rows = [dict(x=x[i].tolist(), can=[int(v) for v in can[i]], out=np.flatnonzero(out[i]).tolist(), answer=int(a[i]), chance=round(float(p[i].max()), 4),
                 asked=int(n[i])) for i in range(200)]
    (g.ROOT / "results" / "slow_browser_cases.json").write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export()
    if sys.argv[1] == "cases":
        OUT.mkdir(exist_ok=True)
        with ProcessPoolExecutor(5) as ex:
            print(len(list(ex.map(ages, [f for f in sorted(CASES.glob("*.npz"))]))), "races")
    if sys.argv[1] == "check":
        tree, nets = grown(), network()
        d = load(M.years(2023))
        p = {k: v[0] for k, v in readers(tree, nets, d).items()}
        ok = {k: (v.argmax(1) == d[2]).astype(float) for k, v in p.items()}
        gains = {f"{a} minus {b}": M.ranged(ok[a] - ok[b], d[4]) for a, b in (("tree", "rule"), ("network", "tree"), ("network", "rule"))}
        best = "tree" if gains["tree minus rule"]["low"] > 0 else "rule"
        best = "network" if gains[f"network minus {best}"]["low"] > 0 else best
        q, table = p[best], {}
        for k in range(50, 100, 5):
            table[str(k)] = {a: b for a, b in score(q, d, k / 100)[0].items() if a in ("says_something", "right_when_it_does")}
        enough = [int(k) for k, v in table.items() if v["right_when_it_does"] is not None and v["right_when_it_does"] >= 0.8]
        limit = (min(enough) if enough else 95) / 100
        out = dict(chosen_on="artificial faults of 2023", right_on_2023={k: round(float(v.mean()), 3) for k, v in ok.items()}, gains=gains, reader=best, by_limit=table, limit=limit)
        for group in ("unseen", "app"):
            files = [CASES / f"{r}.npz" for r in S.RACES[group] if (CASES / f"{r}.npz").exists()]
            e = load(files)
            found = readers(tree, nets, e)
            out[group] = {k: score(v[0], e, limit, v[1])[0] for k, v in found.items()}
            out[group]["by_size"] = {s: score(found[best][0][e[5] == s], [v[e[5] == s] for v in e], limit)[0] for s in ("train", "held out")}
            out[group]["by_race"] = {r: score(found[best][0][e[4] == r], [v[e[4] == r] for v in e], limit)[0] for r in sorted(set(e[4]))}
        M.write("slow_looks.json", out)
