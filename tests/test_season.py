"""Batch 6: track fit, upgrade tracker, development race, set-up guess and reliability."""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from f1ri import ahead
from f1ri import parts as Q
from f1ri import reliability as Y
from f1ri import season as N

RESULTS, RACES = ROOT / "results", ROOT / "web" / "public" / "data" / "races"
APP = ("2024-sao-paulo", "2025-abu-dhabi", "2025-monaco")


def read(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def page(race, name):
    return json.loads((RACES / f"{race}-{name}.json").read_text(encoding="utf-8"))


def season(levels, year=2023):
    """Team -> one level a race, as a table."""
    return pd.DataFrame([dict(year=year, event=f"r{i}", date=f"{year}-{i + 1:02d}-01", team=t, v=float(x)) for t, v in levels.items() for i, x in enumerate(v)]
                        ).sort_values(["date", "team"], ignore_index=True)


def circuits(n, year=2023, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame([dict(year=y, event=f"r{i}", date=f"{y}-{i + 1:02d}-01", full=rng.normal(0.6, 0.1), slow=rng.normal(0.2, 0.05), fast=rng.normal(0.1, 0.03))
                         for y in (year - 1, year) for i in range(n)])


# --- Pace against the others ---

def test_a_team_is_measured_against_the_middle_one_and_rain_is_left_out():
    p = pd.DataFrame([dict(year=2023, date="2023-01-01", event="dry", drv=f"{t}{k}", team=t, pace=v + k, wet=False) for t, v in dict(A=-1, B=0, C=2).items() for k in (0, 1)]
                     + [dict(year=2023, date="2023-02-01", event="rain", drv="A0", team="A", pace=0, wet=True)])
    got = N.race_level(p)
    assert set(got.event) == {"dry"} and got.set_index("team").v.to_dict() == {"A": -1, "B": 0, "C": 2}


def test_a_faster_track_in_the_last_part_does_not_make_a_team_quicker():
    rows = [dict(year=2023, date="d", event="e", drv=d, team=d, part=p, time=t * k) for d, t in dict(A=80, B=81, C=82).items() for p, k in ((1, 1.0), (2, 0.98)) if not (d == "C" and p == 2)]
    got = N.qualifying_level(pd.DataFrame(rows)).set_index("team").v
    assert got["C"] - got["B"] == pytest.approx(100 * np.log(82 / 81), abs=1e-6)


# --- Track fit ---

def test_a_forecast_knows_nothing_of_the_race_or_of_anything_later():
    c, d = circuits(8), season(dict(A=np.arange(8) * 0.1, B=np.zeros(8), C=-np.arange(8) * 0.1))
    first = N.forecast(d, N.Circuits(c), 2023, "r5", "2023-06-01")
    later = d.assign(v=np.where(d.date >= "2023-06-01", 99.0, d.v))
    again = N.forecast(later, N.Circuits(c), 2023, "r5", "2023-06-01")
    pd.testing.assert_frame_equal(first, again)
    assert set(first.races) == {5}


def test_the_baselines_are_the_last_race_and_the_average():
    f = N.forecast(season(dict(A=[1, 2, 3, 6], B=[0, 0, 0, 0])), N.Circuits(circuits(5)), 2023, "r4", "2023-05-01").set_index("team")
    assert f["last"]["A"] == 6 and f["average"]["A"] == 3 and 3 < f["recent"]["A"] < 6
    assert f["fit"]["A"] == pytest.approx(f["fit"]["A"]) and f["fit"]["B"] == pytest.approx(0)


def test_the_level_follows_the_newest_races_and_qualifying_counts_for_its_share():
    v, u = np.array([0.0] * 8 + [1.0]), np.array([2.0, 2.0, 2.0])
    assert ahead.moving(v, u, ahead.ALWAYS) == pytest.approx(1 / 9, abs=1e-4) and ahead.moving(v, u, 2.0) > 0.25
    assert ahead.moving(v, u, 4.0, 0.25) == pytest.approx(0.75 * ahead.moving(v, u, 4.0) + 0.5)
    assert ahead.moving(v, u[:1], 4.0, 0.25) == ahead.moving(v, u, 4.0)  # one qualifying is too few


def test_a_race_four_races_ago_counts_half():
    w = N.recent(9)
    assert w[-1] == 1 and w[-5] == pytest.approx(0.5) and w[-9] == pytest.approx(0.25)


def test_too_few_races_give_no_forecast():
    assert N.forecast(season(dict(A=[1, 2])), N.Circuits(circuits(3)), 2023, "r2", "2023-03-01").empty


# --- Upgrade tracker and development race ---

def test_a_real_step_is_found_at_the_right_race():
    rng = np.random.default_rng(1)
    v = np.r_[rng.normal(0.5, 0.1, 9), rng.normal(-0.3, 0.1, 11)]
    clear, k, size = (x[0] for x in N.step(v[None]))
    assert k == 9 and size == pytest.approx(-0.8, abs=0.1) and N.chance_of(v, "step", 500) <= 0.01


def test_the_range_of_starts_holds_the_best_split_and_is_wide_for_a_slow_change():
    sharp, slow = np.r_[np.zeros(9), np.ones(11)] + np.random.default_rng(1).normal(0, 0.05, 20), np.linspace(0, 1, 20)
    assert N.starts(sharp) == (9, 9)
    first, last = N.starts(slow)
    assert first < N.step(slow[None])[1][0] < last or last - first >= 3
    assert N.starts(slow, 0)[0] == N.step(slow[None])[1][0]


def test_the_range_was_chosen_on_2021_to_2023_and_holds_the_start_in_95_percent():
    s = read("season_settings")["start_of_a_change"]
    assert s["used"] == N.WITHIN and next(x for x in s["tried"] if x["within"] == s["used"])["holds"] >= 0.95
    assert all(x["holds"] < 0.95 for x in s["tried"] if x["within"] < s["used"])


def test_monaco_2025_is_warned_about_where_it_is_used():
    for name in ("fit", "upgrades", "development"):
        assert page("2025-monaco", name)["slowed"] and page("2025-abu-dhabi", name)["slowed"] and not page("2024-sao-paulo", name)["slowed"]
    for name in ("upgrades_check", "development_check"):
        d = read(name)["without_monaco_2025"]
        shown = {t: v["without"] for t, v in page("2025-monaco", name.replace("_check", ""))["teams"].items()}
        assert {t["team"] for t in d["teams"] if t["reported"]} == {t for t, v in shown.items() if v["reported"]}


def test_the_page_names_the_changes_of_the_check_and_compares_two_halves():
    found = {(f["year"], f["team"]) for f in read("upgrades_check_2")["found"] if f["reported"]}
    for r in ("2024-sao-paulo", "2025-monaco"):
        teams = page(r, "upgrades")["teams"]
        assert {t for t, v in teams.items() if v["reported"]} == {t for y, t in found if y == int(r[:4])}
        for t in teams.values():
            v = [x for x in t["pace"] if x is not None]
            half = len(v) // 2
            assert t["change"]["size"] == pytest.approx(np.mean(v[half:]) - np.mean(v[:half]), abs=0.002)
            assert set(t["change"]) == {"at", "size", "before", "after", "qualifying"}  # no first and last race: which one it was is not known


def test_every_race_has_the_name_of_a_place():
    names = {d["name"] for r in APP for d in page(r, "upgrades")["days"]}
    assert {"Austria", "Spain", "São Paulo", "Saudi Arabia"} <= names
    assert not [n for n in names if n.endswith(("ian", "ish", "ese", "Dutch", "French"))]


def test_one_odd_race_is_not_a_change():
    v = np.random.default_rng(2).normal(0, 0.1, 20)
    v[10] = 3
    assert N.chance_of(v, "step", 500) > N.SURE


@pytest.mark.parametrize("kind", ["step", "trend"])
def test_noise_alone_is_reported_in_at_most_5_percent(kind):
    rng = np.random.default_rng(3)
    p = [N.chance_of(rng.standard_t(3, 20), kind, 200, seed=i) for i in range(400)]
    assert np.mean(np.array(p) <= N.SURE) <= 0.06


def test_a_trend_is_the_change_from_the_first_race_to_the_last():
    assert N.trend(np.linspace(1, 0, 15)[None])[0] == pytest.approx(-1)


def test_the_kind_of_circuit_is_taken_out_before_a_change_is_looked_for():
    c = circuits(20, seed=5)
    C = N.Circuits(c)
    x = np.array([C.of(2023, f"r{i}")[0] for i in range(20)])
    raw = season(dict(A=0.5 * x, B=np.zeros(20)))
    a = N.without_circuit(raw, C)
    assert a[a.team == "A"].v.std() < 0.75 * raw[raw.team == "A"].v.std()


def test_a_season_needs_twelve_dry_races():
    assert not N.enough(11) and N.enough(12)


# --- Set-up guess ---

def lap(team, straight, slow, n=4, **more):
    return [dict(year=2023, date="d", event="e", team=team, lap=i, straight=straight, slow=slow, fast=np.nan, clear=True, wet=False) | more for i in range(n)]


def test_the_guess_is_speed_on_straights_minus_speed_in_corners():
    t = N.leaning(pd.DataFrame(lap("A", 304, 98) + lap("B", 300, 100) + lap("C", 296, 102))).set_index("team")
    g = N.guess(t, (4, 2))
    assert g["A"] == 2 and g["B"] == 0 and g["C"] == -2


def test_laps_in_traffic_or_rain_and_teams_with_few_laps_are_left_out():
    t = N.leaning(pd.DataFrame(lap("A", 300, 100) + lap("B", 300, 100, n=3) + lap("C", 300, 100, clear=False) + lap("D", 300, 100, wet=True)))
    assert list(t.team) == ["A"]


def test_the_map_colours_only_what_is_measured():
    for r in APP:
        s = page(r, "setup")["sections"]
        assert {x["kind"] for x in s} <= {"straight", "slow", "fast"}
        assert sum(x["end"] - x["start"] for x in s if x["kind"] == "straight") == pytest.approx(0.05, abs=0.006)
        assert sum(x["end"] - x["start"] for x in s) < 0.25


def test_the_set_up_page_shows_two_speeds_and_no_guess():
    d = read("round2_part2_doubts")["setup"]
    beats = min(d["better_than_straights"]["low"], d["better_than_corners"]["low"]) > 0
    state = next(f for f in read("features") if f["n"] == 28)
    assert state["passed_its_check"] is beats and not beats and "no longer guesses" in state["check"]
    for r in APP:
        assert all(set(t) == {"straight", "slow", "fast", "laps"} for t in page(r, "setup")["teams"].values())


def test_the_usual_guess_never_contains_the_race_itself():
    t = pd.DataFrame([dict(year=2023, date=f"2023-0{i + 1}-01", team="A", guess=float(v)) for i, v in enumerate([1, 2, 3, 100, 5])])
    got = N.usual_before(t, "guess")
    assert got[:3].isna().all() and got[3] == 2 and got[4] == pytest.approx(26.5)


def test_the_set_up_page_never_reads_a_speed_trap_or_a_sector_time():
    X = (ROOT / "scripts" / "94_season_data.py").read_text(encoding="utf-8")
    assert '"trap"' not in X and '"sectors"' not in X


SEASON_TELEMETRY = importlib.import_module("f1ri.gitstore").DATA / "shared" / "season_telemetry.parquet"


@pytest.mark.skipif(not SEASON_TELEMETRY.exists(), reason="needs the season tables on this computer")
def test_the_season_tables_hold_no_speed_trap():
    assert not {"trap", "vfl", "vst"} & set(pd.read_parquet(SEASON_TELEMETRY).columns)


# --- Reliability ---

@pytest.mark.parametrize("status, place, noted, end", [
    ("Finished", "1", False, "finished"), ("+2 Laps", "15", True, "finished"), ("Lapped", "12", False, "finished"), ("Engine", "R", False, "mechanical"), ("Power Unit", "R", False, "mechanical"),
    ("Collision", "R", False, "crash"), ("Retired", "R", False, "unknown"), ("Retired", "R", True, "crash"), ("Did not start", "W", False, "did not start"),
    ("Driveshaft", "W", False, "did not start"),
    ("Puncture", "R", False, "other"), ("Disqualified", "D", False, "disqualified"), ("Something new", "R", False, "unknown")])
def test_a_cause_is_only_named_when_a_source_names_it(status, place, noted, end):
    assert Y.kind(status, place, noted) == end


@pytest.mark.parametrize("reason, kind", [
    ("Engine", "mechanical"), ("Collision damage", "crash"), ("Accident", "crash"), ("Front wing damage", "mechanical"), ("Puncture damage", "other"), ("Out of fuel", "other"),
        ("Fuel pressure", "mechanical"),
    ("Brakes", "mechanical"), ("Illness", "other"), ("Withdrew", "unknown"), ("", "unknown")])
def test_a_failure_needs_a_part_of_the_car(reason, kind):
    assert Y.named(reason) == kind


def test_the_reliability_page_and_the_race_report_give_the_same_reasons():
    for r in APP:
        cars = {c["drv"]: c for c in page(r, "reliability")["cars"]}
        record = {c["code"]: c for c in page(r, "report")["cars"]}
        assert {k for k, c in cars.items() if c["end"] in ("mechanical", "crash", "other", "unknown")} == {k for k, c in record.items() if c["end"] == "DNF"}
        assert all(c["why"] == record[k]["why"] for k, c in cars.items() if "why" in c)


def test_a_record_is_not_pulled_and_a_team_without_failures_has_a_range():
    assert Y.record(0, 40)[:2] == (0, 0) and 0.05 < Y.record(0, 40)[2] < 0.12
    s, low, high = Y.record(5, 100)
    assert s == 0.05 and low < s < high and Y.record(50, 1000)[2] < high


def test_a_share_is_pulled_to_the_field_and_its_range_holds_it():
    s, low, high = Y.share(0, 20, 0.1)
    assert 0 < low < s < 0.1 < high and Y.share(5, 1000, 0.1)[0] < Y.share(5, 20, 0.1)[0]
    wide, close = Y.share(3, 30, 0.1), Y.share(30, 300, 0.1)
    assert close[2] - close[1] < wide[2] - wide[1]


# --- Declared parts ---

def test_only_short_names_of_parts_are_read():
    text = "## Oracle Red Bull Racing\n| No. | Updated component | Primary reason | Description |\n|---|---|---|---|\n| 1 | Floor fence | Performance | A long text of the team about air. |\n"
    text += "\nMoneyGram Haas F1 Team\n\nNo updates submitted for this event.\n"
    assert Q.declared(text) == {"Red Bull Racing": ["Floor Fences"], "Haas F1 Team": []}


def test_the_website_has_no_text_of_a_document():
    for r in APP:
        u = page(r, "upgrades")
        names = {p for t in u["teams"].values() for q in t["parts"] for p in q or []}
        assert names and all(len(p) <= 60 and len(p.split()) <= 8 for p in names)
        assert all(x is None or x.startswith("https://www.fia.com/") for x in u["links"])


# --- The checks ---

def test_changes_are_reported_by_chance_in_at_most_5_percent():
    for name in ("upgrades_check", "development_check"):
        assert read(name)["shuffled_share"] <= 0.05


def test_the_page_uses_the_circuit_only_if_it_helped():
    helps = read("fit_check_2")["better_than_without_circuit"]["low"] > 0
    for r in APP:
        assert page(r, "fit")["uses_circuit"] is helps and not helps


def test_the_pages_forecast_with_the_settings_that_were_checked():
    s = read("round2_part2_choices")
    for r in APP:
        fit, dev = page(r, "fit"), page(r, "development")
        assert dict(half=fit["half"], quali=fit["quali"]) == dict(half=dev["half"], quali=dev["quali"]) == s["development"]["setting"]
        # Recent form after the race before is what the page on the circuit expects of this one.
        i = max(k for k, d in enumerate(dev["days"]) if not d["here"] and k < next(j for j, d in enumerate(dev["days"]) if d["here"]))
        for t in fit["teams"]:
            assert t["forecast"] == pytest.approx(dev["teams"][t["team"]]["form"][i], abs=0.0011)


def test_the_app_races_are_reported_alone_and_2026_is_nowhere():
    for name in ("fit", "development", "setup", "reliability"):
        d = read(f"{name}_check")
        assert set((d["speed_trap"] if name == "setup" else d)["app_races"]) == set(APP)
    for r in APP:
        assert all(d["date"] < "2026" for d in page(r, "upgrades")["days"])


def test_the_pages_know_their_own_weekend():
    for r in APP:
        for name in ("upgrades", "development"):
            assert sum(d["here"] for d in page(r, name)["days"]) == 1
    assert page("2024-sao-paulo", "fit")["wet"] and not page("2024-sao-paulo", "setup")["teams"]
