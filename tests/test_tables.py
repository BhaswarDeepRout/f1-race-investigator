import numpy as np
import pandas as pd
import pytest

from f1ri import tables as T

INFO = dict(track_status=dict(Time=[0, 510, 560], Status=["1", "4", "1"]))


def raw(cars=("AAA", "BBB"), laps=8, **changes):
    """Two cars on 100 s laps, BBB two seconds behind. `changes` maps (driver, lap) to new values."""
    rows = []
    for k, d in enumerate(cars):
        for n in range(1, laps + 1):
            r = dict(drv=d, dNum=str(k + 1), team="T", compound="HARD", lap=n, time=100.0, s1=30.0, s2=30.0, s3=40.0, lST=(n - 1) * 100 + 2.0 * k,
                     sesT=n * 100 + 2.0 * k, pin="None", pout="None", stint=1, life=n, pos=k + 1)
            rows.append(r | changes.get(f"{d}{n}", {}))
    return {c: [r[c] for r in rows] for c in rows[0]}


def stop(d, lap, laps=8, tyre="MEDIUM", change=True):
    """A stop at the end of `lap`: in the pit lane from 5 s before the line to 18 s after it."""
    k = 0 if d == "AAA" else 1
    out = {f"{d}{lap}": dict(pin=lap * 100 - 5 + 2 * k), f"{d}{lap + 1}": dict(pout=lap * 100 + 18 + 2 * k, stint=2, compound=tyre if change else "HARD", life=1 if change else lap + 1)}
    for n in range(lap + 2, laps + 1):
        out[f"{d}{n}"] = dict(stint=2, compound=tyre if change else "HARD", life=n - lap if change else n)
    return out


def test_clean_laps_leave_out_first_pit_flag_and_slow_laps():
    d = T.clean_laps(raw(laps=12, **stop("AAA", 3, 12), BBB9=dict(time=130.0)), INFO)
    why = d.set_index(["drv", "lap"]).why_not
    assert why["AAA", 1] == "first lap" and why["AAA", 3] == why["AAA", 4] == "pit stop"
    assert why["AAA", 6] == why["BBB", 6] == "safety car"
    assert why["BBB", 9] == "much slower than usual" and why["BBB", 8] == ""


def test_unfinished_lap_is_not_counted():
    d = T.clean_laps(raw(AAA8=dict(time="None", s3="None", pos=1)), INFO)
    assert T.results(d).set_index("drv").laps.to_dict() == {"AAA": 7, "BBB": 8}
    assert T.results(d).drv.tolist() == ["BBB", "AAA"]


def test_first_lap_of_a_sprint_without_a_time_is_finished():
    d = T.raw_laps(raw(AAA1=dict(time="None")))
    assert d.finished.all()


def test_pit_stop_time_and_stints():
    d = T.clean_laps(raw(**stop("AAA", 3)), INFO)
    p = T.pit_stops(d, T.track_status(INFO)).iloc[0]
    assert (p.lap, p.kind, p.seconds, p.tyre_before, p.tyre_after) == (3, "stop", 23, "HARD", "MEDIUM")
    s = T.stints(d)
    assert s[s.drv == "AAA"][["first_lap", "last_lap", "compound"]].values.tolist() == [[1, 3, "HARD"], [4, 8, "MEDIUM"]]


def test_whole_field_led_through_the_pit_lane_is_not_a_stop():
    d = T.clean_laps(raw(**stop("AAA", 6, change=False), **stop("BBB", 6, change=False)), INFO)
    assert set(T.pit_stops(d, T.track_status(INFO)).kind) == {"led through"}
    assert len(T.stints(d)) == 2


def test_red_flag_stop_is_marked_and_not_timed():
    info = dict(track_status=dict(Time=[0, 250, 900], Status=["1", "5", "1"]))
    p = T.pit_stops(T.clean_laps(raw(**stop("AAA", 3)), info), T.track_status(info)).iloc[0]
    assert p.kind == "red flag" and np.isnan(p.seconds)


def test_late_tyre_note_goes_back_to_the_stop():
    late = {"AAA3": dict(pin=295), "AAA4": dict(pout=318)} | {f"AAA{n}": dict(stint=2, life=n - 5) for n in (6, 7, 8)}
    d = T.raw_laps(raw(**late))
    assert d[d.new_tyres].lap.tolist() == [4]


def test_gaps():
    q = T.gaps(T.clean_laps(raw(), INFO))
    b = q[q.drv == "BBB"]
    assert (b.to_leader == 2).all() and (b.to_ahead == 2).all() and (b.ahead == "AAA").all()


def test_position_changes_and_their_cause():
    swap = {f"AAA{n}": dict(pos=2) for n in range(5, 9)} | {f"BBB{n}": dict(pos=1) for n in range(5, 9)}
    q = T.position_changes(T.clean_laps(raw(**swap), INFO))
    assert q.values.tolist() == [[5, "BBB", "AAA", "on track"]]
    pit = swap | {"AAA4": dict(pin=395), "AAA5": dict(pos=2, pout=418)}
    assert T.position_changes(T.clean_laps(raw(**pit), INFO)).why.tolist() == ["pit stop"]


def test_weather_never_uses_a_later_reading():
    w = dict(wT=[0, 150, 250], wAT=[20, 21, 22], wTT=[30, 31, 32], wR=[False, True, False])
    d = T.weather(w, T.clean_laps(raw(cars=("AAA",)), INFO)).set_index("lap")
    assert not d.rain[1] and d.rain[2] and d.track[2] == 31 and d.track[3] == 32


def test_numbers_from_too_few_laps_are_hidden():
    assert T.summary([90, 91]) == dict(value=None, laps=2)
    assert T.summary([90, 91, 95, np.nan]) == dict(value=91, laps=3)


def test_track_status_covers_the_session():
    s = T.track_status(INFO)
    assert s.status.tolist() == ["clear", "safety car", "clear"] and s.end.iloc[-1] == np.inf


@pytest.mark.parametrize("col", ["del", "iacc", "pb", "status"])
def test_columns_that_can_change_later_are_not_used(col):
    r = raw()
    assert T.raw_laps(r | {col: ["x"] * len(r["drv"])}).equals(T.raw_laps(r))
    assert isinstance(T.raw_laps(r), pd.DataFrame)
