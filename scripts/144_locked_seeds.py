"""How often would a verdict of the locked test change if its 95% range were drawn again with other seeds? A note only: it changes no verdict. Written before any result of 2026 was seen.

    python scripts/144_locked_seeds.py 2026        every feature with 1,000 other seeds, to results/locked_2026_seeds.json
    python scripts/144_locked_seeds.py 2025        the same for the rehearsal, from the tables of the app

Only the drawing is repeated. The scores, the models and the cases stay the same. With the seed of the test, every range has to come out exactly as in the test, otherwise this stops.
"""

import importlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
L = importlib.import_module("140_locked_test")
SEEDS = 1000


def wins(label, chance, groups):
    """For every two weekends: how often a yes of the one is ranked above a no of the other. The AUC of any draw of weekends follows from this."""
    label, chance = np.asarray(label) == 1, np.asarray(chance, float)
    yes, no = [chance[g][label[g]] for g in groups], [chance[g][~label[g]] for g in groups]
    w = np.array([[np.sum(a[:, None] > b[None]) + 0.5 * np.sum(a[:, None] == b[None]) for b in no] for a in yes], float)
    return w, np.array([len(a) for a in yes], float), np.array([len(b) for b in no], float)


def drawn(rng, k, rounds):
    """How often each of k weekends is in each draw."""
    i = rng.integers(0, k, (rounds, k))
    return np.stack([(i == j).sum(1) for j in range(k)], 1).astype(float)


def aucs(c, of):
    w, yes, no = of
    with np.errstate(invalid="ignore", divide="ignore"):
        return ((c @ w) * c).sum(1) / ((c @ yes) * (c @ no))


def valid(c, of):
    return ((c @ of[1]) > 0) & ((c @ of[2]) > 0)


REDRAW = []  # (the figures as the score returned them, a function that gives them for another seed)


