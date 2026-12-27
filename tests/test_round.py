"""Batch 7: driver or car, rain switch point, season what-if, ask about a race and the race report."""

import copy
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from f1ri import drivercar as D
from f1ri import rain as W
from f1ri import report as P

ROOT = Path(__file__).resolve().parents[1]
RESULTS, DATA = ROOT / "results", ROOT / "web" / "public" / "data"
APP = ("2024-sao-paulo", "2025-abu-dhabi", "2025-monaco")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


# --- Driver or car ---

def made(seasons, drivers, cars, races=20, noise=0.1, seed=0):
    """Season -> team -> its two drivers, with a known part for every driver and car. In percent of a lap, minus is quicker."""
    rng, rows = np.random.default_rng(seed), []
    for year, teams in seasons.items():
        for i in range(races):
            for team, pair in teams.items():
                rows += [dict(year=year, event=f"r{i:02d}", date=f"{year}-{1 + i // 28:02d}-{1 + i % 28:02d}", drv=d, team=team, wet=False,
                              pace=drivers[d] + cars[team, year] + rng.normal(0, noise)) for d in pair]
    return pd.DataFrame(rows)


DRIVERS = dict(A=-0.3, B=0.0, C=0.1, E=0.2, G=-0.1, H=0.1)
CARS = {("X", 2021): -0.8, ("X", 2022): 0.5, ("Y", 2021): 0.4, ("Y", 2022): -0.6, ("Z", 2021): 0.1, ("Z", 2022): 0.1}
MOVES = {2021: dict(X="AB", Y="CE", Z="GH"), 2022: dict(X="AC", Y="BG", Z="EH")}


def test_the_parts_of_driver_and_car_are_found_when_drivers_change_teams():
    f = D.parts(D.table(made(MOVES, DRIVERS, CARS)))
    for a, b in (("A", "B"), ("A", "C"), ("B", "E"), ("G", "H")):
        assert f["driver"][a] - f["driver"][b] == pytest.approx(DRIVERS[a] - DRIVERS[b], abs=0.12)
    assert f["car"]["X 2022"] - f["car"]["X 2021"] == pytest.approx(1.3, abs=0.2)


def test_only_a_driver_who_changes_teams_tells_a_quick_car_from_two_quick_drivers():
    """Both drivers of X quicker by 0.5 and their car slower by 0.5 gives the same lap times. Only if one of them leaves does the data differ."""
    quick = DRIVERS | dict(A=DRIVERS["A"] - 0.5, B=DRIVERS["B"] - 0.5)
    slow = {k: v + 0.5 * (k[0] == "X") for k, v in CARS.items()}
    fixed = {y: dict(X="AB", Y="CE", Z="GH") for y in (2021, 2022)}
    one, other = (D.parts(D.table(made(fixed, *truth)))["driver"] for truth in ((DRIVERS, CARS), (quick, slow)))
    assert one["A"] == pytest.approx(other["A"], abs=1e-6)
    one, other = (D.parts(D.table(made(MOVES, *truth)))["driver"] for truth in ((DRIVERS, CARS), (quick, slow)))
    assert one["A"] - other["A"] > 0.2


def test_a_new_pair_is_predicted_from_earlier_races_only():
    d = made(MOVES, DRIVERS, CARS)
    first = D.new_pairs(D.table(d), [2022])
    assert {(r.a, r.b) for r in first.itertuples()} == {("A", "C"), ("B", "G"), ("E", "H")} and first.ok.all()
    later = d.assign(pace=np.where((d.year == 2022) & (d.drv == "A"), 9.0, d.pace))
    again = D.new_pairs(D.table(later), [2022])
    assert np.allclose(first.says, again.says) and np.allclose(first.old, again.old) and not np.allclose(first.real, again.real)


def test_a_wet_race_is_not_used_for_driver_or_car():
    d = made(MOVES, DRIVERS, CARS)
    d.loc[(d.event == "r03") & (d.drv == "A"), "wet"] = True
    assert "r03" not in set(D.table(d).event)


