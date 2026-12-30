"""The five features of batch 5 on made-up cases with a known answer, for leaks from later laps, and on the files that the website loads."""

import importlib
import json
import sys

import numpy as np
import pandas as pd
import pytest

from f1ri import chances as C
from f1ri import following as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import passing as R
from f1ri import racecraft as K
from f1ri import safety as Z
from f1ri import strategy as Y
from f1ri import text as t

sys.path.insert(0, str(g.ROOT / "scripts"))
WEB, RESULTS, SHARED = g.ROOT / "web" / "public" / "data" / "races", g.ROOT / "results", g.DATA / "shared"
APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
HERE = pytest.mark.skipif(not (SHARED / "chain_win.parquet").exists(), reason="needs the race tables on this computer")


def upto(rows, n):
    d = pd.DataFrame(rows)
    return d[d.lap <= n].reset_index(drop=True)


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def race(order, team="1234", **more):
    """A race from the order at the line after each lap, with cars 0.5 seconds apart and laps of 90 seconds. `more` changes single cells: name=[(driver, lap, value)]."""
    at, rows = {c: 0.5 * i for i, c in enumerate(order[0])}, []
    for n, now in enumerate(order, 1):
        for i, c in enumerate(now):
            end = 90.0 * n + 0.5 * i
            rows.append(dict(drv=c, team=team["ABCD".index(c)], lap=n, lST=at[c], sesT=end, time=end - at[c], finished=True, in_lap=False, out_lap=False, flag="clear",
                             pos=i + 1.0, compound="HARD", life=float(n)))
            at[c] = end
    d = pd.DataFrame(rows)
    for k, cells in more.items():
        for c, n, v in cells:
            d.loc[(d.drv == c) & (d.lap == n), k] = v
    return d


def why(d, states=None, lost=lambda r: 0.0):
    return {(r.lap, r.by, r.on): r.why for r in R.swaps(d, states or ["g"] * int(d.lap.max()), lost).itertuples()}


# --- One definition of a pass ---

ORDER = ["ABCD", "ABCD", "BACD", "BACD", "BACD", "BACD"]


def test_a_pass_is_a_change_of_order_on_a_clear_track_without_a_stop():
    assert why(race(ORDER)) == {(3, "B", "A"): "pass"}
    assert why(race(ORDER, in_lap=[("A", 3, True)]))[3, "B", "A"] == "pit stop"
    assert why(race(ORDER), list("ggsggg"))[3, "B", "A"] == "flag"


def test_a_failing_car_and_a_teammate_who_moves_over_do_not_count():
    d = race(ORDER)
    assert why(d[~((d.drv == "A") & (d.lap > 4))])[3, "B", "A"] == "car failing"
    assert why(d, lost=lambda r: 9.0 if r.drv == "A" else 0.0)[3, "B", "A"] == "car failing"
    assert why(race(ORDER, team="1123"), lost=lambda r: 1.5)[3, "B", "A"] == "teammate moved over"
    assert why(race(ORDER, team="1123"), lost=lambda r: 0.4)[3, "B", "A"] == "pass"


def test_a_lapped_car_that_takes_the_flag_is_not_failing():
    d = race(["ABCD"] * 5 + ["ABDC", "ABCD"])
    d = d[~(d.drv.isin(["C", "D"]) & (d.lap == 7))]
    d.loc[d.drv.isin(["C", "D"]) & (d.lap == 6), "sesT"] += 95  # one lap down, they cross the line after the winner
    assert why(d)[6, "D", "C"] == "pass"


def test_the_race_simulation_learns_passing_from_the_same_code():
    B = importlib.import_module("55_strategy_data")
    assert B.R is R and B.S.CLEAR == R.CLEAR and F.clear_road is R.clear_road
    d = race(ORDER)
    assert [(m, a.drv, c.drv, R.passed(a, c)) for m, a, c in R.followers(d, ["g"] * 6)][3] == (3, "A", "B", True)


