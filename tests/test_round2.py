"""Round 2, part 1: the new parts on made-up cases with a known answer, and the results on file against the words of the app."""

import importlib
import json
import sys

import numpy as np
import pandas as pd
import pytest

from f1ri import chances
from f1ri import gitstore as g
from f1ri import levels as V
from f1ri import mistakes as M
from f1ri import noted as D
from f1ri import steward as W

RESULTS, WEB = g.ROOT / "results", g.ROOT / "web" / "public" / "data" / "races"
APP = ("2024-sao-paulo", "2025-abu-dhabi", "2025-monaco")
SETTINGS = dict(base=0.3, drift=0.1, noise=0.1)


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def teammates(level, pairs):
    """One figure for each pair and season, from true levels."""
    return pd.DataFrame([dict(year=y, drv=a, mate=b, gap=level(a, y) - level(b, y), races=20) for y, a, b in pairs])


# --- Levels ---

def test_a_change_of_teammate_is_not_taken_for_progress():
    true = dict(A=0.0, B=0.3, C=-0.3, D=0.0)
    d = teammates(lambda c, y: true[c], [(2020, "A", "B"), (2020, "C", "D"), (2021, "A", "C"), (2021, "B", "D"), (2022, "A", "C"), (2022, "B", "D")])
    path = V.paths(d, [2020, 2021, 2022], **SETTINGS)
    assert abs(path["A"][-1] - path["A"][0]) < 0.06 and d.gap[2] - d.gap[0] == pytest.approx(0.6)  # the gap to the teammate alone moves by 0.6
    assert path["C"][-1] < path["A"][-1] < path["B"][-1]


def test_real_progress_is_seen_and_the_newest_seasons_count_most():
    d = teammates(lambda c, y: -0.1 * (y - 2018) if c == "A" else 0.0, [(y, "A", "B") for y in range(2018, 2024)])
    years = list(range(2018, 2024))
    path = V.paths(d, years, **SETTINGS)
    assert path["A"][-1] - path["A"][0] < -0.15 and V.drivers(d, years, **SETTINGS)["A"] == pytest.approx(path["A"][-1])
    backwards = V.drivers(d, years[::-1], **SETTINGS)
    assert path["A"][-1] - path["B"][-1] < backwards["A"] - backwards["B"]
    assert all(o != years for o in V.orders(years)) and len(V.orders([1, 2, 3])) == 5


def test_nothing_from_a_later_season_reaches_a_level():
    d = teammates(lambda c, y: 0.0, [(y, "A", "B") for y in (2020, 2021, 2022)])
    wild = d.assign(gap=np.where(d.year == 2022, 9.0, d.gap))
    assert V.drivers(d, [2020, 2021], **SETTINGS) == V.drivers(wild, [2020, 2021], **SETTINGS)


def test_levels_are_pulled_to_zero_and_a_new_name_counts_as_average():
    parts = pd.DataFrame(dict(driver=["A"] * 20 + ["B"], car=["x"] * 21))
    out = V.learn([1.0] * 21, np.ones(21), parts, dict(driver=0.5, car=0.0))
    assert 0 < out["driver"]["B"] < out["driver"]["A"] < 1
    assert V.guess(out, pd.DataFrame(dict(driver=["new"], car=["x"]))) == pytest.approx(0)


def test_two_teammates_are_one_case():
    sys.path.insert(0, str(g.ROOT / "scripts"))
    R = importlib.import_module("111_round2_drivers")
    pace = pd.DataFrame([dict(year=2024, drv=a, mate=b, gap=s) for a, b, n in (("A", "B", 6), ("C", "D", 9), ("C", "E", 2)) for a, b, s in ((a, b, 0.1), (b, a, -0.1)) for _ in range(n)])
    rows = pd.DataFrame([dict(drv=c, year=2024, order=o) for c, o in (("A", 0.2), ("B", 0.2), ("C", 0.4), ("D", 0.6))])
    out = R.pairs_once(rows, pace).order
    assert out.to_dict() == {"A B": pytest.approx(0.2), "C D": pytest.approx(0.5)}
    same = read(RESULTS / "pairs_once.json")["rain"]  # rain lists both teammates too, but its ranges draw whole races
    assert same["pairs_with_the_same_figure_twice"] * 2 == same["rows"] and same["as_before"] == same["each_pair_once"]


