"""Explain the 20 most confident mistakes of text plus telemetry, in sentences filled from the measured values. Nothing is scored here."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import inputs as I
from f1ri.features import FEATURES

T = g.DATA / "tables"
S = pd.read_parquet(T / "telemetry_test_rows.parquet")
inc = pd.read_parquet(T / "incidents.parquet").set_index("id")
feats = pd.read_parquet(T / "features.parquet")
X = I.steward_inputs(inc.reset_index())
X["text"] = [I.note_text(r) for r in X.itertuples()]
X = X.merge(feats, on="id")
X["penalty"] = X.id.map(inc.group).map({"penalty": 1, "no penalty": 0})
X = X[X.penalty.notna()].sort_values("id")
SAY = {
    "closest_m": "the closest distance between the cars", "close_seconds": "how long the cars had been close", "order_changed": "whether the order changed",
    "gap_before_s": "the gap before", "gap_change_s": "how the gap changed", "closing_speed": "how fast the cars closed in", "speed_difference": "the speed difference",
    "min_speed_hi": "corner speed", "min_speed_lo": "corner speed", "brake_later_hi": "where they braked", "brake_later_lo": "where they braked",
    "off_line_hi": "distance from the usual line", "off_line_lo": "distance from the usual line", "metres_lost_after_hi": "the time lost afterwards",
    "metres_lost_after_lo": "the time lost afterwards", "places_gained": "places gained", "places_lost": "places lost", "first_lap": "whether it was the first lap",
    "sprint": "the session being a sprint or a race", "safety_car": "the safety car", "rain": "the weather", "tyre_age_hi": "tyre age", "tyre_age_lo": "tyre age",
    "no_usual_laps": "having no earlier laps to compare with"}
EXACT = {"none": "no further action", "time_5": "a 5 second penalty", "time_10": "a 10 second penalty", "time_other": "a time penalty", "grid": "a grid penalty",
         "drive_through_or_heavier": "a drive-through or heavier penalty", "reprimand": "a reprimand", "warning": "a warning", "fine": "a fine", "lap_deleted": "a deleted lap time"}
why = {}
for y, te in S.groupby("year"):
    tr = X[X.year < y]
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2).fit(tr.text)
    m, s = tr[FEATURES].mean(), tr[FEATURES].std().replace(0, 1)

    def both(q, v=v, m=m, s=s):
        return np.hstack([v.transform(q.text).toarray(), 0.3 * ((q[FEATURES] - m) / s).clip(-3, 3).to_numpy()])

    model = LogisticRegression(max_iter=5000).fit(both(tr), tr.penalty)
    b = both(te)
    assert np.allclose(model.predict_proba(b)[:, 1], te["text plus telemetry"], atol=1e-6), "this is not the model that was scored"
    push = b * model.coef_[0]
    words = push[:, : -len(FEATURES)].sum(axis=1) - (v.transform(tr.text).toarray() @ model.coef_[0][: -len(FEATURES)]).mean()
    for i, k in enumerate(te.id):
        parts = {"the wording of the note": words[i]}
        for name, p in zip(FEATURES, push[i, -len(FEATURES):]):
            parts[SAY[name]] = parts.get(SAY[name], 0) + p
        why[k] = parts


def facts(r):
    out = []
    if r.closing_speed >= 30:
        out.append(f"the cars closed in at up to {r.closing_speed:.0f} km/h")
    if abs(r.speed_difference) >= 10:
        out.append(f"the car behind was {abs(r.speed_difference):.0f} km/h {'faster' if r.speed_difference > 0 else 'slower'} three seconds before")
    out.append("the order changed" if r.order_changed else "the order did not change")
    if r.no_usual_laps:
        out.append("there were too few earlier laps to compare with")
    elif r.metres_lost_after_hi >= 50:
        out.append(f"one car lost about {r.metres_lost_after_hi:.0f} m against its usual pace in the next 15 seconds")
    if r.first_lap:
        out.append("it was the first lap")
    if r.rain:
        out.append("it was wet")
    return ", ".join(out)


S["miss"] = (S.penalty - S["text plus telemetry"]).abs()
lines = ["# The 20 most confident mistakes", "",
         "Text plus telemetry, on 2024 and 2025. Each entry shows what the model expected and what it relied on most. It does not say why the stewards decided",
         "as they did, and a mistake here is the model's, not theirs. The moment was found automatically and is within 1 minute in about 85% of checked cases,",
         "so some of these may describe the wrong moment.", ""]
for n, r in enumerate(S.sort_values("miss", ascending=False).head(20).itertuples(), 1):
    p = S.at[r.Index, "text plus telemetry"]
    up = p > 0.5
    top = [k for k, v in sorted(why[r.id].items(), key=lambda kv: -kv[1] if up else kv[1]) if (v > 0) == up][:3]
    text = facts(r)
    lines += [f"{n}. **{r.year} {r.event}, {r.session}.** {r.note}  ", f"   Expected a penalty with {100 * p:.0f}% chance. The outcome was {EXACT[inc.outcome[r.id]]}. "
              f"{text[0].upper() + text[1:]}. What moved it most towards {'a penalty' if up else 'no penalty'}: {', '.join(top)}."]
(g.ROOT / "results" / "telemetry_mistakes.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
wrong = S[(S["text plus telemetry"] > 0.5) != (S.penalty == 1)]
print(len(S), "cases,", len(wrong), "on the wrong side of 50%")
print("\n".join(lines))
