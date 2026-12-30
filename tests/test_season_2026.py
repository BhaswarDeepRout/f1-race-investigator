"""The races of 2026 in the app: their pages must show the very values that the locked test worked out, and nothing may mix up two seasons."""

import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
DATA, LOCKED = ROOT / "web" / "public" / "data", Path.home() / "f1data" / "locked" / "2026"
RACES = json.loads((ROOT / "web" / "src" / "lib" / "races.json").read_text(encoding="utf-8"))
NEW = [r["id"] for r in RACES if r["year"] == 2026]
local = pytest.mark.skipif(not (LOCKED / "shared").exists(), reason="needs the tables of the locked test")


def page(race, name):
    return json.loads((DATA / "races" / f"{race}-{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def theirs():
    env = importlib.import_module("140_locked_test").environment(LOCKED.parents[1], 2026)
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "locked_values.py"), *NEW], cwd=ROOT, env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.splitlines()[-1])


def test_there_are_races_of_2026():
    assert len(NEW) >= 9


@local
@pytest.mark.parametrize("race", NEW)
def test_overtake_chances_are_those_of_the_locked_test(race, theirs):
    ours = {f"{x['lap']} {x['front']} {x['back']}": x["chance"] for x in page(race, "overtake")["laps"]}
    assert ours == pytest.approx(theirs[race]["overtake"], abs=0.00051) and len(ours) > 50


@local
@pytest.mark.parametrize("race", NEW)
def test_chances_to_win_are_those_of_the_locked_test(race, theirs):
    ours = page(race, "turning")["chance"]
    assert ours.keys() == theirs[race]["turning"].keys()
    for c, v in ours.items():
        assert [x for x in v if x is not None] == pytest.approx(theirs[race]["turning"][c], abs=0.00051), c


@local
@pytest.mark.parametrize("race", NEW)
def test_steward_chances_are_those_of_the_locked_test(race, theirs):
    d = page(race, "stewards")
    cases = {c["id"]: c["chance"] for c in d["cases"]}
    assert d["before"] == 2026 and cases == pytest.approx({k: v for k, v in theirs[race].get("stewards", {}).items() if k in cases}, abs=0.00051)


@local
@pytest.mark.parametrize("race", NEW)
def test_the_expected_order_misses_by_as_much_as_in_the_locked_test(race, theirs):
    d = page(race, "fit")
    if d["wet"] or "few" in d:
        assert "fit" not in theirs[race]
        return
    off = [abs(t["forecast"] - t["real"]) for t in d["teams"] if t["real"] is not None]
    assert sum(off) / len(off) == pytest.approx(theirs[race]["fit"], abs=0.0011)


@local
@pytest.mark.parametrize("race", NEW)
def test_lap_time_forecasts_are_those_of_the_locked_test(race, theirs):
    d = page(race, "forecast")
    if not d["dry"]:
        assert "forecast" not in theirs[race]
        return
    # The page looks ahead from every lap. The test could score only the laps that were then driven.
    ours = {f"{c} {n} {h + 1}": v for c, q in d["made"].items() for n, x in q.items() for h, v in enumerate(x["change"])}
    old = theirs[race]["forecast"]
    assert old.keys() <= ours.keys() and len(old) > 1000
    assert {k: ours[k] for k in old} == pytest.approx(old, abs=0.00051)


@local
@pytest.mark.parametrize("race", NEW)
def test_the_simulation_has_the_numbers_of_the_locked_test(race):
    ours, old = page(race, "strategy"), json.loads((LOCKED / "strategy" / f"{race}.json").read_text(encoding="utf-8"))
    ours.pop("rules", None)  # the page adds the rule about tyres in words
    old.pop("rules", None)
    assert ours == old
    assert page(race, "overtake")["learned"] == page(race, "turning")["learned"] == [2019, 2025]


@pytest.mark.parametrize("race", NEW)
def test_a_race_of_2026_shows_that_season(race):
    d = json.loads((DATA / "races" / f"{race}.json").read_text(encoding="utf-8"))
    grid = json.loads((ROOT / "web" / "src" / "lib" / "grid.json").read_text(encoding="utf-8"))["2026"]
    cars = [x["code"] for x in d["drivers"]] + d["did_not_start"] + d.get("out_on_lap_1", [])
    assert len(cars) == 22 and set(cars) <= set(grid["drivers"])
    assert len({x["team"] for x in d["drivers"]}) == 11 and {x["team"] for x in d["drivers"]} <= set(grid["teams"])
    assert grid["drivers"]["NOR"]["number"] == 1 and grid["drivers"]["VER"]["number"] == 3
    f = page(race, "fingerprint")
    assert f.get("silent") and not f["answers"] and not f["drivers"]  # the page still draws the corner of the driver that a visitor picks


def test_two_seasons_of_one_circuit_are_two_races():
    names = [r["name"] for r in RACES]
    assert len(set(names)) == len(names) and all(r["name"].endswith(str(r["year"])) and re.match(str(r["year"]), r["id"]) for r in RACES)
    for i in NEW:
        assert json.loads((DATA / "circuits" / f"{i}.json").read_text(encoding="utf-8"))["year"] == 2026


FACTS = json.loads((ROOT / "results" / "facts_2026.json").read_text(encoding="utf-8")) if (ROOT / "results" / "facts_2026.json").exists() else None


@pytest.mark.skipif(not FACTS, reason="the 18 checks have not run yet")
def test_the_18_checks_are_apart_from_the_locked_test():
    locked = json.loads((ROOT / "results" / "locked_2026.json").read_text(encoding="utf-8"))["features"]
    said = json.loads((ROOT / "web" / "src" / "lib" / "facts.json").read_text(encoding="utf-8"))
    every = {x["id"] for x in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")) if x.get("id")}
    assert len(FACTS["checks"]) == 18 and set(FACTS["checks"]) == every - set(locked) and set(said["features"]) == set(FACTS["checks"])
    assert "not a second locked test" in said["note"]
    for k, r in FACTS["checks"].items():
        assert said["features"][k]["answer"] == r["answer"] and r["answer"] in ("agrees", "does not agree", "too few to tell")
        assert r["cases"] >= 10 or r["answer"] == "too few to tell"


@pytest.mark.skipif(not FACTS, reason="the 18 checks have not run yet")
def test_the_words_of_the_18_checks_come_from_the_results():
    M = importlib.import_module("152_facts_words")
    said = json.loads((ROOT / "web" / "src" / "lib" / "facts.json").read_text(encoding="utf-8"))["features"]
    for k, r in FACTS["checks"].items():
        assert (said[k]["against"], said[k]["said"]) == M.words(k, r)