@pytest.mark.parametrize("race", APP)
def test_the_progress_page_shows_what_was_checked(race):
    d, year = read(WEB / f"{race}-progress.json")["drivers"], int(race[:4])
    for q in d.values():
        assert all((x["said"] is not None) == (i >= 3) for i, x in enumerate(q["seasons"]))
        assert "change" not in q  # no driver's change is claimed
    if not (g.DATA / "shared" / "form_pace.parquet").exists():
        pytest.skip("needs the pace tables on this computer")
    sys.path.insert(0, str(g.ROOT / "scripts"))
    R, F = importlib.import_module("111_round2_drivers"), importlib.import_module("f1ri.form")
    pace, use = pd.read_parquet(g.DATA / "shared" / "form_pace.parquet"), read(RESULTS / "progress_check_3.json")["settings"] | dict(drift=0.0)
    miss = R.progress_ahead(F.seasons(pace), pace, [year], **use).set_index("drv").order
    for code, q in d.items():
        now = next((x for x in q["seasons"] if x["year"] == year), None)
        if now and now["said"] is not None:
            assert abs(now["said"] - now["gap"]) == pytest.approx(miss[code], abs=0.0015)


# --- Mistake finder ---

RULE = read(RESULTS / "round2_mistakes_choice.json")["rule"]
CLEAR = dict(lost=1.2, next=0.4, times=9.0, slowest=-20.0, way_out=-5.0, later=0.0, lap=5)


def test_each_limit_of_the_finder_matters():
    assert M.passes(CLEAR, RULE) and M.strength(CLEAR, RULE) == pytest.approx(1.5)
    for k, v in dict(lost=0.79, next=1.3, times=5.9).items():
        x = CLEAR | {k: v}
        assert not M.passes(x, RULE) and M.strength(x, RULE) < 1


def test_a_lap_that_slowed_several_cars_is_nobodys_mistake():
    found = [CLEAR | dict(code=c, lap=n) for c, n in (("A", 10), ("B", 10), ("C", 10), ("A", 12), ("B", 12), ("C", 30))]
    assert [(x["code"], x["lap"]) for x in M.alone(found)] == [("A", 12), ("B", 12), ("C", 30)]


def test_a_car_that_brakes_early_may_only_be_lifting():
    assert [M.reading(CLEAR | x) for x in (dict(later=-24.0), {}, dict(slowest=-2.0, way_out=-15.0), dict(slowest=0.0), dict(later=-144.0, slowest=-82.0))] == ["early", "in", "out", "time", "in"]


@pytest.mark.parametrize("race", APP)
def test_the_mistake_page_uses_the_chosen_limits_and_the_checked_figures(race):
    d, check = read(WEB / f"{race}-mistakes.json"), read(RESULTS / "mistake_check_2.json")
    assert d["limits"] == {k: RULE[k] for k in ("lost", "times")} and d["known"] == check["held_out"]
    assert [x["clear"] for x in d["laps"]] == sorted((x["clear"] for x in d["laps"]), reverse=True) and all(x["clear"] >= 1 for x in d["laps"])
    assert pd.Series([x["lap"] for x in d["laps"]]).value_counts().max() < d["cars"] == M.TOGETHER


# --- Messages of race control ---

def test_only_cars_that_carried_on_are_read_and_2026_stays_shut():
    found = [D.SAYS.search(s) for s in ("CAR 44 (HAM) SPUN AND CONTINUED AT TURN 4", "CAR 6 (LAT) OFF TRACK AND CONTINUED",
                                         "CAR 6 (LAT) SPUN AT TURN 3", "YELLOW IN TRACK SECTOR 4")]
    assert [m and m.groups() for m in found] == [("44", "HAM", "SPUN", "4"), ("6", "LAT", "OFF TRACK", None), None, None]
    with pytest.raises(ValueError):
        D.messages([2025, 2026])


def test_the_lap_of_a_message_is_the_last_one_past_that_corner():
    q = pd.DataFrame(dict(lap=[1, 2, 3], lST=[0.0, 100.0, 200.0], sesT=[100.0, 200.0, 300.0]))
    assert D.lap_of(q, 160, 0.5) == 2 and D.lap_of(q, 149, 0.5) == 1 and D.lap_of(q, 160, None) is None


# --- Stewards ---

