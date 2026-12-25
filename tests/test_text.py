import pytest

from f1ri import text as t


@pytest.mark.parametrize("msg,kind,outcome", [
    ("TURN 5 INCIDENT INVOLVING CARS 10 (GAS) AND 27 (HUL) NOTED - CAUSING A COLLISION", "noted", None),
    ("TURN 5 INCIDENT INVOLVING CARS 10 (GAS) AND 27 (HUL) NOTED - NO INVESTIGATION NECESSARY", "no_action", "none"),
    ("FIA STEWARDS: TURN 4 INCIDENT INVOLVING CAR 1 (VER) REVIEWED NO FURTHER INVESTIGATION", "no_action", "none"),
    ("FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 18 (STR) - TRACK LIMITS", "penalty", "time_5"),
    ("FIA STEWARDS: 10 SECOND STOP/GO PENALTY FOR CAR 18 (STR) - UNSAFE CONDITION", "penalty", "drive_through_or_heavier"),
    ("FIA STEWARDS: PENALTY SERVED - DRIVE THROUGH PENALTY FOR CAR 2 (SAR) - SPEEDING IN THE PIT LANE", None, None),
    ("BLACK AND WHITE FLAG FOR CAR 4 (NOR) - TRACK LIMITS", "bw_flag", None),
    ("TURN 1 INCIDENT INVOLVING CAR 4 (NOR) WILL BE INVESTIGATED AFTER THE RACE", "after", None),
])
def test_messages(msg, kind, outcome):
    assert t.message_kind(msg) == kind
    assert t.message_outcome(msg) == outcome


def test_note_fields():
    msg = "LAP 3, TURNS 7 TO 9 INCIDENT INVOLVING CARS 5 (VET) AND 22 (TSU) NOTED - IMPEDING"
    assert t.cars_in(msg) == (5, 22)
    assert t.turns_in(msg) == (7, 8, 9)
    assert t.lap_in(msg) == 3
    assert t.message_offence(msg) == "impeding"


def test_turn_does_not_swallow_a_car_number():
    assert t.turns_in("TURN 4 AND 10 (GAS) NOTED") == (4,)


@pytest.mark.parametrize("decision,outcome", [
    ("No further action.", "none"), ("10 second time penalty. 2 penalty points", "time_10"), ("Ten Second", "time_10"),
    ("Drop of 3 grid positions for the next Race", "grid"), ("Reprimand (Driving). This is the 1st reprimand", "reprimand"),
    ("The competitor (Team) is fined €5,000.", "fine"), ("Warning.", "warning"), ("Disqualified from the Race.", "drive_through_or_heavier"),
    ("No penalty is applied.", "none"), ("Deletion of lap time (1:33.785)", "lap_deleted"), ("", None),
])
def test_document_outcomes(decision, outcome):
    assert t.document_outcome(decision) == outcome


def test_event_names_match_between_sources():
    assert t.event_key(2023, "são-paulo-grand-prix") == t.event_key(2023, "São Paulo Grand Prix")
    assert t.event_key(2021, "brazilian-grand-prix") == t.event_key(2021, "São Paulo Grand Prix")
    assert t.event_key(2019, "brazilian-grand-prix") == "brazilian-grand-prix"
