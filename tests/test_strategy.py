"""Tyres, forecasts, stops and the data of the race simulation, on made-up races with a known answer, and on the saved files when the data is on this computer."""

import json

import numpy as np
import pandas as pd
import pytest
from test_features import made_race

from f1ri import forecast as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pits as S
from f1ri import strategy as Y
from f1ri import text as t
from f1ri import wear as W

HERE = (g.DATA / "shared" / "normal_stops.parquet").exists()
WEB = g.ROOT / "web" / "public" / "data" / "races"
APP = L.races("replay_races")


def stops(**more):
    d = pd.DataFrame(dict(drv=list("ABCDEFGHIJ"), team=list("1122334455"), lap=10, pit_in=np.arange(10) * 100.0, dNum=[str(i) for i in range(1, 11)]))
    d["seconds"] = [22.0, 22.4, 21.8, 22.1, 22.0, 22.3, 21.9, 22.2, 22.1, 21.9]
    for k, v in more.items():
        for i, x in v.items():
            d.loc[i, k] = x
    return d


def test_only_normal_stops_count():
    assert (S.normal(stops(), {}).why_not == "").all()
    d = S.normal(stops(pit_in={1: 4.0}, seconds={3: 45.0, 5: 18.0}), {"7": [500.0]})
    assert d.set_index("drv").why_not.to_dict() == dict(A="", B="behind a teammate", C="", D="repair or other delay", E="", F="too quick for new tyres", G="penalty", H="", I="", J="")
    assert d.over.isna().sum() == 4 and abs(d.over.median()) < 0.11


def test_a_penalty_is_read_once_and_only_when_it_is_given():
    zero = pd.Timestamp("2025-05-25 13:00")
    said = ["FIA STEWARDS: DRIVE THROUGH PENALTY FOR CAR 63 (RUS) - LEAVING THE TRACK", "FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 4 (NOR) - SPEEDING",
            "FIA STEWARDS: PENALTY SERVED - DRIVE THROUGH PENALTY FOR CAR 63 (RUS)", "CAR 1 (VER) TIME 1:15.000 DELETED"]
    m = pd.DataFrame(dict(time=[zero + pd.Timedelta(minutes=k) for k in (10, 11, 40, 50)], msg=said))
    assert S.penalties(m, zero) == {"63": [600.0], "4": [660.0]}


def test_a_team_with_few_stops_is_pulled_towards_the_field():
    assert 0 < S.pulled([1.0]) < 0.1 and 0.8 < S.pulled([1.0] * 100) < 1 and S.pulled([]) == 0


def test_a_driver_who_wears_tyres_faster_is_seen_without_their_own_laps_in_the_fuel_effect():
    d = made_race()
    d["finished"], d["in_lap"], d["out_lap"] = True, False, False
    d.loc[d.drv == "D07", "time"] += 0.08 * d.life[d.drv == "D07"]
    d = d.assign(team="T")
    q = W.stint_slopes(d)
    assert q[q.drv == "D07"].slope.mean() == pytest.approx(0.8, abs=0.12) and q[q.drv != "D07"].slope.abs().median() < 0.12


def test_no_wear_in_the_rain():
    assert W.is_dry(pd.DataFrame(dict(compound=["SOFT", "HARD", None]))) and not W.is_dry(pd.DataFrame(dict(compound=["SOFT", "INTERMEDIATE"])))


def test_a_forecast_uses_nothing_from_later_laps():
    d = made_race()
    a = F.rows_of(d, 0.05, -0.05, future=False)
    later = d.copy()
    later.loc[later.lap > 30, "time"] += 9
    later.loc[later.lST > d.lST[d.lap == 31].max(), "lST"] += 500  # laps that began after every car had ended lap 30
    b = F.rows_of(later, 0.05, -0.05, future=False)
    cols = [c for c in a if c != "real"]
    pd.testing.assert_frame_equal(a[a.lap <= 30][cols].reset_index(drop=True), b[b.lap <= 30][cols].reset_index(drop=True))
    assert not np.allclose(a[a.lap > 35]["last"].to_numpy()[:50], b[b.lap > 35]["last"].to_numpy()[:50])


def test_what_is_usual_comes_from_earlier_seasons_only():
    past = pd.DataFrame(dict(year=[2022, 2023, 2024, 2025], event=["x", "y", "x", "x"], wear=[0.04, 0.05, 0.06, 9.0], fuel=[-0.05, -0.05, -0.06, 9.0]))
    assert F.known_before(past, 2025, "x")[0] == pytest.approx(2 / 3 * 0.05 + 1 / 3 * 0.05) and F.known_before(past, 2024, "z") == (pytest.approx(0.045), pytest.approx(-0.05))


