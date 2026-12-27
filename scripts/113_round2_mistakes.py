"""Round 2 of the mistake finder: its limits are set on the laps that race control noted in 2018 to 2023, each season with limits set on the others.

    python scripts/113_round2_mistakes.py measure 2018 2019 2020 2021 2022 2023   what is seen on each lap, kept outside the repo
    python scripts/113_round2_mistakes.py choose                                  Writes results/round2_mistakes_choice.json
    python scripts/113_round2_mistakes.py check                                   each season left out in turn, and the laps labelled by eye in round 1. Writes results/mistake_check_2.json
"""

import importlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import gitstore as g
from f1ri import mistakes as M
from f1ri import noted as D
from f1ri import slow as S

R1 = importlib.import_module("65_mistake_check")
LABELS = R1.LABELS
CHOICE = g.ROOT / "results" / "round2_mistakes_choice.json"
OLD = dict(lost=0.45, alone=1.8, times=4.0, slower=8.0, early=20.0, yellow=False)  # the limits of round 1
MOST = 0.10  # of the other laps may be picked


def job(a):
    return D.measure(*a)


def measure(years):
    want = pd.read_parquet(D.OUT / f"laps-{years[0]}-{years[-1]}.parquet")
    with ProcessPoolExecutor(5) as ex:
        d = pd.concat(ex.map(job, [(k, q) for k, q in want.groupby(["year", "event"])]), ignore_index=True)
    d.to_pickle(D.OUT / f"seen-{years[0]}-{years[-1]}.pkl")
    print(len(want), "laps,", len(d), "with enough telemetry", d.label.value_counts().to_dict())


def picked(d, rule):
    """Which laps pass the limits."""
    ok = (d.lost >= rule["lost"]) & (d.lost >= rule["alone"] * d.next.clip(lower=0.05)) & (d.times >= rule["times"])
    ok &= (d[["slowest", "way_out"]].min(axis=1) <= -rule["slower"]) & (d.later > -rule["early"])
    return (ok & ((d.flag == "clear") | rule["yellow"])).to_numpy()


def result(d, said):
    n = (d.label == "noted").to_numpy()
    return dict(noted=int(n.sum()), found=int((said & n).sum()), other_laps=int((~n).sum()), others_picked=int((said & ~n).sum()))


def rules():
    grid = ((0.2, 0.3, 0.45, 0.6, 0.8), (1.0, 1.3, 1.8, 2.5), (2.0, 4.0, 6.0), (0.0, 4.0, 8.0), (20.0, 60.0, 200.0), (False, True))
    return [dict(zip(("lost", "alone", "times", "slower", "early", "yellow"), v)) for v in product(*grid)]


def best(d, every):
    """The rule that finds most of the noted laps while it picks at most a tenth of the others. Ties: fewer others, then the stricter rule."""
    score = [result(d, picked(d, r)) for r in every]
    ok = [i for i, s in enumerate(score) if s["others_picked"] <= MOST * s["other_laps"]]
    return every[max(ok, key=lambda i: (score[i]["found"], -score[i]["others_picked"], every[i]["lost"], every[i]["alone"], every[i]["times"]))]


def choose():
    d, every = pd.read_pickle(D.OUT / "seen-2018-2023.pkl"), rules()
    assert d.year.max() <= 2023
    said = np.zeros(len(d), bool)
    for y in d.year.unique():
        said[d.year == y] = picked(d[d.year == y], best(d[d.year != y], every))
    rule = best(d, every)
    out = dict(chosen_on="laps that race control noted in 2018 to 2023, and two other laps of the same driver and race for each", most_of_the_others=MOST, rule=rule,
               with_it_on_the_same_laps=result(d, picked(d, rule)), leaving_out_each_season=result(d, said),
               old_limits=result(d, picked(d, OLD)), lap_at_least_0_7_slow=result(d, (d.loss >= 0.7).to_numpy()),
               by_flag={k: result(q, picked(q, rule)) for k, q in d.groupby("flag")}, same_corner=int((picked(d, rule) & (d.label == "noted") & (d.corner == d.turn)).sum()))
    CHOICE.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


def old_labels(race):
    """The laps that were labelled by eye in round 1, read with the new limits."""
    rule, f = json.loads(CHOICE.read_text(encoding="utf-8"))["rule"], S.Full(race)
    laps, rows = {(r.drv, int(r.lap)): r for r in M.racing(f).itertuples()}, []
    for q in (q for q in LABELS if q["race"] == race):
        x = M.measured(f, laps[q["drv"], q["lap"]])
        rows.append(dict(race=race, label=q["label"], turn=q["turn"], loss=float(laps[q["drv"], q["lap"]].loss), found=x is not None and M.passes(x, rule)))
    return rows


def check():
    """Race control stopped these messages early in 2024, so there is nothing to score on the unseen seasons. Instead each season of 2018 to 2023 is read with limits set on the others."""
    d, every, late = pd.read_pickle(D.OUT / "seen-2018-2023.pkl"), rules(), D.messages([2024, 2025])
    said, clear, year = np.zeros(len(d), bool), np.zeros(len(d)), d.year.to_numpy()
    for y in np.unique(year):
        rule, i = best(d[year != y], every), year == y
        said[i], clear[i] = picked(d[i], rule), [M.strength(x, rule) for x in d[i].to_dict("records")]
    noted, loss, race = (d.label == "noted").to_numpy(), d.loss.to_numpy(), (d.year.astype(str) + " " + d.event).to_numpy()
    rng, groups = np.random.default_rng(0), [np.flatnonzero(race == r) for r in np.unique(race)]

    def gain(i):
        return R1.auc(noted[i], clear[i]) - R1.auc(noted[i], loss[i])

    v = [gain(np.concatenate([groups[k] for k in rng.integers(len(groups), size=len(groups))])) for _ in range(4000)]
    with ProcessPoolExecutor(5) as ex:
        old = pd.DataFrame([r for q in ex.map(old_labels, S.RACES["unseen"] + S.RACES["app"]) for r in q])
    mine, app = old[old.race.isin(S.RACES["unseen"])], old[old.race.isin(S.RACES["app"])]

    def eye(q):
        return dict(laps=len(q), mistakes=int((q.label == "yes").sum()), picked=int(q.found.sum()), both=int((q.found & (q.label == "yes")).sum()),
                    both_with_unsure=int((q.found & q.label.isin(["yes", "unsure"])).sum()))

    out = dict(labels="race control: spun or off track, and continued", messages_in_2024_and_2025=len(late), usable_in_2024_and_2025=0, seasons="2018 to 2023, each read with limits set on the others",
               races=len(groups), held_out=result(d, said), old_limits=result(d, picked(d, OLD)), lap_at_least_0_7_slow=result(d, loss >= 0.7),
               same_corner=int((said & noted & (d.corner == d.turn).to_numpy()).sum()), sorted_rightly=dict(finder=round(R1.auc(noted, clear), 3), lap_loss=round(R1.auc(noted, loss), 3)),
               sorts_better_by=dict(value=round(gain(np.arange(len(d))), 3), low=round(float(np.quantile(v, 0.025)), 3), high=round(float(np.quantile(v, 0.975)), 3)),
               labelled_by_eye=dict(unseen=eye(mine), app=eye(app), app_races={r: eye(q) for r, q in app.groupby("race")}))
    (g.ROOT / "results" / "mistake_check_2.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    if sys.argv[1] == "measure":
        measure(sorted(int(a) for a in sys.argv[2:]))
    if sys.argv[1] == "choose":
        choose()