def test_the_new_steward_model_never_sees_a_later_decision():
    d = pd.DataFrame(dict(weekend="w", session="Race", note_time=pd.to_datetime(["2023-01-01 10:00", "2023-01-01 10:30", "2023-01-01 11:00"]), penalty=[1, 0, 1],
                          decided=pd.to_datetime(["2023-01-01 10:20", "2023-01-01 11:30", None])))
    q = W.weekend_so_far(d)
    assert q.punished.tolist() == [0, 1, 1] and q.decided_before.tolist() == [0, 1, 1] and q.noted_before.tolist() == [0, 1, 2]


def test_a_rare_offence_leans_on_its_family_and_a_training_row_never_on_its_own_weekend():
    a, b = (next(k for k, v in W.FAMILY.items() if v == f) for f in list(dict.fromkeys(W.FAMILY.values()))[:2])
    past = pd.DataFrame(dict(offence=[a] * 40 + [b] * 40, penalty=[1] * 40 + [0] * 40, weekend=["x"] * 20 + ["y"] * 20 + ["x"] * 20 + ["y"] * 20))
    high, low = W.family_usual(past, [a, b])
    assert high > 0.8 and low < 0.2
    alone = past.assign(penalty=[1] * 20 + [0] * 60)
    assert W.left_out(alone)[0] < W.left_out(alone)[25]  # weekend x is judged by y, where nobody was punished


# --- States and words ---

def test_what_the_app_says_follows_the_second_check():
    f = {x["n"]: x for x in read(RESULTS / "features.json")}
    two = {k: read(RESULTS / f"{k}_check_2.json") for k in ("steward", "consistency", "mistake", "slow", "wear", "pressure", "progress")}
    name = {x["id"]: x["n"] for x in read(g.ROOT / "configs" / "features.json") if "id" in x}
    ok = dict(progress=min(v["low"] for v in read(RESULTS / "progress_check_3.json")["better_than"].values()) > 0,  # also against "no driver ever changes"
              stewards=two["steward"]["model_better_by"]["low"] > 0, consistency=two["consistency"]["better_by"]["low"] > 0, tyres=two["wear"]["better_by"]["low"] > 0,
              pressure=any(v["drivers_differ"] for v in two["pressure"]["kinds"].values()))
    for k, v in ok.items():
        assert f[name[k]]["passed_its_check"] == v and f[name[k]]["state"].startswith("round 2 tried")
    assert ok == dict(stewards=False, consistency=False, tyres=False, pressure=False, progress=False)
    for k in ("mistakes", "slow"):  # no real case in an unseen season, so neither passed nor failed
        assert f[name[k]]["passed_its_check"] is None and two[dict(mistakes="mistake", slow="slow")[k]]["usable_in_2024_and_2025"] == 0


def test_the_eight_features_of_part_2_follow_their_checks():
    f = {x["n"]: x for x in read(RESULTS / "features.json")}
    name = {x["id"]: x["n"] for x in read(g.ROOT / "configs" / "features.json") if "id" in x}
    got = {k: f[name[k]]["passed_its_check"] for k in ("fit", "upgrades", "development", "setup", "reliability", "driver-or-car", "rain-switch", "turning")}
    assert got == {k: k == "driver-or-car" for k in got}
    assert f[name["development"]]["before_2026"] == "passed" and f[name["development"]]["in_2026"] == "failed"  # it had passed on 2024 and 2025
    assert all(f[name[k]]["state"].startswith("round 2 tried") for k in got)
    for k in ("fit", "upgrades", "development", "setup", "reliability", "drivercar", "rain", "turning"):
        assert (RESULTS / f"{k}_check.json").exists() and (RESULTS / f"{k}_check_2.json").exists()  # the first result stays beside the new one
    assert "2018 to 2023" in read(RESULTS / "round2_part2_choices.json")["chosen_on"]


def test_one_power_makes_chances_sharper_or_leaves_them():
    p, lap = pd.Series([0.6, 0.3, 0.1, 0.5, 0.5]), pd.Series([0, 0, 0, 1, 1])
    assert list(chances.sharper(p, [lap], 1.0)) == pytest.approx(list(p))
    q = list(chances.sharper(p, [lap], 1.5))
    assert q[0] > 0.6 and sum(q[:3]) == pytest.approx(1) and q[3:] == pytest.approx([0.5, 0.5])


def test_choices_were_made_on_old_seasons_only():
    for k in ("drivers", "stewards", "mistakes", "slow"):
        said = str(read(RESULTS / f"round2_{k}_choice.json")["chosen_on"])
        assert "2024" not in said and "2025" not in said