USUAL = dict(base={"SOFT": -0.1, "MEDIUM": 0.0, "HARD": 0.1}, wear={"SOFT": 0.5, "MEDIUM": 0.4, "HARD": 0.3}, near=[0.3, 0.1])


def test_pace_is_judged_only_from_laps_so_far():
    d = made_race()
    later = d.copy()
    later.loc[later.lap > 20, "time"] += 5
    a, b = Y.judge(d, 20, USUAL), Y.judge(later, 20, USUAL)
    assert a == b and len(a["lap"]) == 20
    assert Y.judge(d, 40, USUAL) != Y.judge(later, 40, USUAL)
    assert Y.judge(d, 2, USUAL) is None  # too early to say anything
    assert set(a["kinds"]) == {"S", "M", "H"}  # the soft tyre was not used, so it comes from earlier seasons


def test_the_laps_around_a_red_flag_are_not_normal_laps():
    n = 12
    took = {6: 1500.0, 7: 200.0, 9: 97.0}
    d = pd.DataFrame([dict(drv=c, lap=k, clean=k not in (6, 7), flag="red flag" if k == 6 else "clear", sesT=took.get(k, 90.0)) for c in "ABCDEF" for k in range(1, n + 1)])
    d = d.assign(finished=True, lST=0.0, in_lap=False, out_lap=False)
    assert "".join(Y.lap_states(d, n)) == "gggggrrgyggg"


def test_a_queue_is_not_a_slow_track():
    pace = {c: 90.0 for c in "ABCDEF"}
    e = dict(pace=pace, lap=[0.0], kinds={"H": [0.0, 0.0]}, traffic=[0, 0])
    # A, B and C have a clear road and lose half a second. The other three are stuck and lose five.
    d = pd.DataFrame(dict(drv=list("ABCDEF"), lap=1, finished=True, in_lap=False, out_lap=False, compound="HARD", life=5.0, time=[90.5, 90.5, 90.5, 95, 95, 95], ahead_s=[np.inf, 9, 4, 0.8, 0.9, 1.5]))
    assert Y.slowed(d, e, 1) == pytest.approx(0.5)
    d["ahead_s"] = 1.0  # nobody has a clear road: then all of them count
    assert Y.slowed(d, e, 1) == pytest.approx(2.75)


@pytest.mark.skipif(not HERE, reason="needs the tables on this computer")
@pytest.mark.parametrize("race", APP, ids=lambda r: r["id"])
def test_what_the_strategist_sees_can_be_worked_out_from_the_laps_so_far(race):
    f = json.loads((WEB / f"{race['id']}-strategy.json").read_text(encoding="utf-8"))
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    d = L.of_race(laps, race).reset_index(drop=True)
    assert f["dry"] == W.is_dry(d) and not f["mixed"] and f["total"] == d.lap.max()
    assert [k is None for k in f["known"]] == sorted([k is None for k in f["known"]], reverse=True)  # once pace can be judged, it always can
    began = d.lST[d.lap == 1].min()
    for c, x in f["cars"].items():
        q = d[(d.drv == c) & d.finished].sort_values("lap")
        assert np.allclose(x["end"], q.sesT - began, atol=0.011) and len(x["tyre"]) == len(x["end"]) == len(x["age"])


@pytest.mark.skipif(not HERE, reason="needs the tables on this computer")
def test_saved_stops_are_the_ones_of_the_table():
    d = pd.read_parquet(g.DATA / "shared" / "normal_stops.parquet")
    for race in APP:
        p = json.loads((WEB / f"{race['id']}-pits.json").read_text(encoding="utf-8"))
        q = d[(d.year == race["year"]) & (d.event == t.event_key(race["year"], race["event"]))]
        assert len(p["stops"]) == len(q) and {(s["code"], s["lap"]): s["why"] for s in p["stops"]} == {(a, b): w for a, b, w in zip(q.drv, q.lap, q.why_not)}
        assert all((s["over"] is None) == (s["why"] != "") for s in p["stops"])


def test_wet_races_show_no_wear_and_no_forecast():
    for race in APP:
        a, b = (json.loads((WEB / f"{race['id']}-{k}.json").read_text(encoding="utf-8")) for k in ("tyres", "forecast"))
        assert a["dry"] == b["dry"] == ("wear" in a) == ("made" in b) == (race["id"] != "2024-sao-paulo")