def test_driver_or_car_says_too_few_cases_and_the_app_races_stand_alone():
    c = read(RESULTS / "drivercar_check.json")
    assert c["pairs"] == len(c["list"]) < c["least"] == 10 and set(c["app"]) == set(APP) and c["app"]["2024-sao-paulo"] == dict(wet=True)
    assert "fingerprint" not in (ROOT / "scripts" / "98_driver_and_rain_checks.py").read_text(encoding="utf-8").lower()
    state = {f.get("n"): f for f in read(RESULTS / "features.json")}
    assert "too few cases" in state[15]["state"] and "too few cases" in state[34]["state"]


# --- Rain switch point ---

def drying(cross=20, n=30, seed=0, slow=0.0):
    """A drying track: the slick gets quicker by half a second a lap against the intermediate and is quicker from lap `cross` on. `slow` is added to the drivers who change first."""
    rng, rows = np.random.default_rng(seed), []
    for i in range(12):
        change = 15 + i
        level = (slow if i < 4 else 0) + rng.normal(0, 0.3)
        for lap in range(2, n + 1):
            new = lap >= change
            time = 90 + level + (0.5 * (cross - 0.5 - lap) if new else 0) + rng.normal(0, 0.15)
            rows.append(dict(drv=f"D{i:02d}", lap=lap, kind="S" if new else "I", time=time))
    return pd.DataFrame(rows)


def crossed(laps, at=20):
    d = W.near(laps, at, "I", "S")
    f = W.fit(d, "S", np.arange(at - W.AROUND, at + W.AROUND + 1))
    both = sorted(set(d.lap[d.kind == "S"]) & set(d.lap[d.kind == "I"]))
    return W.crossing(f, both[0], both[-1])


def test_the_crossing_of_two_tyres_is_found():
    point, low, high = crossed(drying())
    assert abs(point - 20) <= 1 and low <= 20 <= high


def test_slow_drivers_on_the_new_tyre_do_not_move_the_crossing():
    assert abs(crossed(drying(slow=2.0))[0] - 20) <= 1.5


def test_what_was_known_on_a_lap_uses_no_later_lap():
    laps = drying()
    lap = W.known(laps, 20, "I", "S")
    assert lap is not None and lap >= 20
    broken = laps.assign(time=np.where(laps.lap > lap, 50.0, laps.time))
    assert W.known(broken, 20, "I", "S") == lap


def test_too_few_laps_give_no_switch_point():
    d = drying()
    few = d[(d.kind == "I") | (d.drv.isin(["D00", "D01"]))]
    assert not W.enough(W.near(few, 20, "I", "S"), "I", "S")["ok"]
    assert W.enough(W.near(d, 20, "I", "S"), "I", "S")["ok"]


def test_no_unseen_or_app_race_is_given_a_switch_point_that_the_check_does_not_list():
    c, page = read(RESULTS / "rain_check.json"), read(DATA / "rain.json")
    assert c["changes_measured"] < c["least"] == 10
    shown = {f"{r['year']} {r['event']}": sum(x["point"] is not None for x in r["changes"]) for r in page["races"] if r["year"] >= 2024}
    assert sum(shown.values()) == c["with_switch_point"] and set(page["app"]) == set(APP)


# --- Season what-if ---

def test_the_real_rules_give_the_official_standings_and_a_simpler_table_does_not():
    c = read(RESULTS / "standings_check.json")
    assert c["wrong"] == 0 and c["rows"] == 253 and c["baseline_wrong"] > 100


def test_the_season_files_hold_no_points():
    for p in (DATA / "seasons").glob("*.json"):
        s = read(p)
        assert s["year"] <= 2025 and "points" not in json.dumps(s["races"])


# --- Ask about a race ---