# --- Racecraft ---

def test_the_grid_is_read_in_order_of_the_places():
    text = "# 1 4 Lando NORRIS\nMcLaren 1:23.405 3 63 George RUSSELL\n**2 81 Oscar PIASTRI**\n1:23.4 NOTES Car 55 - 5 81 Start from the pit lane"
    assert K.grid(text, {4, 63, 81, 55}) == {1: 4, 3: 63, 2: 81}


def test_nobody_wins_a_place_at_the_start_because_another_car_stopped():
    s = K.starts(dict(A=1, B=2, C=3, D=4), list("CBD"))
    assert {c: v["won"] for c, v in s.items()} == {"B": -1, "C": 1, "D": 0}
    assert sum(v["won"] for v in s.values()) == 0


def test_an_empty_place_on_the_grid_keeps_the_numbers_of_the_fia_and_wins_nobody_a_place():
    whole, gap = K.starts(dict(A=1, B=2, C=3, D=4), list("BADC")), K.starts(dict(D=5, A=1, C=4, B=2), list("BADC"))  # place 3 is empty
    assert {c: v["grid"] for c, v in gap.items()} == dict(A=1, B=2, C=4, D=5)
    assert {c: v["won"] for c, v in gap.items()} == {c: v["won"] for c, v in whole.items()} == dict(A=-1, B=1, C=-1, D=1)


def test_at_sao_paulo_verstappen_started_17th_because_7th_was_empty():
    s = read(WEB / "2024-sao-paulo-racecraft.json")["starts"]
    assert s["VER"]["grid"] == 17 and 7 not in {v["grid"] for v in s.values()} and sum(v["won"] for v in s.values()) == 0


def test_the_labels_are_older_than_the_feature_and_not_from_a_person():
    r, labels = read(RESULTS / "racecraft_check.json"), read(RESULTS / "pass_labels.json")
    assert "not a person" in labels["labelled_by"] and sum(e["group"] == "unseen" for e in labels["events"]) == 30 == r["unseen"]["events"]
    assert r["unseen"]["agree"] == 30 - sum(d["race"] not in APP for d in r["differ"])


# --- Following and safety car ---

def test_following_is_measured_against_the_same_car_on_a_clear_road():
    rows = [dict(year=2023, event="e", team="T", drv="A", ahead_s=a, lost=v, front_time=92.0, free=90.0) for a, v in [(0.5, 0.8)] * 5 + [(5.0, 0.1)] * 5 + [(1.5, 0.3)] * 4]
    b = F.by_race(pd.DataFrame(rows))
    assert b.kind.tolist() == ["close"] and b.lost[0] == pytest.approx(0.7) and b.laps[0] == 5
    field, own = F.expected(pd.DataFrame([dict(year=2022, event=f"e{i}", team=k, lost=v) for i in range(10) for k, v in (("AlphaTauri", 1.0), ("Ferrari", 0.0))]), "Racing Bulls")
    assert field == pytest.approx(0.5) and own == pytest.approx(0.75)  # the same team under another name


def changes(*rows):
    return pd.DataFrame([dict(drv=c, lap=n, kind=k, changed=True) for c, n, k in rows], columns=["drv", "lap", "kind", "changed"])


SLOWED = dict(flag=[(c, n, "safety car") for c in "ABCD" for n in (4, 5)])


def test_places_in_a_safety_car_period_add_up_to_zero():
    d, stops = race(["ABCD", "ABCD", "ABCD", "BCAD", "BCAD", "BCAD", "BCAD"], **SLOWED), changes(("A", 4, "stop"))
    (p,) = Z.periods(d)
    assert (p["before"], p["first"], p["last"], Z.end_of(d, p, stops)) == (3, 4, 5, 5)
    q = {r["drv"]: r for r in Z.luck(d, p, stops)}
    assert q["A"]["places"] == -2 and q["A"]["stopped"] and not q["A"]["on_last_lap"] and sum(r["places"] for r in q.values()) == 0


