"""Round 2, part 3: the audit, what was chosen on older seasons, and what each page then uses."""

import json
import sys

import numpy as np
import pandas as pd
import pytest

from f1ri import racecraft as K
from f1ri.gitstore import ROOT

sys.path.insert(0, str(ROOT / "scripts"))


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


AUDIT, AFTER, CHOSEN, LOOK = read("configs/audit.json"), read("results/audit_after.json"), read("results/round2_part3_choices.json"), read("results/round2_part3_look.json")
APP = {"2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"}


def test_the_audit_covers_the_20_features_that_had_no_second_round():
    assert sorted(v["n"] for v in AUDIT.values()) == [4, 5, 6, 8, 10, 13, 16, 17, 18, 19, 20, 22, 23, 24, 25, 27, 31, 32, 33, 35]
    for k, v in AUDIT.items():
        assert v["loses"] == (v["passed_before"] and any(a in ("no", "not shown") for a in v["answers"].values())), k


def test_choices_use_no_season_after_2023():
    for k, v in CHOSEN.items():
        for q in v.values() if k == "order_by_speed" else [v]:
            assert max(q.get("seasons", [2018])) <= 2023, k
    assert all(int(r[:4]) <= 2023 for r in CHOSEN["racecraft"]["races"]) and all(int(r[:4]) <= 2023 for r in CHOSEN["order_by_speed"])


def test_the_look_uses_what_was_chosen_before_it():
    for k, v in LOOK.items():
        if "chosen" in v:
            assert v["chosen"] == CHOSEN[k]["chosen"], k


def test_a_feature_gets_passed_back_only_with_every_failed_question_put_right():
    state = {f["n"]: f for f in read("results/features.json")}
    for k, v in AUDIT.items():
        failed, a = {q for q, x in v["answers"].items() if x in ("no", "not shown")}, AFTER[k]
        if a["passed_now"]:
            assert a["old_check_holds"] and all(a["put_right"][q] for q in failed), k
        assert (state[v["n"]]["passed_its_check"] is True) == (a["passed_now"] and state[v["n"]].get("in_2026") != "failed"
                                                                and "missed its limit" not in state[v["n"]]["state"]), k  # 2026 can only take it away
    assert AFTER["ask"]["passed_now"]  # only since the fourth set of outside questions


def test_every_gain_that_counts_has_ten_cases():
    for k in ("fingerprint", "teammates", "ghost", "pits", "pace", "overtake", "following", "similar", "what-if", "strategist"):
        assert LOOK[k]["cases"] >= 10, k


def test_the_figures_of_the_apps_races_stand_apart():
    for k, v in LOOK.items():
        if isinstance(v, dict) and "app_races" in v:
            assert set(v["app_races"]) <= APP, k


def test_the_page_counts_every_change_without_a_stop_except_flags_and_teammates():
    d = pd.DataFrame(dict(why=["pass", "pit stop", "car failing", "flag", "teammate moved over"], by=list("ABCDE")))
    assert K.counted_as_overtakes(d).by.tolist() == ["A", "C"]


def test_the_forecast_of_the_page_does_not_see_the_tyres():
    import importlib

    T, rng, n = importlib.import_module("56_tyres"), np.random.default_rng(0), 40
    r = pd.DataFrame({k: rng.normal(size=n) for k in ("last", "slope", "field", "near", "wear_before", "fuel_before", "line", "two")})
    r = r.assign(h=rng.integers(1, 11, n), age=rng.integers(1, 30, n), lap=rng.integers(5, 50, n), kind="SOFT")
    r["last_two"] = r["last"]
    other = r.assign(kind="HARD", age=r.age + 9, wear_before=r.wear_before + 1)
    assert T.table(r, False).equals(T.table(other, False)) and not T.table(r).equals(T.table(other))


def test_pit_figures_come_from_stops_before_the_race():
    stops = __import__("f1ri.gitstore", fromlist=["DATA"]).DATA / "shared" / "normal_stops.parquet"
    if not stops.exists():
        pytest.skip("needs the table of pit stops on this computer")
    d = pd.read_parquet(stops)
    for race, (y, e) in {"2025-monaco": (2025, "monaco-grand-prix"), "2025-abu-dhabi": (2025, "abu-dhabi-grand-prix"), "2024-sao-paulo": (2024, "sao-paulo-grand-prix")}.items():
        n = d[(d.year == y) & (d.event == e)]["round"].iloc[0]
        for team, c in read(f"web/public/data/races/{race}-pits.json")["crews"].items():
            assert c["stops"] == int(((d.year == y) & (d["round"] < n) & (d.team == team) & d.over.notna()).sum()), (race, team)
            assert ("over" in c) == (c["stops"] >= 5)
