from types import SimpleNamespace

import pandas as pd

from f1ri import incidents as inc

T0 = pd.Timestamp("2024-05-05 13:00:00")
AB = "CARS 10 (GAS) AND 27 (HUL)"


def session(*msgs):
    rows = [SimpleNamespace(year=2024, event="Test Grand Prix", session="Race", i=i, time=T0 + pd.Timedelta(minutes=m), msg=s, lap=5)
            for i, (m, s) in enumerate(msgs)]
    return inc.build_session(rows)[0]


def doc(**k):
    base = dict(path="p", session="Race", car=10, fact="Car 10 collided with Car 27 in turn 5.", title="Car 10", offence_class="collision",
                outcome="time_10", incident_min=13 * 60 - 3, date="2024-05-05")
    return SimpleNamespace(**(base | k))


def linked(incs, *docs):
    return {k: v["outcome"] for k, v in inc.link_docs(incs, list(docs), 0).items()}


def test_penalty_goes_to_the_right_incident():
    a, b = session((0, f"TURN 5 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"), (1, "INCIDENT INVOLVING CAR 10 (GAS) NOTED - TRACK LIMITS"),
                   (4, "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - TRACK LIMITS"))
    assert a.result() is None and b.result() == "time_5"


def test_two_equal_candidates_stay_unlinked():
    incs = session((0, f"TURN 5 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"), (9, f"TURN 8 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"),
                   (12, "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 10 (GAS) - CAUSING A COLLISION"))
    assert [i.result() for i in incs] == [None, None]


def test_pit_speeding_is_not_the_result_of_an_unnamed_collision():
    incs = session((0, f"TURN 5 INCIDENT INVOLVING {AB} NOTED"), (2, f"TURN 5 INCIDENT INVOLVING {AB} UNDER INVESTIGATION"),
                   (5, "5 SECOND TIME PENALTY FOR CAR 10 (GAS) - SPEEDING IN THE PIT LANE"))
    assert incs[0].result() is None


def test_repeated_note_is_one_incident_but_a_later_lap_is_not():
    n = f"TURN 5 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"
    assert len(session((0, n), (1, n))) == 1
    assert len(session((0, n), (30, n))) == 2


def test_clearing_one_of_many_cars_is_not_a_result():
    incs = session((0, "INCIDENT INVOLVING CARS 1 (VER), 4 (NOR) AND 5 (VET) NOTED - YELLOW FLAG INFRINGEMENT"),
                   (3, "INCIDENT INVOLVING CAR 1 (VER) REVIEWED NO FURTHER INVESTIGATION - YELLOW FLAG INFRINGEMENT"))
    assert incs[0].result() is None


def test_document_must_agree_on_other_car_turn_and_time():
    incs = session((0, f"TURN 5 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"))
    assert linked(incs, doc()) == {0: "time_10"}
    assert linked(incs, doc(fact="Car 10 collided with Car 44 in turn 5.")) == {}
    assert linked(incs, doc(fact="Car 10 collided with Car 27 in turn 12.")) == {}
    assert linked(incs, doc(incident_min=13 * 60 - 90)) == {}
    assert linked(incs, doc(session="Sprint")) == {}


def test_documents_that_disagree_leave_the_incident_unlinked():
    incs = session((0, f"TURN 5 INCIDENT INVOLVING {AB} NOTED - CAUSING A COLLISION"))
    assert linked(incs, doc(), doc(path="q", outcome="none", incident_min=13 * 60 - 2)) == {0: None}
