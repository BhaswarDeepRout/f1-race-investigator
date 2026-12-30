"""The input guard must fail for the outcome, a later message, or decision document text."""

import pandas as pd
import pytest

from f1ri import gitstore as g
from f1ri import inputs as I
from f1ri import text as t

NOTE = "TURN 5 INCIDENT INVOLVING CARS 10 (GAS) AND 27 (HUL) NOTED - CAUSING A COLLISION"
LATER = "FIA STEWARDS: TURN 5 INCIDENT INVOLVING CARS 10 (GAS) AND 27 (HUL) DECISION TO FOLLOW"
T0 = pd.Timestamp("2024-05-05 13:00:00")


@pytest.fixture
def data():
    where = dict(year=2024, event="Test Grand Prix", session="Race")
    rcm = pd.DataFrame([dict(**where, time=T0, msg=NOTE), dict(**where, time=T0 + pd.Timedelta(minutes=5), msg=LATER)])
    docs = pd.DataFrame([dict(year=2024, key="test-grand-prix", title="Car 10", fact="Car 10 collided with Car 27 at the apex of turn 5.",
                              decision="10 second time penalty.", reason="The driver of Car 10 was wholly to blame for the contact.")])
    incidents = pd.DataFrame([dict(**where, id="x", noted=True, note_has_outcome=False, note_time=T0, note=NOTE, lap=5, n_cars=2,
                                   offence="collision", outcome="time_10", group="penalty", status="under_investigation", doc_text="...")])
    return I.steward_inputs(incidents), rcm, docs


def test_clean_input_passes(data):
    I.check_no_leak(*data)
    assert not {"outcome", "group", "status", "doc_text", "rcm_text", "n_notes"} & set(data[0].columns)


def test_outcome_column_fails(data):
    X, rcm, docs = data
    with pytest.raises(I.LeakError, match="not allowed"):
        I.check_no_leak(X.assign(outcome="time_10"), rcm, docs)


@pytest.mark.parametrize("extra,why", [
    (" 10 SECOND TIME PENALTY FOR CAR 10 (GAS)", "outcome wording"),
    (" REVIEWED NO FURTHER INVESTIGATION", "outcome wording"),
    (" ALLEGEDLY", "outcome wording"),
    (" " + LATER, "sent after the note"),
    (" the driver of car 10 was wholly to blame", "decision document"),
    (" SOMETHING ELSE", "not the race control note"),
])
def test_planted_leaks_fail(data, extra, why):
    X, rcm, docs = data
    with pytest.raises(I.LeakError, match=why):
        I.check_no_leak(X.assign(note=X.note + extra), rcm, docs)


def test_message_from_a_later_time_fails(data):
    X, rcm, docs = data
    with pytest.raises(I.LeakError):
        I.check_no_leak(X.assign(note=LATER), rcm, docs)


def test_locked_season_fails(data):
    X, rcm, docs = data
    with pytest.raises(I.LeakError, match="2026"):
        I.check_no_leak(X.assign(year=2026), rcm, docs)


TABLES = g.DATA / "tables"
real = pytest.mark.skipif(not (TABLES / "incidents.parquet").exists(), reason="needs the local data, which is not in the repository")


@real
def test_real_inputs_are_clean():
    inc, rcm, docs = (pd.read_parquet(TABLES / f"{n}.parquet") for n in ("incidents", "rcm", "docs"))
    docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
    X = I.steward_inputs(inc)
    assert len(X) > 1000
    I.check_no_leak(X, rcm, docs)


@real
def test_outcomes_come_after_the_note_and_2026_is_absent():
    inc = pd.read_parquet(TABLES / "incidents.parquet")
    late = inc[inc.noted & inc.rcm_time.notna() & ~inc.note_has_outcome]
    assert (late.rcm_time > late.note_time).all()
    assert inc.id.is_unique
    assert all(pd.read_parquet(TABLES / f"{n}.parquet", columns=["year"]).year.max() == 2025 for n in ("incidents", "rcm", "docs", "sessions"))
