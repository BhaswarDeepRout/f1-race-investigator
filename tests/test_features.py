"""The calculations behind the features of batch 1, on made-up laps with a known answer, and on the saved files when the data is on this computer."""

import json

import numpy as np
import pandas as pd
import pytest

from f1ri import compare as C
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pace as P
from f1ri import replay as R

HERE = (g.DATA / "shared" / "traces" / "2025-monaco.npz").exists()


def test_missing_share_counts_only_long_holes():
    t = np.arange(0, 10.01, 0.25)
    real = np.ones(len(t), bool)
    assert R.missing_share(t, real, 10) == 0
    real[(t > 2) & (t < 4)] = False  # two seconds without a reading
    real[t == 6] = False  # half a second is normal
    assert R.missing_share(t, real, 10) == pytest.approx(0.2)


def test_a_lap_that_cannot_be_compared_is_left_out_and_named():
    laps = pd.DataFrame(dict(lap=[1, 2, 3, 4, 5], finished=True, time=[80.0, 91, 90, 90.5, 89]))
    assert R.best_laps(laps) == ([2, 3, 5], [])
    assert R.best_laps(laps, {2, 4, 5}) == ([2, 4, 5], [3])


def test_a_stray_reading_is_found_and_hard_braking_is_not():
    t = np.arange(6) * 0.2
    assert L.stray(np.array([300.0, 260, 215, 170, 130, 100]), t) == np.False_  # 225 km/h lost per second
    assert L.stray(np.array([184.0, 131, 213, 86, 71, 63]), t) == np.True_


def test_the_time_between_two_places_adds_up_to_the_lap():
    time = np.linspace(0, 90, 512) ** 1.0
    parts = C.parts_of_lap(time, C.edges([dict(at=0.2), dict(at=0.4), dict(at=0.9)]))
    assert parts.sum() == pytest.approx(90) and parts[0] == pytest.approx([27, 31.5, 31.5], abs=0.01)


def test_time_from_speed_is_exact_where_it_is_given():
    speed = 150 + 100 * np.sin(np.linspace(0, 12, 512))
    free, held = C.unpinned(speed, 88.0), C.unpinned(speed, 88.0, 0.3, 30.0)
    assert free[-1] == pytest.approx(88) and np.interp(0.3, L.GRID, held) == pytest.approx(30, abs=0.05) and held[-1] == pytest.approx(88)
    assert np.all(np.diff(free) > 0) and np.all(np.diff(held) > 0)


class Made:
    """A race of 30 laps on a 5 km circuit with one slow and one fast corner. Car A loses 0.3 s in the slow corner, and everything gets faster by 0.05 s a lap."""

    def __init__(self):
        base = np.interp(L.GRID, [0, 0.15, 0.2, 0.25, 0.5, 0.6, 0.65, 0.7, 1], [300, 300, 80, 280, 300, 300, 230, 300, 300]).astype(float)
        rows, speed, time = [], [], []
        for drv, team in [("A1", "A"), ("A2", "A"), ("B1", "B"), ("B2", "B"), ("C1", "C"), ("C2", "C")]:
            for lap in range(2, 32):
                t = C.unpinned(base, 80 - 0.05 * lap)
                t = t + np.interp(L.GRID, [0, 0.19, 0.21, 1], [0, 0, 0.3, 0.3]) * (team == "A")
                rows.append(dict(drv=drv, team=team, lap=lap, time=t[-1], clean=True, usable=True, clear=True, compound="HARD", life=float(lap + 5 * (drv == "A2")),
                                 s1=np.interp(0.3, L.GRID, t), s2=20.0, s3=20.0))
                speed.append(base)
                time.append(t)
        self.table, self.speed, self.time = pd.DataFrame(rows), np.array(speed), np.array(time)
        self.id, self.year, self.length, self.sectors = "made", 2025, 5000, [0.3, 0.7]
        self.corners = [dict(name="1", at=0.2), dict(name="2", at=0.65), dict(name="3", at=0.85)]


