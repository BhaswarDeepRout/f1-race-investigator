"""What usually happens to an incident like this one, and which past incidents were like it.

Inputs come from the race control note only. Telemetry may be shown as a fact, but never moves the answer.
"""

import re

import numpy as np
import pandas as pd

from . import gitstore as g
from . import text as t
from .features import FEATURES
from .inputs import note_text, steward_inputs

FIRST = 2022  # earlier seasons rarely name the offence in the note
HOLD = 5  # an offence with few cases is pulled towards the average as if it had this many more
SESSIONS = {"Race": "race", "Sprint": "race", "Qualifying": "qualifying", "Sprint Qualifying": "qualifying", "Sprint Shootout": "qualifying"}
NEAREST = 5  # past cases shown, and used for the check
# How far apart two incidents with the same offence are. Chosen on 2023.
WEIGHTS = dict(session=1.0, cars=1.0, first_lap=1.0, turn=0.5, circuit=0.0, years=0.25, telemetry=1.0)
SEEN = ["closest_m", "order_changed", "gap_before_s", "speed_difference", "min_speed_lo", "off_line_hi", "metres_lost_after_hi", "places_lost"]  # telemetry that can tell two crashes apart


def table(incidents: pd.DataFrame, features: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row an incident with a known outcome, 2022 to 2025, oldest first. Only the note is used, apart from `penalty` and `outcome`."""
    x = steward_inputs(incidents)
    x = x[(x.year >= FIRST) & (x.year <= g.LAST)].merge(incidents[["id", "group", "outcome", "turns", "cars", "source", "doc_path", "rcm_text", "rcm_time"]], on="id")
    x = x[x.group.isin(["penalty", "no penalty"])].copy()
    x["penalty"] = (x.group == "penalty").astype(int)
    x["offence"] = x.offence.fillna("not named")
    x["kind"] = x.session.map(SESSIONS).fillna("practice")
    x["many"] = np.minimum(x.n_cars, 3)
    x["first"] = (x.lap == 1) & (x.kind == "race")
    x["turn"] = [len(v) > 0 for v in x.turns]
    x["key"] = [t.event_key(y, e) for y, e in zip(x.year, x.event)]
    x["weekend"] = x.year.astype(str) + " " + x.key
    if features is not None:
        x = x.merge(features[["id", *SEEN]], on="id", how="left")
    x["decided"] = pd.to_datetime(x.rcm_time).where(x.rcm_text.notna())
    x = x.sort_values("note_time", kind="stable").reset_index(drop=True)
    return x.join(weekend_so_far(x))


PUNISHED = re.compile(r"(?:PENALTY|REPRIMAND|WARNING|DRIVE[ -]THROUGH|STOP[ /-]*(?:AND[ -])?GO)[^|]*?\bFOR CARS? ((?:\d+ \([A-Z]{3}\)(?:,? AND |, ?| & )?)+)")


def penalised(cars, message: str, document_car) -> list[int]:
    """Which of the cars got the penalty: from race control's message, or the car that the decision document is about. Empty when neither says so, or when they disagree."""
    said = {int(n) for m in PUNISHED.finditer(str(message or "").upper()) for n in re.findall(r"(\d+) \(", m[1])}
    doc = {int(document_car)} if document_car is not None and np.isfinite(document_car) else set()
    if said and doc and not doc <= said:
        return []
    who = said or doc
    return sorted(who) if who and who <= {int(c) for c in cars} else []


def usual(past: pd.DataFrame, offence) -> tuple[np.ndarray, np.ndarray]:
    """Share of penalties for each offence in the past cases, pulled towards the average, and how many cases there were."""
    m = past.penalty.mean()
    s = past.groupby("offence").penalty.agg(["sum", "count"])
    n = pd.Series(offence).map(s["count"]).fillna(0).to_numpy()
    return (pd.Series(offence).map(s["sum"]).fillna(0).to_numpy() + HOLD * m) / (n + HOLD), n.astype(int)


# --- Round 2: a model that also sees the family of the offence, the weekend so far and the words of the note. Everything in it was known when the note was sent.

FAMILIES = {"contact and space": ("collision", "forcing_off", "moving", "erratic", "rejoin", "advantage"), "in the way": ("impeding", "blue_flag", "max_delta"),
            "limits and speed": ("track_limits", "pit_speed", "pit_line"), "rules under a flag": ("yellow_flag", "red_flag", "safety_car"),
            "pit and procedure": ("unsafe_release", "unsafe_condition", "practice_start", "start", "instructions", "weighing")}
FAMILY = {o: f for f, v in FAMILIES.items() for o in v}


def family_usual(past: pd.DataFrame, offence) -> np.ndarray:
    """Like `usual`, but an offence with few cases is pulled towards its family, and the family towards the average."""
    o, f, m = pd.Series(list(offence)), past.offence.map(FAMILY).fillna("other"), past.penalty.mean()
    by_family = past.penalty.groupby(f).agg(["sum", "count"])
    base = (by_family["sum"] + HOLD * m) / (by_family["count"] + HOLD)
    base = o.map(FAMILY).fillna("other").map(base).fillna(m).to_numpy(float)
    own = past.groupby("offence").penalty.agg(["sum", "count"])
    return (o.map(own["sum"]).fillna(0).to_numpy(float) + HOLD * base) / (o.map(own["count"]).fillna(0).to_numpy(float) + HOLD)


def weekend_so_far(every: pd.DataFrame) -> pd.DataFrame:
    """For each incident: penalties and cases that were decided earlier on the same weekend, and how many incidents were noted earlier in the session. Decisions count from the moment
    race control announced them; those without a known time are left out."""
    rows = []
    for r in every.itertuples():
        same = every[every.weekend == r.weekend]
        done = same[same.decided < r.note_time]
        rows.append((int(done.penalty.sum()), len(done), int(((same.session == r.session) & (same.note_time < r.note_time)).sum())))
    return pd.DataFrame(rows, columns=["punished", "decided_before", "noted_before"], index=every.index)


def odds(p):
    return np.log(p / (1 - p))


def left_out(past: pd.DataFrame) -> np.ndarray:
    """The usual outcome for each past case, from the other weekends only."""
    known = np.zeros(len(past))
    for w, i in past.groupby("weekend").indices.items():
        known[i] = family_usual(past[past.weekend != w], past.offence.iloc[i])
    return known


class Model:
    """Logistic regression with a strong pull towards the average. `words` adds the words of the note."""

    def __init__(self, past: pd.DataFrame, pull: float, words: bool, known: np.ndarray | None = None):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        self.past, self.words = past, TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True, token_pattern=r"[A-Za-z]+") if words else None
        text = self.words.fit_transform(self.text(past)).toarray() if words else None
        # the usual outcome of a training row leaves out its own weekend, as it will for a new case
        known = left_out(past) if known is None else known
        self.fit = LogisticRegression(C=pull, max_iter=2000).fit(self.columns(past, known, text), past.penalty)

    @staticmethod
    def text(d):
        return [note_text(r) for r in d.itertuples()]

    def columns(self, d, known, text):
        m = self.past.penalty.mean()
        week = (d.punished + HOLD * m) / (d.decided_before + HOLD)
        x = np.column_stack([odds(known), d.kind == "race", d.kind == "qualifying", d.many == 2, d.many == 3, d["first"], d.turn, odds(week), np.log1p(d.noted_before)]).astype(float)
        return x if text is None else np.concatenate([x, text], 1)

    def chance(self, d: pd.DataFrame) -> np.ndarray:
        text = self.words.transform(self.text(d)).toarray() if self.words is not None else None
        return self.fit.predict_proba(self.columns(d, family_usual(self.past, d.offence), text))[:, 1]


