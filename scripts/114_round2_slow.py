"""Round 2 of "why is this car slow?": the reader also learns from real laps that race control noted as a spin or a car off the track.

    python scripts/114_round2_slow.py choose   2018 to 2023 only. Writes results/round2_slow_choice.json
    python scripts/114_round2_slow.py check    the noted laps of 2024 and 2025 and the unseen artificial faults, once. Writes results/slow_check_2.json
"""

import importlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import looks as K
from f1ri import noted as D
from f1ri import text as t

Q = importlib.import_module("68_slow_looks")
APP = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
CHOICE, MISTAKE, WEIGHTS = g.ROOT / "results" / "round2_slow_choice.json", F.CAUSES.index("driver mistake"), (0, 1, 3, 10, 30)


def real(name):
    """Slow laps that the timing data does not explain, as the page sees them. `noted` is True where race control wrote that the car spun or left the track."""
    d = pd.read_pickle(D.OUT / f"seen-{name}.pkl")
    d = d[[isinstance(f, list) and not f for f in d.facts]].reset_index(drop=True)
    x, can = np.stack(d.x).astype(np.float32), np.stack(d.can).astype(np.float32)
    return d, x, can, K.left_out(x[:, F.START] * 30, d.good_age.to_numpy(float))


def grow(faults, laps, weight):
    """The decision tree of round 1, with the noted laps added as driver mistakes. A weight of 0 is the reader of round 1."""
    x, can, cause = faults[0], faults[1], faults[2]
    w = np.ones(len(x))
    if weight and len(laps[0]):
        x, can, cause = np.concatenate([x, laps[0]]), np.concatenate([can, laps[1]]), np.r_[cause, np.full(len(laps[0]), MISTAKE)]
        w = np.r_[w, np.full(len(laps[0]), float(weight))]
    return DecisionTreeClassifier(max_depth=6, min_samples_leaf=50, random_state=0).fit(K.columns(x, can), cause, sample_weight=w)


def chances(tree, x, can, out):
    p = np.zeros((len(x), len(F.CAUSES)))
    p[:, tree.classes_] = tree.predict_proba(K.columns(x, can))
    return K.without(p, out)


def limit_for(p, cause):
    """The lowest certainty from 50% on at which the reader is right in 8 of 10 cases, as in round 1."""
    for k in range(50, 100, 5):
        said = (p.max(1) >= k / 100) & (p.argmax(1) != K.NONE)
        if said.any() and (p.argmax(1) == cause)[said].mean() >= 0.8:
            return k / 100
    return 0.95


def names(p, limit):
    return (p.max(1) >= limit) & (p.argmax(1) == MISTAKE)


def choose():
    faults, spare = Q.load(Q.M.years(2018, 2019, 2020, 2021, 2022)), Q.load(Q.M.years(2023))
    d, x, can, out = real("2018-2023")
    noted, year = (d.label == "noted").to_numpy(), d.year.to_numpy()
    rows = {}
    for w in WEIGHTS:
        tree = grow(faults, (x[noted], can[noted]), w)
        q = chances(tree, spare[0], spare[1], spare[3])
        limit, said = limit_for(q, spare[2]), np.zeros(len(d), bool)
        for y in np.unique(year):  # the real laps of a season are read by a tree that has not seen them
            i = year == y
            said[i] = names(chances(grow(faults, (x[noted & ~i], can[noted & ~i]), w), x[i], can[i], out[i]), limit)
        rows[str(w)] = dict(limit=limit, faults_right=round(float((q.argmax(1) == spare[2]).mean()), 4), noted_named=round(float(said[noted].mean()), 4),
                            others_named=round(float(said[~noted].mean()), 4))
    rule = names(K.by_rule(x, can, out), 1)
    ok = [w for w in rows if rows[w]["faults_right"] >= rows["0"]["faults_right"] - 0.02]
    top = max(ok, key=lambda w: rows[w]["noted_named"] - rows[w]["others_named"])
    # Adding real laps is only worth it if it helps by more than two laps in a hundred do by chance; otherwise the reader of round 1 stays.
    best = top if rows[top]["noted_named"] - rows[top]["others_named"] - rows["0"]["noted_named"] + rows["0"]["others_named"] >= 0.05 else "0"
    data = dict(chosen_on="2018 to 2023: noted laps that timing does not explain, one season left out at a time, and the artificial faults of 2023", noted_laps=int(noted.sum()),
                other_laps=int((~noted).sum()),
                by_weight=rows, simple_rule=dict(noted_named=round(float(rule[noted].mean()), 4), others_named=round(float(rule[~noted].mean()), 4)), weight=int(best), limit=rows[best]["limit"])
    CHOICE.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(data, indent=1))


def check():
    """The reader exactly as chosen, on real laps of 2024 and 2025 and on the artificial faults of the unseen races and the app's."""
    pick = json.loads(CHOICE.read_text(encoding="utf-8"))
    faults = Q.load(Q.M.years(2018, 2019, 2020, 2021, 2022))
    _, x, can, _ = real("2018-2023")
    noted = _noted("2018-2023")
    tree = grow(faults, (x[noted], can[noted]), pick["weight"])
    d, x, can, out = real("2024-2025")
    app = np.array([(y, e) in APP for y, e in zip(d.year, d.event)])
    said = dict(reader=names(chances(tree, x, can, out), pick["limit"]), rule=names(K.by_rule(x, can, out), 1))
    something = {"reader": chances(tree, x, can, out), "rule": K.by_rule(x, can, out)}
    noted = (d.label == "noted").to_numpy()

    def one(i):
        n, o = noted & i, ~noted & i
        return dict(noted_laps=int(n.sum()), other_laps=int(o.sum()), **{f"{k}_names_noted": int((v & n).sum()) for k, v in said.items()},
                    **{f"{k}_names_others": int((v & o).sum()) for k, v in said.items()},
                    reader_names_another_kind=int(((something["reader"].max(1) >= pick["limit"]) & ~np.isin(something["reader"].argmax(1), (MISTAKE, K.NONE)) & n).sum()))

    unseen, race = ~app, np.array([f"{y} {e}" for y, e in zip(d.year, d.event)])
    i = unseen & noted
    gain = Q.M.ranged(said["reader"][i].astype(float) - said["rule"][i], race[i]) if i.any() else None
    test = Q.load([Q.CASES / f"{r}.npz" for r in Q.S.RACES["unseen"]])
    new, old = ((chances(q, test[0], test[1], test[3]).argmax(1) == test[2]).mean() for q in (tree, grow(faults, (x[:0], can[:0]), 0)))
    Q.M.write("slow_check_2.json", dict(labels="race control: spun or off track, and continued", unseen=one(unseen), named_more_often_than_by_the_rule=gain,
                                        races_with_noted_laps=len(set(race[i])),
                                        artificial_faults_right=dict(before=round(float(old), 4), now=round(float(new), 4)),
                                        app_races={r: one((d.year == y).to_numpy() & (d.event == e).to_numpy()) for (y, e), r in APP.items()}))


def _noted(name):
    return (real(name)[0].label == "noted").to_numpy()


if __name__ == "__main__":
    choose() if sys.argv[1] == "choose" else check()
