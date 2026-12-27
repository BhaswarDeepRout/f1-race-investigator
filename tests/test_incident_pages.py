"""The five incident features on made-up cases with a known answer, and on the files that the website loads."""

import json

import numpy as np
import pandas as pd
import pytest
import torch

from f1ri import agent as A
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import limits as K
from f1ri import looks as K2
from f1ri import mistakes as M
from f1ri import slow as S
from f1ri import steward as W

WEB, RESULTS = g.ROOT / "web" / "public" / "data", g.ROOT / "results"
APP = [r["id"] for r in L.races("replay_races")]


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


# --- Steward agent and penalty consistency ---

def cases():
    t0 = pd.Timestamp("2023-03-01")
    rows = [("a", 0, "collision", 1), ("b", 30, "collision", 0), ("c", 60, "impeding", 1), ("d", 90, "collision", 1), ("e", 90.1, "collision", 0), ("f", 400, "collision", 0)]
    d = pd.DataFrame([dict(id=i, note_time=t0 + pd.Timedelta(days=n), offence=o, penalty=p, year=2023 + n // 365, weekend="w3" if i in "de" else f"w-{i}") for i, n, o, p in rows])
    return d.assign(kind="race", many=2, first=False, turn=True, key="x", n_cars=2, **dict.fromkeys(W.SEEN, np.nan))


def test_similar_cases_are_older_from_another_weekend_and_for_the_same_offence():
    d = cases()
    case = next(d[d.id == "e"].itertuples())
    assert set(W.similar(case, d).id) == {"a", "b"}  # not d (same weekend), not f (later), not c (another offence)


def test_usual_outcome_is_pulled_to_the_average_and_never_leaves_it_for_an_unknown_offence():
    d = cases()
    p, n = W.usual(d, ["collision", "never seen"])
    m = d.penalty.mean()
    assert n.tolist() == [5, 0] and p[1] == pytest.approx(m)
    assert p[0] == pytest.approx((2 + W.HOLD * m) / (5 + W.HOLD))


@pytest.mark.parametrize("race", APP)
def test_incident_files_hold_no_text_of_a_document_and_nothing_from_the_future(race):
    d, year = read(WEB / "races" / f"{race}-stewards.json"), int(race[:4])
    assert d["before"] == year and d["cases"]
    allowed = {"id", "session", "lap", "turn", "at", "cars", "offence", "chance", "known", "known_penalties", "older", "older_penalties", "facts",
               "who", "penalty", "outcome", "t", "link", "official", "similar"}
    for c in d["cases"]:
        assert set(c) <= allowed and set(c["facts"] or {}) <= {"closest", "swapped", "gap", "faster"}
        for q in [c, *c["similar"]]:  # only short words from closed lists, and links to two known places
            assert all(len(str(v)) < 60 for k, v in q.items() if k not in ("link", "cars", "who", "similar", "facts"))
            assert q.get("link", "https://www.fia.com/").startswith(("https://www.fia.com/", "https://github.com/TracingInsights/DDocs/blob/"))
        assert all(q["year"] <= year for q in c["similar"]) and len(c["similar"]) <= d["nearest"]
        assert c["older_penalties"] <= c["older"] and c["known_penalties"] <= c["known"]
        assert c["chance"] == pytest.approx((c["known_penalties"] + d["hold"] * d["average"]) / (c["known"] + d["hold"]), abs=0.002)


def test_the_steward_agent_uses_the_usual_outcome_unless_it_was_beaten():
    r = read(RESULTS / "steward_check.json")
    assert r["model"] == ("regression" if r["regression_better_by"]["low"] > 0 else "usual")
    assert set(r["app_races"]) == set(APP)


def test_the_punished_car_comes_only_from_a_clear_source():
    say = "FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 50 (BEA) - CAUSING A COLLISION"
    assert W.penalised([43, 50], say, np.nan) == [50] and W.penalised([43, 50], "", 50.0) == [50]
    assert W.penalised([43, 50], say, 43.0) == []  # the two sources disagree
    assert W.penalised([43, 50], "", np.nan) == [] and W.penalised([43, 50], say.replace("50 (BEA)", "4 (NOR)"), np.nan) == []
    assert W.penalised([1, 44], "FIA STEWARDS: REPRIMAND FOR CARS 1 (VER) AND 44 (HAM) - IMPEDING", np.nan) == [1, 44]


# --- Track limits ---

def test_a_deleted_lap_counts_once_and_not_when_it_is_given_back():
    where = dict(year=2024, event="Test", session="Race")
    say = ["CAR 1 (VER) TIME 1:20.500 DELETED - TRACK LIMITS AT TURN 4 LAP 7 15:10:00", "CAR 1 (VER) TIME 1:20.500 DELETED - TRACK LIMITS AT TURN 4 LAP 7 15:10:00",
           "CAR 4 (NOR) TIME 1:21.000 DELETED - TRACK LIMITS AT TURN 9 LAP 8 15:12:00", "CAR 4 (NOR) TIME 1:21.000 WILL BE REINSTATED"]
    d = K.from_messages(pd.DataFrame([dict(**where, time=pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=i), msg=m) for i, m in enumerate(say)]))
    assert [(r.car, r.turn, r.time) for r in d.itertuples()] == [(1, 4, 80.5)]


@pytest.mark.parametrize("race", APP)
def test_track_limit_files_add_up(race):
    d, corners = read(WEB / "races" / f"{race}-limits.json"), {c["name"] for c in read(WEB / "circuits" / f"{race}.json")["corners"]}
    assert sum(d["years"][race[:4]].values()) == len(d["laps"])
    assert max(map(int, d["years"])) == int(race[:4]) and min(map(int, d["years"])) >= d["since"]
    assert {q["turn"] for q in d["laps"]} - {None} <= corners


# --- Why is this car slow? ---

N, STEP = 600, 8.0


def made_lap():
    x = np.arange(N)
    v = 300 - 190 * np.exp(-(((x - 150) / 22) ** 2)) - 120 * np.exp(-(((x - 350) / 22) ** 2)) - 90 * np.exp(-(((x - 520) / 18) ** 2))
    d = np.diff(v, append=v[-1])
    return np.column_stack([v, np.where(d < -0.5, 0, 100), (d < -1.5) * 1.0, np.full(N, 6), np.full(N, 11000), np.zeros(N)])


@pytest.mark.parametrize("cause", [c for c in F.CAUSES if c not in ("pit stop",)])
def test_a_recipe_costs_the_time_it_should_and_never_makes_a_lap_faster(cause):
    lap = made_lap()
    base, sh = np.stack([lap] * 6), [F.shape(lap, [0.25, 0.585, 0.866], STEP)] * 6
    gain, fall = F.limits(base[:, :, 0], base[:, :, 1], base[:, :, 2])
    want = np.array([0.8, 1.0, 1.5, 2.0, 2.5, 3.0])
    out = F.put_in([cause], base, sh, STEP, want, gain, fall, np.random.default_rng(0))
    took = (STEP * 3.6 / np.maximum(out[:, :, 0], 15)).sum(1) - (STEP * 3.6 / base[:, :, 0]).sum(1)
    assert np.all(took > 0) and np.all(took <= want + 0.15)  # lifting is set in places of 8 metres
    assert np.abs(took - want)[:4].max() < 0.25


def test_the_faults_kept_for_testing_are_not_in_training():
    for sizes in (F.SIZES, F.BIG, F.ENTRY):
        for a, b in sizes["train"]:
            assert all(b <= lo or a >= hi for lo, hi in sizes["held out"])
    for races in (S.RACES["unseen"], S.RACES["app"]):
        assert all(S.key_of(r)[1] in F.HELD_TRACKS for r in races)
    made = g.DATA / "shared" / "slow"
    if made.exists():
        assert not [f.name for f in made.glob("20??-*.npz") if f.stem.split("-", 1)[1] in F.HELD_TRACKS]


def test_the_agent_cannot_see_a_check_before_it_is_opened():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(4, F.START + F.WIDTH))
    c, other = (A.Cases(q, np.ones((4, A.K)), np.zeros(4)) for q in (x, np.c_[x[:, : F.START], rng.normal(size=(4, F.WIDTH))]))
    none = torch.zeros(4, A.K)
    assert torch.equal(A.state(c, none), A.state(other, none))
    one = none.clone()
    one[:, 2] = 1
    changed = (A.state(c, one) != A.state(other, one)).any(0)
    assert int(changed.sum()) == F.CHECKS[F.NAMES[2]]


def test_the_check_was_done_on_the_accepted_agent():
    choice, check = read(RESULTS / "slow_choice.json"), read(RESULTS / "slow_check.json")
    assert (check["seed"], check["picker"]) == (choice["middle_seed"], choice["picker"])
    middle = next(s for s in choice["seeds"] if s["seed"] == choice["middle_seed"])
    assert choice["picker"] == ("better" if middle["gain"]["low"] > 0 else "copy")
    assert set(check["real_events"]) == {*S.RACES["unseen"], *S.RACES["app"]}


def lap(**more):
    base = dict(in_lap=False, out_lap=False, flag="clear", ahead_s=9.0, ahead_end=9.0, life=5.0, field=0.0, time=91.0, loss=1.0)
    info = dict(rain=False, wet=False, raining=False, wet_now=False, good_age=8.0, ahead=None)
    return pd.Series(base | {k: v for k, v in more.items() if k in base}), info | {k: v for k, v in more.items() if k in info}


def test_facts_come_from_the_timing_data_and_rule_the_other_causes_out():
    assert F.facts_of(*lap()) == [] and set(F.ruled_out(*lap())) == {"pit stop", "flags", "weather", "traffic", "tyre wear"}
    assert F.facts_of(*lap(in_lap=True, flag="safety car")) == ["pit stop", "flags"]
    held = lap(ahead_s=0.6, ahead_end=0.8, ahead=90.9)
    assert F.facts_of(*held) == ["traffic"] and "traffic" not in F.ruled_out(*held)
    assert F.facts_of(*lap(ahead_s=0.6, ahead_end=0.8, ahead=90.1)) == []  # the car ahead was no slower than this car's own good laps
    assert "tyre wear" not in F.ruled_out(*lap(life=20.0)) and "weather" not in F.ruled_out(*lap(raining=True))


def test_a_ruled_out_cause_never_gets_a_chance_and_an_unsure_network_names_nothing():
    torch.manual_seed(0)
    c = A.Cases(np.random.default_rng(0).normal(size=(50, F.START + F.WIDTH)), np.ones((50, A.K)), np.zeros(50))
    gone = np.zeros((50, len(F.CAUSES)), bool)
    gone[:, [F.CAUSES.index(k) for k in ("pit stop", "flags")]] = True
    opened, p = A.run(A.Small(A.K + 1), A.Small(len(F.CAUSES)), c, start=F.FIRST, out=gone)
    assert float(p[torch.tensor(gone)].max()) == 0 and torch.allclose(p.sum(1), torch.ones(50))
    assert bool(opened[:, [F.NAMES.index(k) for k in F.FIRST]].all())
    assert set(A.answers(p, 1.01).tolist()) == {F.CAUSES.index("not enough evidence")}


def test_the_simplest_reader_that_is_good_enough_is_used_and_only_its_score_is_quoted():
    r, page, web = read(RESULTS / "slow_looks.json"), read(RESULTS / "slow_page_check.json"), read(WEB / "slow-reader.json")
    best = "tree" if r["gains"]["tree minus rule"]["low"] > 0 else "rule"
    assert r["reader"] == ("network" if r["gains"][f"network minus {best}"]["low"] > 0 else best)
    enough = [int(k) for k, v in r["by_limit"].items() if v["right_when_it_does"] is not None and v["right_when_it_does"] >= 0.8]
    assert r["limit"] == page["limit"] == web["limit"] == (min(enough) if enough else 95) / 100
    assert all(v["left_out_but_said"] == 0 for v in page["app_races"].values())
    f = next(x for x in read(RESULTS / "features.json") if x["n"] == 3)
    assert "artificial faults only" in f["state"] and f["passed_its_check"] is None and "87% after" not in f["check"]
    assert f"right in {100 * r['unseen'][r['reader']]['right_when_it_does']:.0f}% of those" in f["check"]


def test_what_the_timing_data_can_show_is_never_what_a_lap_looks_like():
    age = np.array([5.0, 20.0, 5.0])
    out = K2.left_out(age, np.array([8.0, 8.0, np.nan]))
    for c in F.FACTS:
        assert out[:, F.CAUSES.index(c)].all()
    assert out[:, F.CAUSES.index("tyre wear")].tolist() == [True, False, False]
    p = K2.without(np.eye(len(F.CAUSES))[[F.CAUSES.index("pit stop")] * 3], out)
    assert (p.argmax(1) == K2.NONE).all() and np.allclose(p.sum(1), 1)


def test_the_hand_written_rule_reads_the_recipes_it_was_written_for():
    x, can = np.zeros((2, F.START + F.WIDTH)), np.ones((2, len(F.NAMES)))
    x[0, F.START + F.AT["straights"].start] = -1.5  # 15 km/h slower at the end of the straights
    p = K2.by_rule(x, can, K2.left_out(np.zeros(2), np.zeros(2)))
    assert p.argmax(1).tolist() == [F.CAUSES.index("loss of power"), K2.NONE]


# --- Mistake finder ---

class Race:
    """One driver, one corner that matters, and laps of 600 places."""

    step, corners = STEP, [dict(name=str(i + 1), at=a) for i, a in enumerate((0.25, 0.585, 0.866))]

    def __init__(self, bad):
        self.good, self.bad = made_lap(), bad
        self.points = np.zeros((2, N, 6))

    def lap(self, drv, lap):
        return self.bad if lap == 9 else self.good

    def usual(self, drv, good):
        return self.good


def looked(bad, f=None):
    f = f or Race(bad)
    f.bad = bad
    t = [(STEP * 3.6 / q[:, 0]).sum() for q in (f.good, bad)]
    r = pd.Series(dict(drv="A", lap=9, time=t[1], loss=t[1] - t[0], good=[1, 2, 3]))
    return M.look(f, r, {"A": np.full(3, 0.05)})


def test_a_sudden_loss_in_one_corner_is_found_there_and_a_slow_lap_is_not():
    bad = made_lap()
    bad[340:385, 0] -= 60
    q = looked(bad)
    assert q["found"] and q["corner"] == "2"
    everywhere = made_lap()
    everywhere[:, 0] *= 0.98
    assert not looked(everywhere)["found"]


def test_braking_much_earlier_is_not_called_a_mistake():
    late, early = made_lap(), made_lap()
    for q, first in ((late, 341), (early, 331)):  # 80 metres apart, with the same loss
        q[340:385, 0] -= 60
        q[300:350, 2] = np.arange(300, 350) >= first
    f = Race(None)
    f.good[300:350, 2] = np.arange(300, 350) >= 341
    assert looked(late, f)["found"] and not looked(early, f)["found"]


def test_labels_say_who_made_them_and_every_word_about_mistakes_says_possible():
    assert "not a person" in read(RESULTS / "mistake_labels.json")["labelled_by"]
    assert all(v.startswith("possible") for v in M.KINDS.values())


@pytest.mark.parametrize("race", APP)
def test_slow_and_mistake_files_fit_the_race(race):
    slow, found, file = (read(WEB / "races" / f"{race}{w}.json") for w in ("-slow", "-mistakes", ""))
    laps = {d["code"]: len(d["laps"]["time"]) for d in file["drivers"]}
    assert all(q["lap"] <= laps[q["code"]] for q in [*slow["laps"], *found["laps"]])
    assert slow["checks"] == F.CHECKS and slow["causes"] == F.CAUSES
    for q in slow["laps"]:
        assert q["loss"] >= F.SLOW - 0.005 and len(q["x"]) == F.START + F.WIDTH and len(q["can"]) == A.K
        assert q["where"] is None or abs(sum(q["where"]) - q["loss"]) < 0.25
    assert all(q["lost"] >= found["limits"]["lost"] - 0.005 for q in found["laps"])
