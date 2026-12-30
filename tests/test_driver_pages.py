"""The five driver features of batch 4 on made-up cases with a known answer, and on the files that the website loads."""

import json

import numpy as np
import pandas as pd
import pytest

from f1ri import form as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import perfect as P
from f1ri import similar as Q
from f1ri import text as t

WEB, RESULTS = g.ROOT / "web" / "public" / "data" / "races", g.ROOT / "results"
APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


# --- Driver fingerprint ---

@pytest.mark.parametrize("race", APP)
def test_the_fingerprint_page_shows_the_saved_answers_and_nothing_newer(race):
    d, saved = read(WEB / f"{race}-fingerprint.json"), read(RESULTS / "fingerprint_races.json")["app_races"][race]
    assert max(d["learned"]) < APP[race][0]
    rows = [(c, a) for c, q in d["answers"].items() for a in q]
    assert len(rows) == saved["corners"] and sum(a[2] == c for c, a in rows) / len(rows) == pytest.approx(saved["right"], abs=0.0006)
    assert set(d["answers"]) <= set(d["drivers"]) and not set(d["new"]) & set(d["drivers"])
    assert all(0 <= a[1] < len(d["corners"]) and a[3] >= a[5] >= a[7] and a[3] + a[5] + a[7] <= 1.002 for _, a in rows)


def test_the_fingerprint_score_is_the_one_from_milestone_4():
    f = read(RESULTS / "fingerprint.json")
    assert f["winner"] == "network from scratch" and f["windows"] == 49828
    assert read(RESULTS / "fingerprint_races.json")["score"] == f["scores"][f["winner"]]["100%"]["driver"]["mean"]


# --- Find similar laps ---

def laps_of(n=12):
    """Three teams with two drivers. The track gets quicker by 1 km/h a lap, and one lap of A and one of C dip in the same corner."""
    rows = [dict(drv=d, team=k, lap=i, wet=False) for i in range(1, n + 1) for d, k in zip("ABCDEF", "112233")]
    info = pd.DataFrame(rows)
    v = np.full((len(info), 200), 200.0) + info.lap.to_numpy()[:, None] + np.random.default_rng(0).normal(0, 0.5, (len(info), 200))
    for d, lap in (("A", 3), ("B", 3), ("C", 10)):
        v[((info.drv == d) & (info.lap == lap)).to_numpy(), 80:100] -= 40
    return v, info


def test_a_similar_lap_is_found_by_its_shape_not_by_the_time_or_the_team():
    v, info = laps_of()
    u = Q.without_field(v, info)
    a = int(np.flatnonzero((info.drv == "A") & (info.lap == 3))[0])
    best = info.iloc[Q.nearest(Q.distances(u), Q.allowed(info))[a, 0]]
    assert (best.drv, best.lap) == ("C", 10)  # not B on the same lap, who is in the same team
    assert abs(np.median(u)) < 0.2  # the track that got quicker is gone


def test_dry_and_wet_laps_and_teammates_are_never_matched():
    _, info = laps_of()
    info["wet"] = info.lap > 6
    ok = Q.allowed(info)
    for i, j in np.argwhere(ok):
        assert info.team[i] != info.team[j] and info.wet[i] == info.wet[j]


def test_distance_is_the_typical_difference_in_speed():
    d = Q.distances(np.array([[0.0] * 10, [3.0] * 10, [3.0, -3.0] * 5]))
    assert d[0, 1] == pytest.approx(3) and d[0, 2] == pytest.approx(3) and d[1, 1] == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("race", APP)
def test_similar_laps_on_file_are_from_other_teams_and_closest_first(race):
    d, file = read(WEB / f"{race}-similar.json"), read(WEB / f"{race}.json")
    team = {q["code"]: q["team"] for q in file["drivers"]}
    for c, laps in d["laps"].items():
        for q in laps.values():
            assert all(team[o] != team[c] for o, _, _ in q["near"])
            far = [x[2] for x in q["near"]]
            assert far == sorted(far) and far[-1] <= q["usual"] and len(far) == Q.NEAREST and q["of"] >= Q.LEAST


@pytest.mark.parametrize("race", APP)
def test_only_clean_laps_without_a_flag_or_a_stop_are_offered_or_matched(race):
    table = g.DATA / "shared" / "laps.parquet"
    if not table.exists():
        pytest.skip("needs the driver tables on this computer")
    d, (y, e) = pd.read_parquet(table), APP[race]
    d = d[(d.year == y) & (d.event == e) & (d.session == "Race")].set_index(["drv", "lap"])
    shown = read(WEB / f"{race}-similar.json")["laps"]
    laps = {(c, int(n)) for c, v in shown.items() for n in v} | {(o, n) for v in shown.values() for q in v.values() for o, n, _ in q["near"]}
    q = d.loc[list(laps)]
    assert q.clean.all() and (q.flag == "clear").all() and not (q.in_lap | q.out_lap).any()


# --- Perfect lap ---

