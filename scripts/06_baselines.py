"""Reproduce the leak in decision documents and score the text-only baselines. Seasons up to 2025 only."""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline, make_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import inputs as I
from f1ri import text as t

T, RES = g.DATA / "tables", g.ROOT / "results"
docs, inc, rcm = (pd.read_parquet(T / f"{n}.parquet") for n in ("docs", "incidents", "rcm"))
docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
assert max(docs.year.max(), inc.year.max()) <= 2025

# --- 1. The leak in decision documents
HEDGE = re.compile(r"\balleg\w*\b|\bpotential(?:ly)?\b|\bpossibl[ey]\b|\bsuspected\b|\bapparent(?:ly)?\b|\bpurported\b", re.I)
OFF_TRACK = {"pit_speed", "weighing", "unsafe_condition", "pit_procedure", "instructions"}
d = docs[(docs.fact != "") & docs.outcome.notna()].copy()
d["k"] = d.fact.str[:80].str.lower()
d = d.drop_duplicates(["year", "event_slug", "car", "k"], keep="last")
d = d[d.offence_class.notna() & ~d.offence_class.isin(OFF_TRACK)].reset_index(drop=True)
d["y"] = d.outcome.replace({"time_5": "time", "time_10": "time", "time_other": "time", "drive_through_or_heavier": "heavy"})
d["raw"] = d.session.fillna("") + " " + d.fact + " " + d.offence
d["clean"] = d.raw.str.replace(HEDGE, " ", regex=True)
hedge, nfa = d.raw.str.contains(HEDGE), d.y == "none"
title_nfa = d.title.str.contains(r"\bDecision\b") & ~d.title.str.contains(r"\bOffence|Infringement", regex=True)


def text_model():
    return make_pipeline(make_union(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
                                    TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True)),
                         LogisticRegression(alpha=0.25, max_iter=3000))  # alpha = 1/C


tr, te = d[d.year < 2025], d[d.year == 2025]
usual = tr.groupby("offence_class").y.agg(lambda s: s.mode()[0])
overall = tr.y.mode()[0]
acc = {"usual outcome for the offence": float((te.offence_class.map(usual).fillna(overall) == te.y).mean())}
for name in ("raw", "clean"):
    acc["with those words" if name == "raw" else "without those words"] = float(
        (text_model().fit(tr[name], tr.y).predict(te[name]) == te.y).mean())
leak = dict(documents=len(d), no_action=int(nfa.sum()), no_action_with_hedge=int((nfa & hedge).sum()), others=int((~nfa).sum()),
            others_with_hedge=int((~nfa & hedge).sum()), accuracy_2025=acc, n_2025=len(te),
            title_says_decision_when_no_action=float(title_nfa[nfa].mean()), title_says_decision_otherwise=float(title_nfa[~nfa].mean()))

# --- 2. What race control notes alone can do
X = I.steward_inputs(inc)
I.check_no_leak(X, rcm, docs)
label = inc.set_index("id").group
X["penalty"] = X.id.map(label).map({"penalty": 1, "no penalty": 0})
X = X[X.penalty.notna() & (X.year >= 2022)].astype({"penalty": int})
X["text"] = [I.note_text(r) for r in X.itertuples()]
X["weekend"] = X.year.astype(str) + X.event
RS = X.session.isin(["Race", "Sprint"])


def base_rate(tr, te, k=5):
    """Penalty share of the offence in earlier seasons, pulled towards the average when there are few cases."""
    m = tr.penalty.mean()
    s = tr.assign(o=tr.offence.fillna("none")).groupby("o").penalty.agg(["sum", "count"])
    rate = (s["sum"] + k * m) / (s["count"] + k)
    return te.offence.fillna("none").map(rate).fillna(m).to_numpy()


def text_only(tr, te):
    m = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2), LogisticRegression(max_iter=2000))
    return m.fit(tr.text, tr.penalty).predict_proba(te.text)[:, 1]


def interval(te, p, n=10000):
    """95% interval from resampling whole race weekends."""
    rng = np.random.default_rng(0)
    y, p = te.penalty.to_numpy(), np.asarray(p)
    groups = [np.flatnonzero(te.weekend.to_numpy() == w) for w in te.weekend.unique()]
    out = []
    for _ in range(n):
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        if 0 < y[i].sum() < len(i):
            # AUC from ranks, much faster than sklearn here
            r = pd.Series(p[i]).rank().to_numpy()
            pos = y[i] == 1
            out.append((r[pos].sum() - pos.sum() * (pos.sum() + 1) / 2) / (pos.sum() * (~pos).sum()))
    return [float(v) for v in np.percentile(out, [2.5, 97.5])]


def score(data, seasons, first_train, n):
    """Each season is predicted from earlier seasons only, then AUC is averaged over seasons weighted by cases."""
    rows = {}
    for name, f in (("usual rate for the offence", base_rate), ("text only", text_only)):
        parts = []
        for y in seasons:
            tr, te = data[(data.year >= first_train) & (data.year < y)], data[data.year == y]
            parts.append(te.assign(p=f(tr, te)))
        a = pd.concat(parts)
        r = dict(cases=len(a), penalties=int(a.penalty.sum()), auc_by_season={int(y): float(roc_auc_score(q.penalty, q.p)) for y, q in a.groupby("year")},
                 auc=float(roc_auc_score(a.penalty, a.p)), accuracy=float(((a.p > 0.5) == a.penalty).mean()),
                 always_majority=float(max(a.penalty.mean(), 1 - a.penalty.mean())))
        r["interval"] = interval(a, a.p, n)
        rows[name] = r
    return rows


# Checks that explain the score for all incidents. They were made after seeing it and change nothing above.
info = inc.set_index("id")
a, b = X[X.year.between(2023, 2024)], X[X.year == 2025]
b = b.assign(p=text_only(a, b), source=b.id.map(info.source), outcome=b.id.map(info.outcome))
minor = ["none", "warning", "reprimand", "fine"]
a2, b2 = (q.assign(penalty=(~q.id.map(info.outcome).isin(minor)).astype(int)) for q in (a, b))
no_delta = b[b.offence != "max_delta"]
explain = dict(
    linked_by_race_control=[int((b.source == "race control").sum()), float(roc_auc_score(*b[b.source == "race control"][["penalty", "p"]].to_numpy().T))],
    linked_by_document=[int((b.source != "race control").sum()), float(roc_auc_score(*b[b.source != "race control"][["penalty", "p"]].to_numpy().T))],
    without_maximum_delta_time=[len(no_delta), float(roc_auc_score(no_delta.penalty, no_delta.p))],
    only_sporting_penalties_count=[len(b2), float(roc_auc_score(b2.penalty, text_only(a2, b2)))],
    maximum_delta_time_cases={int(y): int((q.offence == "max_delta").sum()) for y, q in X.groupby("year")})

two, two_plus = X[RS & (X.n_cars == 2)], X[RS & (X.n_cars >= 2)]
out = dict(
    leak=leak,
    planning_setup={"all incidents, 2025": score(X, [2025], 2023, 10000), "two or more cars, 2025": score(two_plus, [2025], 2023, 10000)},
    development={"all incidents": score(X, [2024, 2025], 2022, 10000), "two-car, races and sprints": score(two, [2024, 2025], 2022, 10000)},
    explain_all_incidents_2025=explain,
    training_rows={"all": int(len(X)), "two_car": int(len(two))})
(RES / "baselines.json").write_text(json.dumps(out, indent=1))
print(json.dumps(leak, indent=1), json.dumps(explain, indent=1))
