"""Milestone 2: does telemetry help? The plan is in DECISIONS.md and was committed before the first score.

`--rehearse` runs everything on random labels, to find bugs without learning anything. The real run works once: it stops if a result
exists or if the code or the plan has uncommitted changes.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import inputs as I
from f1ri import text as t
from f1ri.features import FEATURES

OUT = g.ROOT / "results" / "telemetry_test.json"
T = g.DATA / "tables"
REHEARSE = "--rehearse" in sys.argv
FIRST, SCORED, RESAMPLES = 2022, (2024, 2025), 10_000
TELEMETRY_SCALE, CLIP = 0.3, 3.0
LGBM = dict(n_estimators=100, learning_rate=0.05, num_leaves=7, min_child_samples=15, reg_lambda=5.0, random_state=0, n_jobs=4, verbose=-1)
MODELS = ("usual rate for the offence", "text only", "telemetry only", "text plus telemetry")


def git(*a):
    return subprocess.run(["git", "-C", str(g.ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()


if not REHEARSE:
    if OUT.exists():
        sys.exit("This test was already scored once. It is not run again.")
    if git("status", "--porcelain", "--untracked-files=all"):
        sys.exit("Commit the plan and the code before scoring.")

inc, rcm, docs = (pd.read_parquet(T / f"{n}.parquet") for n in ("incidents", "rcm", "docs"))
docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
feats = pd.read_parquet(T / "features.parquet")
I.check_features(feats)
X = I.steward_inputs(inc)
X = X[X.id.isin(feats.id)]
I.check_no_leak(X, rcm, docs)
X["text"] = [I.note_text(r) for r in X.itertuples()]
X["weekend"] = X.year.astype(str) + X.event
label = inc.set_index("id").group.map({"penalty": 1, "no penalty": 0})
X["penalty"] = X.id.map(label)
X = X[X.penalty.notna()].astype({"penalty": int}).merge(feats, on="id").sort_values("id").reset_index(drop=True)
assert X.year.min() >= FIRST and X.year.max() <= 2025 and (X.n_cars == 2).all() and X.session.isin(["Race", "Sprint"]).all()
if REHEARSE:
    X["penalty"] = np.random.default_rng(1).integers(0, 2, len(X))


def base_rate(tr, te, k=5):
    m = tr.penalty.mean()
    s = tr.assign(o=tr.offence.fillna("none")).groupby("o").penalty.agg(["sum", "count"])
    return te.offence.fillna("none").map((s["sum"] + k * m) / (s["count"] + k)).fillna(m).to_numpy()


def matrices(tr, te, text, telemetry):
    """Everything is learned from the training rows only."""
    a, b = [], []
    if text:
        v = TfidfVectorizer(ngram_range=(1, 2), min_df=2).fit(tr.text)
        a.append(v.transform(tr.text).toarray())
        b.append(v.transform(te.text).toarray())
    if telemetry:
        m, s = tr[FEATURES].mean(), tr[FEATURES].std().replace(0, 1)
        for q, out in ((tr, a), (te, b)):
            out.append(TELEMETRY_SCALE * ((q[FEATURES] - m) / s).clip(-CLIP, CLIP).to_numpy())
    return np.hstack(a), np.hstack(b)


def predict(tr, te, kind, lgbm=False):
    if kind == MODELS[0]:
        return base_rate(tr, te)
    a, b = matrices(tr, te, "text" in kind, "telemetry" in kind)
    m = LGBMClassifier(**LGBM) if lgbm else LogisticRegression(max_iter=5000)
    return m.fit(a, tr.penalty).predict_proba(b)[:, 1]


rows = []
for y in SCORED:
    tr, te = X[X.year < y], X[X.year == y].copy()
    for kind in MODELS:
        te[kind] = predict(tr, te, kind)
        if kind != MODELS[0]:
            te[f"LightGBM, {kind}"] = predict(tr, te, kind, lgbm=True)
    te["train_rows"] = len(tr)
    rows.append(te)
S = pd.concat(rows, ignore_index=True)
y = S.penalty.to_numpy()
names = [*MODELS, *(f"LightGBM, {k}" for k in MODELS[1:])]


def auc(y, p):
    r = pd.Series(p).rank().to_numpy()
    n1 = y.sum()
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1))


rng = np.random.default_rng(0)
groups = list(S.groupby("weekend").indices.values())
boot = {n: [] for n in names}
P = {n: S[n].to_numpy() for n in names}
while len(boot[names[0]]) < RESAMPLES:
    i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
    if 0 < y[i].sum() < len(i):
        for n in names:
            boot[n].append(auc(y[i], P[n][i]))
boot = {n: np.array(v) for n, v in boot.items()}


def interval(v):
    return [float(q) for q in np.percentile(v, [2.5, 97.5])]


def difference(a, b):
    return dict(auc=float(roc_auc_score(y, P[a]) - roc_auc_score(y, P[b])), interval=interval(boot[a] - boot[b]))


scores = {n: dict(auc=float(roc_auc_score(y, P[n])), interval=interval(boot[n]), brier=float(brier_score_loss(y, P[n])),
                  auc_by_season={int(k): float(roc_auc_score(q.penalty, q[n])) for k, q in S.groupby("year")}) for n in names}
main = difference("text plus telemetry", "text only")
passed = bool(main["auc"] >= 0.05 and main["interval"][0] > 0)
bins = pd.qcut(S["text plus telemetry"].rank(method="first"), 5, labels=False)
S["off"] = S.offence.fillna("none stated")
offences = {}
for o, q in S.groupby("off"):
    if len(q) >= 8 and 0 < q.penalty.sum() < len(q):
        offences[o] = dict(cases=len(q), penalties=int(q.penalty.sum()), **{n: float(roc_auc_score(q.penalty, q[n])) for n in ("text only", "text plus telemetry")})
out = dict(
    commit=None if REHEARSE else git("rev-parse", "HEAD"), cases=len(S), penalties=int(y.sum()), weekends=len(groups),
    by_season={int(k): dict(cases=len(q), penalties=int(q.penalty.sum()), trained_on=int(q.train_rows.iloc[0])) for k, q in S.groupby("year")},
    scores=scores, deciding_difference=main, passed=passed,
    lightgbm_difference=difference("LightGBM, text plus telemetry", "LightGBM, text only"),
    telemetry_only_minus_text_only=difference("telemetry only", "text only"),
    calibration=[dict(cases=len(q), expected=float(q["text plus telemetry"].mean()), happened=float(q.penalty.mean())) for _, q in S.groupby(bins)],
    always_the_average_brier=float(y.mean() * (1 - y.mean())), by_offence=offences,
    chance_of_passing_from_planning={"true AUC 0.65": 0.40, "true AUC 0.70": 0.78})
print(json.dumps(out, indent=1))
if not REHEARSE:
    OUT.write_text(json.dumps(out, indent=1))
    S.to_parquet(T / "telemetry_test_rows.parquet")