LIST = """Sector 1 TIME

| 1 | 5 | Some DRIVER | 16.681 |
| --- | --- | --- | --- |
| 2 | 44 | Other DRIVER | 16.893 |

| 44 | Other DRIVER | 1:00.545 |
| --- | --- | --- |
| 5 | Some DRIVER | 1:00.581 |

| 5 | Some DRIVER | 37.858 |
| --- | --- | --- |
| 44 | Other DRIVER | 37.356 |
"""


def test_the_official_list_is_read_by_sector_and_car():
    assert P.official(LIST) == [{5: 16.681, 44: 16.893}, {44: 60.545, 5: 60.581}, {5: 37.858, 44: 37.356}]
    assert P.official(LIST.split("| 44 | Other DRIVER | 1:00")[0]) == []


def test_best_sectors_come_from_one_driver_and_never_from_the_pit_lane():
    d = pd.DataFrame(dict(lap=[1, 2, 3], time=[90.0, 89.5, np.nan], s1=[30.0, 29.9, 29.0], s2=[30.0, 29.8, 30.5], s3=[30.0, 29.8, 25.0], in_lap=[False, False, True], out_lap=[False, False, False]))
    b = P.best(P.on_track(d))
    assert b["sectors"] == [29.0, 29.8, 29.8] and b["laps"] == [3, 2, 2] and (b["real"], b["real_lap"]) == (89.5, 2)
    assert b["perfect"] == pytest.approx(88.6)


@pytest.mark.parametrize("race", APP)
def test_the_perfect_lap_is_never_slower_than_the_best_real_one(race):
    for rows in read(WEB / f"{race}-perfect.json")["sessions"].values():
        assert len(rows) >= 18
        for b in rows:
            assert b["perfect"] <= b["real"] + 0.0015 and b["perfect"] == pytest.approx(sum(b["sectors"]), abs=0.0011)


# --- Driver progress, pressure and rain ---

def test_a_season_counts_each_race_once():
    rows = [dict(drv="A", year=2024, event=f"r{i}", mate=m, gap=0.2) for i in range(5) for m in ("B", "C")] + [dict(drv="A", year=2024, event="r5", mate="B", gap=9.0)]
    s = F.seasons(pd.DataFrame(rows)).iloc[0]
    assert s.races == 6 and s.gap == pytest.approx(0.2)
    assert F.seasons(pd.DataFrame(rows[:8])).empty  # only four races


def test_real_progress_would_be_seen_and_a_shuffled_order_is_worse():
    s = pd.DataFrame([dict(drv="A", year=y, gap=1.0 - 0.1 * (y - 2018)) for y in range(2018, 2025)])
    r = F.ahead(s, (2024,)).iloc[0]
    assert r.order < 1e-9 and r.shuffled > 0.1 and r.average > 0.2


def test_nothing_later_than_the_season_is_used_to_predict_it():
    s = pd.DataFrame([dict(drv="A", year=y, gap=0.1 * (y % 3)) for y in range(2018, 2026)])
    changed = s.assign(gap=[v if y < 2024 else 99.0 for y, v in zip(s.year, s.gap)])
    a, b = (F.ahead(q, (2024,)).iloc[0] for q in (s, changed))
    assert abs(abs(a.real - b.real) - (99.0 - a.real)) < 1e-9 and a.seasons == b.seasons == 6


def test_a_driver_with_few_races_is_pulled_to_the_field():
    old = pd.DataFrame([dict(year=2022, event=f"e{i}", drv=d, change=c) for i in range(10) for d, c in (("A", 1.0), ("B", 0.0))])
    field, own = F.expected_change(old, "A")
    assert field == pytest.approx(0.5) and own == pytest.approx(0.75)
    assert F.expected_change(old, "new") == (field, field)


def test_teammates_mirror_each_other_in_the_rain():
    c = pd.read_parquet(g.DATA / "shared" / "form_change.parquet") if (g.DATA / "shared" / "form_change.parquet").exists() else pytest.skip("needs the driver tables on this computer")
    assert c.year.max() <= 2025
    r = c[c.kind == "rain"].set_index(["year", "event", "drv", "mate"]).change
    for (y, e, a, b), v in r.items():
        assert r[y, e, b, a] == pytest.approx(-v)


def test_the_words_follow_the_checks():
    f = {x["n"]: x for x in read(RESULTS / "features.json")}
    progress, pressure = read(RESULTS / "progress_check_3.json"), read(RESULTS / "pressure_check_2.json")
    first = read(RESULTS / "progress_check.json")["miss_percent"]
    assert f[26]["passed_its_check"] == (min(v["low"] for v in progress["better_than"].values()) > 0) == ("No progress could be shown" not in f[26]["check"])
    assert progress["better_than"]["still"]["low"] < 0 and f"no driver ever changes misses by {progress['miss_percent']['still']:.3f}%" in f[26]["check"]
    assert "change over the years" not in f[26]["weakness"] and "cannot show that a driver got better" in f[26]["weakness"]
    assert f"missed by {first['order']:.2f}% against {first['shuffled']:.2f}% shuffled" in f[26]["check"]  # the old result stays beside the new one
    assert f[9]["passed_its_check"] == any(k["drivers_differ"] for k in pressure["kinds"].values())
    assert "not a driving style" in f[4]["weakness"] and all(set(f[n]["in_the_app"]) == set(APP) for n in (4, 9, 24, 25, 26))
