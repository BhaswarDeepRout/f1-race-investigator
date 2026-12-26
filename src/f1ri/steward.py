"""What usually happens to an incident like this one, and which past incidents were like it.

Inputs come from the race control note only. Telemetry may be shown as a fact, but never moves the answer.
"""

import re

import numpy as np
import pandas as pd

from . import text as t
from .features import FEATURES
from .inputs import steward_inputs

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
    x = x[(x.year >= FIRST) & (x.year <= 2025)].merge(incidents[["id", "group", "outcome", "turns", "cars", "source", "doc_path", "rcm_text"]], on="id")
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
    return x.sort_values("note_time", kind="stable").reset_index(drop=True)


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