def test_a_stop_on_the_last_lap_of_a_period_costs_its_places_one_lap_later():
    d, stops = race(["ABCD", "ABCD", "ABCD", "ABCD", "ABCD", "BCAD", "BCAD", "BCAD"], **SLOWED), changes(("A", 5, "stop"))
    (p,) = Z.periods(d)
    assert Z.end_of(d, p, stops) == 6
    q = {r["drv"]: r for r in Z.luck(d, p, stops)}
    assert q["A"]["places"] == -2 and q["A"]["on_last_lap"] and sum(r["places"] for r in q.values()) == 0


def test_a_stop_is_measured_in_the_same_way_under_a_safety_car_and_on_a_clear_track():
    order = ["ABCD", "ABCD", "ABCD", "ABCD", "ABCD", "BCAD", "BCAD", "BCAD"]
    d, clear, stops = race(order, **SLOWED), race(order), changes(("A", 5, "stop"))
    assert Z.costs(d, stops, Z.periods(d)) == ([-2], []) and Z.costs(clear, stops, []) == ([], [-2])


def test_a_tyre_change_under_a_red_flag_is_free_and_not_a_stop():
    d = race(["ABCD"] * 8, flag=[(c, n, "red flag") for c in "ABCD" for n in (4, 5)])
    stops, (p,) = changes(("A", 5, "red flag"), ("B", 5, "red flag"), ("B", 3, "stop")), Z.periods(d)
    q = {r["drv"]: r for r in Z.luck(d, p, stops)}
    assert Z.end_of(d, p, stops) == 5 and Z.costs(d, stops, [p]) == ([], []) and not any(r["stopped"] for r in q.values())
    assert [(c, r["free"], r["just_before"]) for c, r in q.items()] == [("A", True, False), ("B", True, True), ("C", False, False), ("D", False, False)]


def test_the_places_are_checked_against_another_source_than_our_own_times():
    d = race(["ABCD", "ABCD"], pos=[("A", 2, 4.0)])  # the pos column plays no part
    theirs = pd.DataFrame([dict(drv=c, lap=2, place=i + 1) for i, c in enumerate("BACD")])
    assert Z.published(d, 2, theirs) == (2, 4)
    for f in ("safety_check.json", "racecraft_check.json"):
        assert '"source": "Jolpica"' in (RESULTS / f).read_text(encoding="utf-8")
    code = "".join((g.ROOT / p).read_text(encoding="utf-8") for p in ("src/f1ri/safety.py", "scripts/82_chain_checks.py", "scripts/25_replay_data.py"))
    assert ".pos" not in code and '["pos"]' not in code


def test_at_sao_paulo_russell_and_norris_lose_their_places_on_the_lap_out_of_the_pits():
    p, red, _ = read(WEB / "2024-sao-paulo-safety.json")["periods"]
    q = {c["drv"]: c for c in p["cars"]}
    assert p["end"] == 29 and (q["RUS"]["after"], q["NOR"]["after"]) == (4, 5) and (q["RUS"]["places"], q["NOR"]["places"]) == (-3, -3)
    assert red["stops"] == 0 and all(c["free"] and not c["stopped"] for c in red["cars"])
    assert {c["drv"] for c in red["cars"] if not c["just_before"]} == {"OCO", "VER", "GAS", "LEC", "BOT"}


# --- Turning points: the list made after the race ---

def test_a_swing_that_is_undone_within_two_laps_is_left_out_with_its_way_back():
    lap = range(1, 9)
    p = pd.DataFrame(dict(A=[0.6, 0.3, 0.6, 0.6, 0.6, 0.6, 0.6, 0.6], B=[0.1, 0.1, 0.1, 0.5, 0.5, 0.4, 0.4, 0.4], C=[0.5, 0.2, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9]), index=lap)
    kept, undone = C.turning_points(p, 0.2)
    assert undone == [(2, "A"), (2, "C"), (3, "A")]  # into the pits and out again
    assert kept == [(3, "C"), (4, "B")]  # C came back to far above where it had been, B stayed


