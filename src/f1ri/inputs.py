"""Model inputs for the steward task, and the guard that stops the answer from leaking into them."""

import re

import pandas as pd

from . import gitstore as g
from . import text as t

# The only columns a steward model may see. All of them come from the note itself.
INPUT_COLUMNS = ["id", "year", "event", "session", "note_time", "note", "lap", "n_cars", "offence"]
OUTCOME_WORDS = re.compile(
    r"NO (FURTHER )?(INVESTIGATION|ACTION)|PENALTY (FOR|SERVED)|SECOND (TIME )?PENALTY|REPRIMAND|REVIEWED|WARNING FOR|"
    r"WILL BE INVESTIGATED|UNDER INVESTIGATION|NO LASTING ADVANTAGE|DISQUALIF|GRID (POSITION|PLACE)S?\b.*DROP|DROP OF|ALLEG|\bFINED\b", re.I)


class LeakError(AssertionError):
    pass


def steward_inputs(incidents: pd.DataFrame) -> pd.DataFrame:
    """Inputs only: no outcome, no later message, no document. Notes that state their own result are dropped."""
    df = incidents[incidents.noted & ~incidents.note_has_outcome]
    return df[INPUT_COLUMNS].reset_index(drop=True)


def note_text(row) -> str:
    """The text a text-only model reads. Car numbers and driver codes are hidden."""
    s = re.sub(r"\d{1,2} ?\([A-Z]{3}\)", "car", row.note)
    return f"{row.session} {s}" + (" firstlap" if row.lap == 1 else "")


def _shingles(s: str, n: int = 5) -> set:
    w = re.findall(r"[a-z0-9]+", t.norm(s).lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def check_no_leak(inputs: pd.DataFrame, rcm: pd.DataFrame, docs: pd.DataFrame) -> None:
    """Raise LeakError if an input holds the outcome, a message sent after the note, or decision document text."""
    extra = set(inputs.columns) - set(INPUT_COLUMNS)
    if extra:
        raise LeakError(f"columns that are not allowed as inputs: {sorted(extra)}")
    if inputs.year.max() > g.LAST:
        raise LeakError("2026 is locked")
    rcm = rcm.assign(text=rcm.msg.map(t.norm), kind=rcm.msg.map(t.message_kind))
    sessions = {k: v for k, v in rcm.groupby(["year", "event", "session"])}
    doc_text = {k: v for k, v in docs.groupby(["year", "key"])}
    cache: dict = {}
    # Both sources use the same standard offence names, so wording found in real notes is not evidence of a leak.
    notes = rcm.msg[rcm.msg.map(t.message_kind) == "noted"].drop_duplicates()
    standard = set().union(*(_shingles(re.sub(r"\([A-Z]{3}\)", "", m)) for m in notes))
    for r in inputs.itertuples():
        values = [str(getattr(r, c)) for c in INPUT_COLUMNS if c not in ("id", "event", "note_time")]
        if any(OUTCOME_WORDS.search(v) for v in values):
            raise LeakError(f"{r.id}: outcome wording in the input")
        key = (r.year, t.event_key(r.year, r.event))
        if key not in cache:
            d = doc_text.get(key)
            cache[key] = set() if d is None else set().union(
                *(_shingles(" ".join(x)) for x in zip(d.title, d.fact, d.decision, d.reason, strict=True)))
        shared = (_shingles(re.sub(r"\([A-Z]{3}\)", "", r.note)) & cache[key]) - standard
        if shared:
            raise LeakError(f"{r.id}: shares wording with a decision document: {sorted(shared)[0]}")
        log = sessions[(r.year, r.event, r.session)]
        later = log[(log.time > r.note_time) & (log.kind != "noted")]
        if any(len(m) > 25 and m in r.note for m in later.text):
            raise LeakError(f"{r.id}: contains a message sent after the note")
        # The strictest check: the text must be exactly the note that race control sent at that moment.
        if not (log.time[log.text == r.note] == r.note_time).any():
            raise LeakError(f"{r.id}: the text is not the race control note sent at {r.note_time}")


def check_features(table: pd.DataFrame) -> None:
    """Telemetry inputs must be exactly the fixed list. Anything else, such as a missing-file flag or an FIA time, is a leak."""
    from .features import FEATURES

    extra = [c for c in table.columns if c not in (*FEATURES, "id")]
    if extra:
        raise LeakError(f"not allowed as telemetry inputs: {extra}")
    if table[FEATURES].isna().any().any():
        raise LeakError("an empty value would tell the model that something is missing")
