"""Round 2 of the steward agent and penalty consistency.

    python scripts/112_round2_stewards.py choose   2022 and 2023 only, leaving out one weekend at a time. Writes results/round2_stewards_choice.json
    python scripts/112_round2_stewards.py check    2024 and 2025 once, with those choices. Writes results/steward_check_2.json and consistency_check_2.json
"""

import importlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import steward as S

R1 = importlib.import_module("63_incident_checks")
CHOICE, PULLS = R1.g.ROOT / "results" / "round2_stewards_choice.json", (0.03, 0.1, 0.3, 1.0)
FAR = {"old distance": (S.WEIGHTS, 0.0), "without telemetry": (S.WEIGHTS | {"telemetry": 0.0}, 0.0), "chance only": (dict.fromkeys(S.WEIGHTS, 0.0), 1.0),
       "chance and old distance": (S.WEIGHTS, 1.0), "chance and old distance, chance counts three times": (S.WEIGHTS, 3.0)}


def table(last):
    i, f = (pd.read_parquet(R1.T / f"{n}.parquet") for n in ("incidents", "features"))
    return S.table(i[i.year <= last], f)


def old_model(past, now):
    m = R1.LogisticRegression(C=0.3, max_iter=1000).fit(R1.columns(past, past, True), past.penalty)
    return m.predict_proba(R1.columns(now, past, False))[:, 1]


def fold(a):
    x, w = a
    past, now = x[x.weekend != w], x[x.weekend == w]
    out = dict(usual=S.usual(past, now.offence)[0], old_model=old_model(past, now), family=S.family_usual(past, now.offence))
    known = S.left_out(past)
    for words in (False, True):
        for pull in PULLS:
            out[f"new model{', words' if words else ''}, pull {pull}"] = S.Model(past, pull, words, known).chance(now)
    return pd.DataFrame(out, index=now.index)


def nearest(case, past, scale, how, chance, own):
    """The five nearest of the earlier cases. `chance` holds the model's log odds for each of them and `own` for the case."""
    weights, much = FAR[how]
    d = S.distance(case, past, scale, weights) + much * np.abs(chance[past.index].to_numpy() - own)
    return past.assign(far=d).nsmallest(S.NEAREST, "far", keep="first")


def agree(a):
    """How often the five nearest ended the same way, for every incident of one season, and how often any older case with the same offence did."""
    x, year, pull, words, hows = a
    rows = []
    for w in x[x.year == year].weekend.unique():
        now = x[x.weekend == w]
        old = x[(x.note_time < now.note_time.min()) & (x.weekend != w)]
        if len(old) < 40 or old.penalty.nunique() < 2:
            continue
        m, scale = S.Model(old, pull, words), S.scales(old)
        chance, own = (pd.Series(S.odds(m.chance(d)), index=d.index) for d in (old, now))
        for r in now.itertuples():
            past = old[old.offence == r.offence]
            if len(past) > S.NEAREST:
                rows.append(dict(weekend=w, two=r.n_cars == 2, random=(past.penalty == r.penalty).mean(),
                                 **{h: (nearest(r, past, scale, h, chance, own[r.Index]).penalty == r.penalty).mean() for h in hows}))
    return pd.DataFrame(rows)


def choose():
    x = table(2023)
    assert x.year.max() == 2023
    with ProcessPoolExecutor(5) as ex:
        p = pd.concat(ex.map(fold, [(x, w) for w in x.weekend.unique()])).loc[x.index]
        score = {k: round(R1.auc(x.penalty, p[k]), 4) for k in p}
        name = max((k for k in score if k.startswith("new model")), key=score.get)
        pull, words = float(name.split()[-1]), "words" in name
        near = pd.concat(ex.map(agree, [(x, y, pull, words, list(FAR)) for y in (2022, 2023)]), ignore_index=True)
    d = x.assign(new=p[name], usual=p.usual)
    pairs = {k: round(float(near[k].mean()), 4) for k in ("random", *FAR)}
    out = dict(chosen_on="2022 and 2023, one weekend left out at a time; for similar cases every weekend against what came before it", incidents=len(x), sorted_rightly=score,
               model=name, pull=pull, words=words,
               better_than_usual=R1.over_weekends(d, lambda q: R1.auc(q.penalty, q.new) - R1.auc(q.penalty, q.usual)), similar_cases=len(near), agree=pairs, distance=max(FAR, key=pairs.get))
    out["similar_better_by"] = R1.over_weekends(near.assign(gain=near[out["distance"]] - near.random), lambda q: float(q.gain.mean()))
    CHOICE.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


def check():
    pick, x = json.loads(CHOICE.read_text(encoding="utf-8")), table(2025)
    parts = []
    for y in (2024, 2025):
        past, now = x[x.year < y], x[x.year == y]
        parts.append(now.assign(usual=S.usual(past, now.offence)[0], model=S.Model(past, pick["pull"], pick["words"]).chance(now)))
    d = pd.concat(parts)
    gain = R1.over_weekends(d, lambda q: R1.auc(q.penalty, q.model) - R1.auc(q.penalty, q.usual))
    used = "model" if gain["low"] > 0 else "usual"

    def one(q, p):
        a = q[~q[p].between(*R1.UNSURE, inclusive="neither")]
        return dict(cases=len(q), penalties=int(q.penalty.sum()), answered=len(a), right_when_answered=round(float(((a[p] > 0.5) == (a.penalty == 1)).mean()), 3) if len(a) else None,
                    always_no_penalty_on_the_answered=round(float(1 - a.penalty.mean()), 3) if len(a) else None)

    R1.write("steward_check_2.json", dict(model=used, new_model=pick["model"], usual_auc=R1.over_weekends(d, lambda q: R1.auc(q.penalty, q.usual)),
        model_auc=R1.over_weekends(d, lambda q: R1.auc(q.penalty, q.model)),
                                          model_better_by=gain, all={p: one(d, p) for p in ("usual", "model")},
                                              by_season={int(y): {p: round(R1.auc(q.penalty, q[p]), 3) for p in ("usual", "model")} for y, q in d.groupby("year")},
                                          app_races={i: {p: one(d[d.weekend == w], p) for p in ("usual", "model")} for w, i in R1.APP.items()}))
    hows = list(dict.fromkeys(("old distance", pick["distance"])))
    with ProcessPoolExecutor(2) as ex:
        near = pd.concat(ex.map(agree, [(x, y, pick["pull"], pick["words"], hows) for y in (2024, 2025)]), ignore_index=True)
    new = pick["distance"]
    R1.write("consistency_check_2.json", dict(nearest=S.NEAREST, distance=new, cases=len(near), similar_agree=round(float(near[new].mean()), 3),
        old_distance_agree=round(float(near["old distance"].mean()), 3),
                                              random_agree=round(float(near.random.mean()), 3), better_by=R1.over_weekends(near.assign(gain=near[new] - near.random), lambda q: float(q.gain.mean())),
                                              app_races={i: dict(cases=len(q), similar_agree=round(float(q[new].mean()), 3),
                                              random_agree=round(float(q.random.mean()), 3)) for w, i in R1.APP.items() if len(q := near[near.weekend == w])}))


if __name__ == "__main__":
    dict(choose=choose, check=check)[sys.argv[1]]()