def test_a_new_leader_is_shown_with_the_stops_that_made_it():
    order = ["ABCD", "ABCD", "ABCD", "ABCD", "CABD"]
    d = race(order, in_lap=[("A", 4, True), ("B", 4, True)], out_lap=[("A", 5, True), ("B", 5, True)])
    by = {n: list(o) for n, o in enumerate(order, 1)}
    f = C.facts(d, by, pd.Series("g", index=range(1, 6)), 5, "C")
    assert [x["who"] for x in f if x["what"] == "stopped before"] == ["A", "B"] and dict(what="lead", who="C") in f


def test_the_app_names_the_stops_behind_a_new_leader():
    for name, lap, who in (("2024-sao-paulo", 29, {"RUS", "NOR"}), ("2025-abu-dhabi", 24, {"VER"})):
        d = read(WEB / f"{name}-turning.json")
        facts = [f for t in d["points"] if t["lap"] == lap for f in t["facts"]]
        assert {f["who"] for f in facts if f["what"] == "stopped before"} == who


# --- Chances: what is learned, and what is known ---

@HERE
def test_both_regressions_learn_only_from_earlier_seasons():
    P, W = (pd.read_parquet(SHARED / f"chain_{n}.parquet") for n in ("pass", "win"))
    assert max(P.year.max(), W.year.max()) <= 2025
    changed_p, changed_w = P.copy(), W.copy()
    changed_p.loc[changed_p.year >= 2024, "passed"] = True
    late = changed_w.year >= 2024
    changed_w.loc[late, "won"] = changed_w.place[late] == 10
    d = C.counted(P[P.year == 2024])
    assert np.array_equal(C.Passing(P, 2024).chance(d), C.Passing(changed_p, 2024).chance(d))
    assert np.array_equal(C.Winning(W, 2024).w, C.Winning(changed_w, 2024).w)


@HERE
@pytest.mark.parametrize("name", APP)
def test_changing_everything_after_a_lap_changes_nothing_shown_for_that_lap(name):
    M, (y, e) = importlib.import_module("80_chain_rows"), APP[name]
    laps = pd.read_parquet(SHARED / "laps.parquet")
    d = laps[(laps.year == y) & (laps.event == e) & (laps.session == "Race")].reset_index(drop=True)
    total, n, rng = int(d.lap.max()), int(d.lap.max()) // 2, np.random.default_rng(1)
    later, drivers = d.lap > n, d.drv.unique()
    x = d.copy()
    x.loc[later, "time"] = d.time[later] * rng.uniform(0.9, 1.5, later.sum())
    x.loc[later, "sesT"] = d.sesT[later] + rng.uniform(0, 500, later.sum())
    x.loc[later, "flag"], x.loc[later, "compound"], x.loc[later, "in_lap"] = "safety car", "SOFT", rng.random(later.sum()) < 0.3
    x = x[~(later & x.drv.isin(drivers[:5]))]  # and five cars stop
    # Whether a lap was "much slower than usual" was once worked out with the later laps of the same stint.
    odd = (x.lap <= n) & x.clean & (rng.random(len(x)) < 0.05)
    x.loc[odd, "clean"], x.loc[odd, "why_not"] = False, "much slower than usual"
    a, b = (M.one(((y, e), q, M.NOTHING, 2, total)) for q in (d, x))
    keys = {0: [k for k in a[0][0] if k not in ("passed", "why")], 2: [k for k in a[2][0] if k != "won"]}
    # Which laps count as clear is settled after the race, with one rule for all pages and the race simulation. So laps are compared that both versions call clear: their inputs must be the same.
    both = {m + 1 for m, (s, z) in enumerate(zip(Y.lap_states(d, total), Y.lap_states(x, total))) if s == z == "g"}
    for i, k in keys.items():
        p, q = (upto(r[i], n)[k] for r in (a, b))
        if i == 0:
            p, q = (v[v.lap.isin(both)].reset_index(drop=True) for v in (p, q))
        assert len(p) > 50
        pd.testing.assert_frame_equal(p, q)
    W = C.Winning(pd.read_parquet(SHARED / "chain_win.parquet"), y)
    # Everything the page shows for a lap: chances, order, gaps, flags, turning points and the facts beside them.
    shown = []
    for r, race_laps in ((a, d), (b, x)):
        w = pd.DataFrame(r[2])
        shown.append(C.story(w.assign(p=W.chance(w)), race_laps, 0.2))
    p, q = ({k: v[:n] for k, v in s.items() if k not in ("chance", "points")} | dict(points=[t for t in s["points"] if t["lap"] <= n]) for s in shown)
    assert p == q and shown[0]["chance"].keys() == shown[1]["chance"].keys()
    assert all(shown[1]["chance"][c][:n] == v[:n] for c, v in shown[0]["chance"].items())
    # The file that the website loads is made by the same function from the same rows.
    rows, stored = pd.read_parquet(SHARED / "chain_win.parquet"), read(WEB / f"{name}-turning.json")
    w = rows[(rows.year == y) & (rows.event == e)].reset_index(drop=True)
    real = C.story(w.assign(p=W.chance(w)), d, stored["swing"])
    assert stored["order"] == real["order"] and [(t["lap"], t["code"], t["facts"]) for t in stored["points"]] == [(t["lap"], t["code"], t["facts"]) for t in real["points"]]