def test_the_first_score_is_kept_and_its_questions_are_the_committed_ones():
    first, now, asked = read(RESULTS / "ask_first.json"), read(RESULTS / "ask_check.json"), read(ROOT / "configs" / "questions.json")["questions"]
    assert [r["q"] for r in first["rows"]] == [q["q"] for q in asked] == [r["q"] for r in now["rows"]] and len(asked) == 60
    assert sum(not q["can"] for q in asked) >= 15
    assert first["right"] + first["wrong"] + first["refused"] == first["can"] == 45
    page = read(ROOT / "web" / "src" / "lib" / "ask-score.json")
    assert all(page[k] == first[k] for k in ("right", "wrong", "refused", "can", "cannot", "cannot_right"))


def test_own_questions_alone_are_not_a_pass():
    tests, page = [read(RESULTS / f"{n}.json") for n in ("ask_outside", "ask_outside_2")], read(ROOT / "web" / "src" / "lib" / "ask-score.json")["outside"]
    for outside, shown in zip(tests, page, strict=True):
        assert outside["answered"] + outside["wrong"] + outside["unclear"] + outside["refused"] == outside["questions"] == 60
        assert all(outside[k] == v for k, v in shown.items())
    row = next(f for f in read(RESULTS / "features.json") if f["n"] == 19)
    assert tests[0]["wrong"] > 3 >= tests[1]["wrong"] and tests[1]["refused"] > 30
    assert row["passed_its_check"] is False and row["state"].endswith("rarely wrong, but refuses most outside questions")


# --- Race report ---

def sources(race):
    saved = read(DATA / "races" / f"{race}-report.json")
    files = {k: read(DATA / "races" / f"{race}-{k}.json") for k in ("pace", "racecraft", "safety", "turning", "limits", "stewards", "reliability")}
    return saved["sentences"], files | dict(record=read(RESULTS / "race_records.json")[record_of(race)], features=read(ROOT / "web" / "src" / "lib" / "features.json"),
                                            official=read(ROOT / "configs" / "official_standings.json"), names=P.names())


def record_of(race):
    return f"{race[:4]} {race[5:]}-grand-prix"


@pytest.mark.parametrize("race", APP)
def test_every_value_in_a_report_is_traced_and_a_changed_one_is_found(race):
    sentences, files = sources(race)
    assert P.check(sentences, files) == []
    for i, s in enumerate(sentences):
        for k, x in enumerate(s["facts"]):
            wrong = copy.deepcopy(sentences)
            digit = re.search(r"\d", x["v"])
            wrong[i]["facts"][k]["v"] = x["v"][: digit.start()] + str((int(digit[0]) + 1) % 10) + x["v"][digit.end():] if digit else x["v"] + "x"
            assert P.check(wrong, files), f"not noticed: {x}"


def test_a_number_a_name_or_a_lap_without_a_source_is_found():
    sentences, files = sources(APP[0])
    for pattern in ("The race had 3 leaders.", "The race had three leaders.", "Verstappen was quick."):
        assert P.check([dict(part="lead", pattern=pattern, facts=[], lap=None)], files)
    free = next(s for s in sentences if not s["lap"])
    assert P.check([dict(free, lap=5)], files)


def test_a_changed_result_is_found_too():
    sentences, files = sources(APP[2])
    files = copy.deepcopy(files)
    files["record"]["podium"][0], files["record"]["podium"][1] = files["record"]["podium"][1], files["record"]["podium"][0]
    assert P.check(sentences, files)


def test_the_saved_records_of_all_races_give_the_checked_sentences():
    records, c = read(RESULTS / "race_records.json"), read(RESULTS / "report_check.json")
    count = 0
    for d in records.values():
        r = P.Report(dict(record=d))
        P.basics(r)
        assert P.check(r.sentences, r.files) == []
        count += len(r.sentences)
    assert (len(records), count, c["untraced"]) == (c["races"], c["sentences"], 0) and c["podium_right"] == c["races"]
    assert not [k for k in records if k.startswith("2026")]