def test_car_strengths_find_the_corner_where_time_was_lost():
    r = Made()
    kinds = [(s["kind"], s["corners"]) for s in C.sections(r) if s["corners"]]
    assert kinds == [("slow corners", ["1"]), ("fast corners", ["2"])]  # the third one is flat out
    out = C.strengths(r, ranges=False)["teams"]
    assert out["A"]["seconds"][0] == pytest.approx(0.2, abs=0.01) and out["B"]["seconds"][0] == pytest.approx(-0.1, abs=0.01)
    assert abs(out["A"]["seconds"][3]) < 0.01 and out["A"]["laps"] == 60


def test_a_team_with_too_few_laps_has_no_result():
    r = Made()
    r.table.loc[(r.table.team == "A") & (r.table.lap > 5), "clean"] = False
    assert "seconds" not in C.strengths(r, ranges=False)["teams"]["A"]


def test_a_car_stuck_behind_another_does_not_count_as_slow():
    r = Made()
    held = ((r.table.drv == "B1") & (r.table.lap % 2 == 0)).to_numpy()
    r.time[held] += np.interp(L.GRID, [0, 0.19, 0.21, 1], [0, 0, 2.0, 2.0])  # two seconds lost in the slow corner behind a slower car
    before = C.strengths(r, ranges=False)["teams"]["B"]
    r.table.loc[held, "clear"] = False
    after = C.strengths(r, ranges=False)["teams"]["B"]
    assert after["laps"] == before["laps"] - 15 and after["seconds"][0] == pytest.approx(-0.1, abs=0.01)


def test_the_road_is_clear_when_nobody_is_close_whatever_lap_they_are_on():
    d = pd.DataFrame(dict(drv=["A", "B", "C"], lap=[10, 9, 10], lST=[100.0, 101.5, 104.0]))  # B is a lap down, but still close behind A on the road
    assert L.with_traffic(d).ahead_s.tolist() == [np.inf, 1.5, 2.5]


def test_teammates_are_compared_on_shared_laps_only():
    r = Made()
    r.time[r.table.drv == "A2"] += np.interp(L.GRID, [0, 0.6, 0.7, 1], [0, 0, 0.2, 0.2])
    r.table["time"] = r.time[:, -1]
    r.table.loc[(r.table.drv == "A1") & (r.table.lap < 12), "compound"] = "SOFT"
    a = next(t for t in C.teammates(r) if t["team"] == "A")
    assert a["laps"] == 20 and a["gap"] == pytest.approx(0.2) and a["faster"] == [20, 0] and a["older"] == 5
    assert [round(c["gap"], 2) for c in a["corners"]] == [0, 0.2, 0]
    r.table.loc[(r.table.drv == "A1") & (r.table.lap > 14), "usable"] = False
    assert "gap" not in next(t for t in C.teammates(r) if t["team"] == "A")


def made_race(wear=0.05, wet=False):
    """20 cars with a known pace, tyre wear, fuel effect and traffic."""
    rng, rows = np.random.default_rng(1), []
    for i in range(20):
        stop, at = 15 + i % 12, 100.0 + 3 * i
        for lap in range(1, 51):
            age = lap if lap <= stop else lap - stop
            time = 90 + 0.1 * i - 0.04 * lap + wear * age + rng.normal(0, 0.05) + (0.4 if i == 1 and lap > 1 else 0)
            rows.append(dict(drv=f"D{i:02}", lap=lap, time=time, lST=at, compound="MEDIUM" if lap <= stop else "HARD", life=float(age), stint=1 + (lap > stop), clean=lap not in (1, stop, stop + 1)))
            at += time
    return pd.DataFrame(rows)


def test_true_pace_gives_back_the_pace_that_was_put_in():
    d = made_race()
    d.loc[(d.drv == "D05") & (d.lap > 25), "clean"] = False  # an early retirement, with only the slow laps of a heavy car
    s = P.steps(P.fit(d))
    real = pd.Series({f"D{i:02}": 0.1 * i + (0.4 if i == 1 else 0) for i in range(20)})
    off = lambda v: (v - v.mean() - (real - real.mean())).abs()  # noqa: E731
    assert off(s.pace).max() < 0.12 and off(s.raw)["D05"] > 0.25
    assert np.allclose(s.raw - s.tyre - s.lap - s.traffic, s.pace)


