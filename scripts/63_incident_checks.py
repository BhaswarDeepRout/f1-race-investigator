"""Steward agent, penalty consistency and track limits map: their checks on 2024 and 2025, and the three weekends of the app alone.

Writes results/steward_check.json, consistency_check.json and limits_check.json.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import limits as K
from f1ri import steward as S
from f1ri import text as t

T, ROUNDS = g.DATA / "tables", 10_000
UNSURE = (0.4, 0.6)
APP = {f"{r['year']} {t.event_key(r['year'], r['event'])}": r["id"] for r in L.races("replay_races")}


def auc(y, p):
    r = pd.Series(np.asarray(p)).rank().to_numpy()
    y = np.asarray(y) == 1
    return float((r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))


def over_weekends(d, f):
    """A figure with its 95% range from resampling whole race weekends."""
    rng, groups = np.random.default_rng(0), list(d.groupby("weekend").indices.values())
    v = [f(d.iloc[np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))])]) for _ in range(ROUNDS // 5)]
    return dict(value=round(f(d), 3), low=round(float(np.nanquantile(v, 0.025)), 3), high=round(float(np.nanquantile(v, 0.975)), 3))


def columns(d, past, own):
    """Inputs of the regression. For training rows the usual outcome leaves out their own weekend."""
    p = np.array([S.usual(past[past.weekend != r.weekend], [r.offence])[0][0] for r in d.itertuples()]) if own else S.usual(past, d.offence)[0]
    return np.column_stack([np.log(p / (1 - p)), d.kind == "race", d.kind == "qualifying", d.many == 2, d.many == 3, d["first"], d.turn]).astype(float)


def write(name, data):
    (g.ROOT / "results" / name).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(name, json.dumps(data))


def steward(x):
    parts = []
    for y in (2024, 2025):
        past, now = x[x.year < y], x[x.year == y]
        p, n = S.usual(past, now.offence)
        m = LogisticRegression(C=0.3, max_iter=1000).fit(columns(past, past, True), past.penalty)
        parts.append(now.assign(usual=p, cases=n, regression=m.predict_proba(columns(now, past, False))[:, 1], average=past.penalty.mean()))
    d = pd.concat(parts, ignore_index=True)

    def right(q, p):
        return float(((q[p] > 0.5) == (q.penalty == 1)).mean())

    gain = over_weekends(d, lambda q: auc(q.penalty, q.regression) - auc(q.penalty, q.usual))
    model = "regression" if gain["low"] > 0 else "usual"
    d["says"] = ~d[model].between(*UNSURE, inclusive="neither")

    def one(q):
        a = q[q.says]
        return dict(cases=len(q), penalties=int(q.penalty.sum()), answered=len(a), right_when_answered=round(right(a, model), 3) if len(a) else None, right_on_all=round(right(q, model), 3),
                    always_no_penalty=round(float(1 - q.penalty.mean()), 3), always_no_penalty_on_the_answered=round(float(1 - a.penalty.mean()), 3) if len(a) else None)

    bands = [(0, 0.3), (0.3, 0.4), (0.4, 0.6), (0.6, 0.75), (0.75, 1)]
    write("steward_check.json", dict(model=model, unsure_between=UNSURE, usual_auc=over_weekends(d, lambda q: auc(q.penalty, q.usual)),
                                     regression_auc=over_weekends(d, lambda q: auc(q.penalty, q.regression)),
                                     regression_better_by=gain, all=one(d), by_season={int(y): one(q) | dict(auc=round(auc(q.penalty, q[model]), 3)) for y, q in d.groupby("year")},
                                     said_and_happened=[dict(chance=f"{100 * a:.0f}% to {100 * b:.0f}%", cases=len(q), said=round(float(q[model].mean()), 3),
                                                             happened=round(float(q.penalty.mean()), 3))
                                                        for a, b in bands if len(q := d[(d[model] >= a) & (d[model] < b)])],
                                     app_races={i: one(d[d.weekend == w]) for w, i in APP.items()}))
    return model


def consistency(x):
    rows = []
    for y in (2024, 2025):
        scale = S.scales(x[x.year < y])
        for r in x[x.year == y].itertuples():
            past = x[(x.note_time < r.note_time) & (x.weekend != r.weekend) & (x.offence == r.offence)]
            if len(past) > S.NEAREST:
                near = S.similar(r, x, scale)
                rows.append(dict(weekend=r.weekend, offence=r.offence, two=r.n_cars == 2, near=(near.penalty == r.penalty).mean(), random=(past.penalty == r.penalty).mean()))
    d = pd.DataFrame(rows)

    def one(q):
        return dict(cases=len(q), similar_agree=round(float(q.near.mean()), 3), random_agree=round(float(q.random.mean()), 3))

    write("consistency_check.json", dict(nearest=S.NEAREST, too_few_older_cases=int((x.year >= 2024).sum() - len(d)), all=one(d),
                                         better_by=over_weekends(d, lambda q: float((q.near - q.random).mean())),
                                         two_cars=one(d[d.two]), app_races={i: one(d[d.weekend == w]) for w, i in APP.items()}))


def limits():
    d = K.from_messages(pd.read_parquet(T / "rcm.parquet"))
    d["key"] = [t.event_key(y, e) for y, e in zip(d.year, d.event)]
    d.to_parquet(T / "deleted.parquet")
    tree = g.tree("DDocs")
    paths = {p: b for p, b in tree.items() if re.match(r"extracted/202[2-5]/", p) and "deleted-lap" in p and p.endswith(".md") and not re.search("yellow|flag", p)}
    g.fetch("DDocs", list(paths.values()))
    lists, unread = [], 0
    for p, body in g.read_many("DDocs", paths):
        session, rows = K.from_list(body.decode("utf-8", "ignore"))
        if not rows or not session:
            unread += 1
            continue
        y = int(p.split("/")[1])
        lists.append((y, t.event_key(y, p.split("/")[2]), K.NAMES.get(session, session), rows))
    a = K.against_lists(d, lists)
    a["weekend"] = a.year.astype(str) + " " + a.key

    def one(q):
        listed, both = int(q.listed.sum()), int(q.both.sum())
        return dict(sessions=len(q), listed=listed, found=both, share=round(both / listed, 3) if listed else None, only_in_messages=int(q.only_messages.map(len).sum()))

    new = a[(a.year >= 2024)]
    worst = new.assign(missing=new.listed - new.both).nlargest(3, "missing")
    write("limits_check.json", dict(lists=len(lists), lists_not_readable=unread, developed_on=one(a[a.year <= 2023]), unseen=one(new[~new.weekend.isin(APP)]),
                                    by_season={int(y): one(q) for y, q in a.groupby("year")},
                                    most_missing=[dict(weekend=r.weekend, session=r.session, listed=int(r.listed), found=int(r.both)) for r in worst.itertuples()],
                                    app_races={i: one(a[a.weekend == w]) for w, i in APP.items() if (a.weekend == w).any()},
                                    deleted_by_season={int(y): int(n) for y, n in d.groupby("year").size().items()}))


if __name__ == "__main__":
    x = S.table(pd.read_parquet(T / "incidents.parquet"), pd.read_parquet(T / "features.parquet"))
    assert x.year.max() <= 2025, "2026 is locked"
    steward(x)
    consistency(x)
    limits()