@pytest.mark.parametrize("name", APP)
def test_the_chances_on_file_share_one_hundred_percent(name):
    d = read(WEB / f"{name}-turning.json")
    for n in range(d["total"]):
        s = sum(v[n] or 0 for v in d["chance"].values())
        assert s == pytest.approx(1, abs=0.01)
    assert all(abs(p["after"] - p["before"]) >= d["swing"] - 1e-6 for p in d["points"]) and d["learned"][1] == int(name[:4]) - 1


@pytest.mark.parametrize("name", APP)
def test_racecraft_files_add_up(name):
    d = read(WEB / f"{name}-racecraft.json")
    assert sum(v["won"] for v in d["starts"].values()) == 0
    assert sum(v["made"] for v in d["drivers"].values()) == len(d["passes"]) == sum(v["lost"] for v in d["drivers"].values())
    duels = read(WEB / f"{name}-overtake.json")["laps"]
    mine = {(p["lap"], p["by"], p["on"]) for p in d["passes"]}
    assert all((q["lap"], q["back"], q["front"]) in mine for q in duels if q["passed"])  # both pages agree on what a pass is


def test_the_words_follow_the_checks():
    f, turn, over = {x["n"]: x for x in read(RESULTS / "features.json")}, read(RESULTS / "turning_check.json"), read(RESULTS / "overtake_check.json")
    assert f[30]["passed_its_check"] == (turn["better_than_the_place"]["low"] > 0 and turn["seventy"]["holds"]) and ("failed" in f[30]["check"]) == (not f[30]["passed_its_check"])
    web = json.loads((g.ROOT / "web" / "src" / "lib" / "features.json").read_text(encoding="utf-8"))["turning"]
    assert web["state"].startswith("beat its baseline, but") == (turn["better_than_the_place"]["low"] > 0 and not turn["seventy"]["holds"])
    assert (f[32]["before_2026"] == "passed") == (over["better_than_usual_rate"]["low"] > 0 and over["seventy"]["holds"])
    assert f[32]["passed_its_check"] == (f[32]["before_2026"] == "passed" and f[32]["in_2026"] != "failed")
    assert all(set(f[n]["in_the_app"]) == set(APP) for n in (8, 27, 30, 32, 33))