def test_older_tyres_never_make_a_car_faster():
    f = P.fit(made_race(wear=-0.1))
    assert (f["b"]["tyre"][2:] >= 0).all() and (f["b"]["traffic"] >= 0).all()


def test_too_few_laps_give_no_pace():
    d = made_race()
    d.loc[(d.drv == "D03") & (d.lap > 8), "clean"] = False
    assert "D03" not in P.steps(P.fit(d)).index


def test_unseen_races_are_not_in_the_app_and_2026_stays_closed():
    app, unseen = L.races("replay_races"), L.races("check_races")
    assert not {r["id"] for r in app} & {r["id"] for r in unseen}
    assert max(r["year"] for r in app + unseen) <= 2025


def test_every_feature_has_a_state():
    rows = json.loads((g.ROOT / "results" / "features.json").read_text(encoding="utf-8"))
    assert sorted(r["n"] for r in rows) == list(range(1, 36))
    done = [r for r in rows if r["state"] != "not started"]
    assert all(r["weakness"] and r["check"] and "{" not in r["check"] and r["passed_its_check"] in (True, False, None) for r in done)
    assert all((r["passed_its_check"] is None) == any(k in r["state"] for k in ("too few cases to tell", "artificial faults only")) for r in done)
    assert all(set(r["points"]) == {"question", "data", "baseline", "unseen", "explanation", "page", "tests"} for r in rows)


@pytest.mark.skipif(not HERE, reason="needs the traces on this computer")
@pytest.mark.parametrize("race", L.races("replay_races"), ids=lambda r: r["id"])
def test_saved_files_hold_what_was_worked_out(race):
    r, folder = L.Race(race), g.ROOT / "web" / "public" / "data" / "races"
    mates, cars = (json.loads((folder / f"{race['id']}-{k}.json").read_text(encoding="utf-8")) for k in ("mates", "cars"))
    fresh = {t["team"]: t for t in C.teammates(r)}
    assert {t["team"]: t["laps"] for t in mates["teams"]} == {k: v["laps"] for k, v in fresh.items()}
    for t in mates["teams"]:
        for k in ("gap", "low", "high", "older"):
            assert (k in t) == (k in fresh[t["team"]]) and (k not in t or abs(t[k] - fresh[t["team"]][k]) < 1e-4)
        for a, b in zip(t.get("corners", []), fresh[t["team"]].get("corners", [])):
            assert a["name"] == b["name"] and abs(a["gap"] - b["gap"]) < 1e-4
    again = C.strengths(r, ranges=False)["teams"]
    for team, t in cars["teams"].items():
        assert t["laps"] == again[team]["laps"] <= t["clean"] and np.allclose(t.get("seconds", []), again[team].get("seconds", []), atol=1e-4)
    pace = {d["code"]: d["pace"] for d in json.loads((folder / f"{race['id']}-pace.json").read_text(encoding="utf-8"))["drivers"]}
    for t in mates["teams"]:
        a, b = t["drivers"]
        assert ("pace" in t) == (a in pace and b in pace)
        if "pace" in t:
            assert abs(t["pace"]["gap"] - (pace[b] - pace[a])) < 2e-4 and t["pace"]["low"] < t["pace"]["high"]
    # No offered lap breaks the written limit.
    ok = set(map(tuple, r.table[r.table.usable][["drv", "lap"]].to_numpy()))
    traces = json.loads((folder / f"{race['id']}-traces.json").read_text(encoding="utf-8"))
    assert all((c, x["lap"]) in ok for c, rows in traces["laps"].items() for x in rows)
    assert all((c, x["lap"]) not in ok for c, rows in traces["left_out"].items() for x in rows)
