"""Two notes made after the locked test on 2026. They change no verdict, no page's method and no setting.

    python scripts/146_after_the_test.py drivers 2025      a simple model inside one season: does the data still tell drivers apart?
    python scripts/146_after_the_test.py drivers 2026
    python scripts/146_after_the_test.py failures          how much of reliability's gain is left without Aston Martin and Cadillac
    python scripts/146_after_the_test.py write             puts the pieces together in results/after_the_locked_test.json

It reads the work folder of the locked test, f1data/locked/2026.
"""

import importlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = Path.home() / "f1data"
WORK = MAIN / "locked" / "2026"
PIECES = WORK / "after"
if __name__ == "__main__" and sys.argv[1] == "failures":  # the same places as in the locked test
    os.environ |= dict(F1DATA=str(WORK), F1_REPOS=str(MAIN / "repos"), F1_LAST="2026", F1_RESULTS=str(WORK / "results"), F1_WEB=str(WORK / "web"))
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

TREES = dict(n_estimators=100, learning_rate=0.05, num_leaves=31, min_child_samples=50, reg_lambda=5, subsample=0.8, subsample_freq=1, colsample_bytree=0.8)
WITHOUT = ("Aston Martin", "Cadillac")


def halves(names, seed):
    """Half of a season's weekends, drawn at random."""
    return set(np.random.default_rng(seed).permutation(sorted(names))[: len(names) // 2])


def drivers(year):
    """LightGBM on the hand-made features, learned on half of the weekends of one season and tried on the other half, both ways round, for three ways to halve."""
    import lightgbm as lgb

    from f1ri import fingerprint as F
    row, z = pd.read_parquet(WORK / "models" / f"corners-{year}.parquet"), np.load(WORK / "models" / f"corners-{year}.npz")
    x, who, where, each = F.by_hand(F.even_throttle(z["car"]), z["turn"]), row.driver.to_numpy(), row.event.to_numpy(), []
    for seed in range(3):
        a = np.isin(where, list(halves(np.unique(where), seed)))
        for learn, check in ((a, ~a), (~a, a)):
            check = check & np.isin(who, np.unique(who[learn]))
            m = lgb.LGBMClassifier(random_state=0, n_jobs=3, verbose=-1, **TREES).fit(x[learn], who[learn])
            each.append(dict(right=float((m.predict(x[check]) == who[check]).mean()), commonest=float((who[check] == pd.Series(who[learn]).mode()[0]).mean())))
    return dict(corners=len(row), weekends=int(row.event.nunique()), drivers=int(row.driver.nunique()), right=round(float(np.mean([e["right"] for e in each])), 3),
                each=[round(e["right"], 3) for e in each], always_the_commonest_driver=round(float(np.mean([e["commonest"] for e in each])), 3))


def failures():
    """The same forecasts as in the test, scored with and without the cars of the two teams."""
    L = importlib.import_module("140_locked_test")
    B, P, Y = L.round2(2026), L.part3(), importlib.import_module("f1ri.reliability")
    _, cars = B.failures()
    s, now, gains = B.settled("reliability")["setting"], cars[cars.year == 2026], {"all": [], "without": []}
    for (y, _, date), q in now.groupby(["year", "event", "date"]):  # by name, as in the test, because a range depends on the order
        old = cars[(cars.date < date) & (cars.year >= y - s["seasons_before"])]
        field, n = old.stop.mean(), old.groupby("line").stop.agg(["sum", "size"])
        for k, r in (("all", q), ("without", q[~q.line.isin(WITHOUT)])):
            p = np.array([Y.share(*n.loc[t], field, s["hold"])[0] if t in n.index else field for t in r.line])
            loss = [-np.where(r.stop, np.log(v), np.log(1 - v)).mean() for v in (field, p)]
            gains[k].append(float(loss[0] - loss[1]))
    by = now[now.stop].groupby("line").size().sort_values(ascending=False)
    return dict(failures=int(now.stop.sum()), by_team={t: int(v) for t, v in by.items()}, of_the_two_teams=int(by[list(WITHOUT)].sum()), teams_left_out=list(WITHOUT),
                gain=P.ranged(np.array(gains["all"])), gain_without_them=P.ranged(np.array(gains["without"])))


def write():
    out = dict(note="Made after the locked test. Changes nothing.", drivers_inside_one_season={y: json.loads((PIECES / f"drivers-{y}.json").read_text(encoding="utf-8")) for y in ("2025", "2026")},
               reliability=json.loads((PIECES / "failures.json").read_text(encoding="utf-8")))
    test = json.loads((ROOT / "results" / "locked_2026.json").read_text(encoding="utf-8"))["features"]["reliability"]
    assert out["reliability"]["gain"] == test["better_than"]["field"] and out["reliability"]["failures"] == test["counts"]["failures"], "not the forecasts of the test"
    (ROOT / "results" / "after_the_locked_test.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "write":
        write()
    else:
        PIECES.mkdir(exist_ok=True)
        made = drivers(int(sys.argv[2])) if sys.argv[1] == "drivers" else failures()
        (PIECES / f"{'-'.join(sys.argv[1:])}.json").write_text(json.dumps(made), encoding="utf-8")