def distance(case, past: pd.DataFrame, scale: pd.Series | None, weights=WEIGHTS) -> np.ndarray:
    """How different each past case is. Same offence is asked for beforehand."""
    d = weights["session"] * (past.kind != case.kind) + weights["cars"] * (past.many - case.many).abs()
    d = d + weights["first_lap"] * (past["first"] != case.first) + weights["turn"] * (past.turn != case.turn)
    d = d + weights["circuit"] * (past.key != case.key) + weights["years"] * (case.note_time - past.note_time).dt.days / 365.25
    if scale is not None and weights["telemetry"] and np.isfinite(getattr(case, SEEN[0])):
        far = (np.abs(past[SEEN].to_numpy(float) - np.array([getattr(case, c) for c in SEEN], float)) / scale.to_numpy()).mean(1)
        d = d + weights["telemetry"] * np.where(np.isfinite(far), far, 1.0)  # a case without telemetry counts as an ordinary distance away
    return d.to_numpy(float)


def similar(case, every: pd.DataFrame, scale: pd.Series | None = None, weights=WEIGHTS, n: int = NEAREST) -> pd.DataFrame:
    """The most similar cases with the same offence that were noted before this weekend began."""
    past = every[(every.note_time < case.note_time) & (every.weekend != case.weekend) & (every.offence == case.offence)]
    if past.empty:
        return past.assign(far=[])
    return past.assign(far=distance(case, past, scale, weights)).nsmallest(n, "far", keep="first")


def scales(past: pd.DataFrame) -> pd.Series:
    """Typical size of each telemetry value, from past cases only."""
    return past[SEEN].astype(float).std().clip(lower=1e-6)


assert set(SEEN) <= set(FEATURES)