def record():
    """The functions that draw a range also keep what they drew it from."""
    P, B, H, R1 = (importlib.import_module(n) for n in ("130_round2_part3", "120_round2_part2", "82_chain_checks", "63_incident_checks"))

    def mean(module):
        old = module.ranged

        def new(v, digits=4):
            out, v = old(v, digits), np.asarray(v, float)

            def again(seed):
                s = v[np.random.default_rng(seed).integers(0, len(v), (module.ROUNDS, len(v)))].mean(1)
                return dict(zip(("low", "high"), (round(float(q), digits) for q in np.quantile(s, [0.025, 0.975]))))

            REDRAW.append((out, again))
            return out

        module.ranged = new

    def share(out, hit, n, said, rounds):
        def again(seed):
            i = np.random.default_rng(seed).integers(0, len(n), (rounds, len(n)))
            low, high = np.quantile(hit[i].sum(1) / n[i].sum(1), [0.025, 0.975])
            return dict(low=round(float(low), 3), high=round(float(high), 3), holds=bool(low <= said <= high))

        REDRAW.append((out, again))

    mean(P)
    mean(B)
    old_seventy, old_turning, old_weekends = H.seventy, B.turning_figures, R1.over_weekends

    def seventy(p, y, race):
        out, k = old_seventy(p, y, race), (p >= 0.6) & (p < 0.8)
        import pandas as pd
        q = pd.DataFrame(dict(race=np.asarray(race)[k], y=y[k])).groupby("race").y.agg(["sum", "size"]).to_numpy(float)
        share(out, q[:, 0], q[:, 1], float(p[k].mean()), H.ROUNDS)
        return out

    def turning(d):
        loss, out = old_turning(d)
        q = d[(d.p >= 0.6) & (d.p < 0.8)]
        r = q.groupby(["year", "event"]).won.agg(["sum", "size"]).to_numpy(float)
        share(out["seventy"]["as_it_was"], r[:, 0], r[:, 1], q.p.mean(), B.ROUNDS)
        return loss, out

    def weekends(d, f):
        out, first = old_weekends(d, f), not REDRAW
        if first:  # the model against the usual outcome; the other figure of the page decides nothing
            groups = list(d.groupby("weekend").indices.values())
            a, b = (wins(d.penalty, d[k], groups) for k in ("model", "usual"))

            def again(seed):
                c = drawn(np.random.default_rng(seed), len(groups), R1.ROUNDS // 5)
                v = aucs(c, a) - aucs(c, b)
                return dict(low=round(float(np.nanquantile(v, 0.025)), 3), high=round(float(np.nanquantile(v, 0.975)), 3))

            REDRAW.append((out, again))
        return out

    H.seventy, B.turning_figures, R1.over_weekends = seventy, turning, weekends

    def telemetry(d, rounds=10_000):
        out, groups = old_telemetry(d, rounds), list(d.groupby("weekend").indices.values())
        a, b = (wins(d.penalty, d[k], groups) for k in ("text plus telemetry", "text only"))

        def again(seed):
            c = drawn(np.random.default_rng(seed), len(groups), rounds + rounds // 2)
            c = c[valid(c, a)][:rounds]
            assert len(c) == rounds
            low, high = np.percentile(aucs(c, a) - aucs(c, b), [2.5, 97.5])
            return dict(low=round(float(low), 4), high=round(float(high), 4), above=bool(low > 0))

        REDRAW.append((out["better_than"]["text only"], again))
        return out

    old_telemetry, L.telemetry_gain = L.telemetry_gain, telemetry

    def mistakes(d, M, rng_np):
        out = old_mistakes(d, M, rng_np)
        R = importlib.import_module("113_round2_mistakes")
        rule = json.loads(R.CHOICE.read_text(encoding="utf-8"))["rule"]
        clear, noted, race = np.array([M.strength(x, rule) for x in d.to_dict("records")]), (d.label == "noted").to_numpy(), d.event.to_numpy()
        groups = [np.flatnonzero(race == k) for k in np.unique(race)]
        a, b = wins(noted, clear, groups), wins(noted, d.loss.to_numpy(), groups)

        def again(seed):
            c = drawn(np.random.default_rng(seed), len(groups), 4000)
            c = c[valid(c, a)]
            return dict(above=bool(np.quantile(aucs(c, a) - aucs(c, b), 0.025) > 0))

        out["also"] = Held(out["also"])
        REDRAW.append((out["also"], again))
        return out

    old_mistakes, L.judged_mistakes = L.judged_mistakes, mistakes


class Held(dict):
    """The further conditions of the mistake finder. One of them comes from a range."""

    def update(self, new):
        if "above" in new:
            self["sorts_better_than_the_loss"] = new["above"]


def decided(name, r):
    """The verdict from the ranges as they stand now, with the further conditions that follow from a range."""
    also = r["also"]
    if name == "forecast":
        also["knowing_the_tyres_helps"] = r["with_tyres_better_by"]["low"] > 0
    if name == "progress" and r["cases"]:
        also["also_without_monaco_2025"] = L.holds("progress", r["without_monaco_2025"])
    if name == "development":
        also["also_without_monaco_2025"] = all(r["without_monaco_2025"][f"better_than_{k}"]["low"] > 0 for k in L.RULES[name]["better"])
    if name in ("turning", "overtake"):
        also["chances_of_60_to_80_hold"] = r["seventy"]["holds"]
    if name == "telemetry":
        also["range_above_0"] = r["better_than"]["text only"]["above"]
    return L.verdict(name, r)


def one(name, year):
    record()
    r = L.SCORES[name](year)
    first, official = json.dumps(r, sort_keys=True), L.verdict(name, r)
    if not REDRAW or official.startswith("too few") or "never" in L.RULES[name]:
        return dict(verdict=official, seeds=0, why="no range decides it" if not official.startswith("too few") else "too few cases, whatever the range")
    count, lows = {}, {k: [] for k in L.RULES[name]["better"]}
    for seed in range(SEEDS + 1):
        for out, again in REDRAW:
            out.update(again(seed))
        said = decided(name, r)
        if seed == 0:
            for q in r["better_than"].values():
                q.pop("above", None)
            assert json.dumps(r, sort_keys=True) == first and said == official, f"{name}: the seed of the test does not give the range of the test"
            continue
        count[said] = count.get(said, 0) + 1
        for k in lows:
            lows[k].append(r["better_than"][k]["low"])
    return dict(verdict=official, seeds=SEEDS, changed=SEEDS - count.get(official, 0), verdicts=count, low_end={k: dict(lowest=min(v), highest=max(v)) for k, v in lows.items() if v})


def main():
    if sys.argv[1] == "one":
        print("RESULT" + json.dumps(one(sys.argv[2], int(sys.argv[3]))))
        return
    year = int(sys.argv[1])
    root = Path(json.loads((HERE.parent / "configs" / "data.json").read_text(encoding="utf-8"))["data_dir"]).expanduser()
    env = L.environment(root, year) if year > 2025 else {**os.environ, "F1_LAST": str(year), "PYTHONUTF8": "1", "PYTHONWARNINGS": "ignore"}
    official = json.loads((HERE.parent / "results" / f"locked_{year}{'' if year > 2025 else '_rehearsal'}.json").read_text(encoding="utf-8"))["features"]

    def ask(name):
        q = subprocess.run([sys.executable, __file__, "one", name, str(year)], env=env, cwd=HERE.parent, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
        if q.returncode:
            raise RuntimeError(f"{name}: {q.stderr[-1500:]}")
        r = json.loads(q.stdout.split("RESULT")[1])
        assert r["verdict"] == official[name]["verdict"], f"{name}: another verdict than in the test"
        return r

    names = [k for k in L.RULES if year > 2025 or k != "mistakes"]  # its laps for 2025 alone were never fetched for the app
    with ThreadPoolExecutor(int(os.environ.get("TASKS", 3))) as ex:
        out = dict(zip(names, ex.map(ask, names)))
    (HERE.parent / "results" / f"locked_{year}_seeds.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for k, r in out.items():
        print(k, r["verdict"], "changed", r.get("changed"), "of", r["seeds"], r.get("low_end", r.get("why")), flush=True)


if __name__ == "__main__":
    main()
