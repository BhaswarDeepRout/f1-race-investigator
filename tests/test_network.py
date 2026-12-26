import json
import re

import numpy as np
import pandas as pd
import pytest
import torch

from f1ri import circuit as C
from f1ri import net as N
from f1ri import windows as W

ang = np.linspace(0, 2 * np.pi, 800, endpoint=False)
RING = np.column_stack([800 * np.cos(ang), 800 * np.sin(ang)])  # driven to the left
LENGTH = C.closed_length(RING)


def lap(frozen=False, silent=False):
    t = np.round(np.arange(0, 80.001, 0.12), 3)
    n = len(t)
    v = np.full(n, LENGTH / 80 * 3.6)
    place = t / 80
    xy = np.column_stack([np.interp(place * 800, np.arange(801), np.r_[RING[:, k], RING[0, k]]) for k in (0, 1)])
    even = np.arange(n) % 2 == 0
    v = np.where(even, np.round(v) + np.arange(n) % 4, np.round(v) + 0.5)
    d = pd.DataFrame(dict(t=t, x=xy[:, 0], y=xy[:, 1], speed=v, throttle=np.where(even, 80, 80.5), brake=0.0, gear=6.0, rpm=np.where(even, 9000 + np.arange(n), 9000.5)))
    a, b = 200, 220
    if frozen:  # the speed stands still while the driver brakes, then drops
        d.loc[a:b, ["speed", "throttle", "brake"]] = [230.0, 0.0, 1.0]
        d.loc[b + 1 : b + 3, "speed"] = 150.0
    if silent:
        d.loc[a:b, "speed"] = np.linspace(200.1, 200.7, b - a + 1)
    return d, (t[a] / 80, t[b] / 80)


@pytest.mark.parametrize("kind", ["frozen", "silent"])
def test_frozen_and_silent_stretches_are_missing_in_the_windows(kind):
    d, (a, b) = lap(**{kind: True})
    p = W.unpack(W.lap_points(d, RING, 80.0, LENGTH))
    at = (np.arange(len(p)) + 0.5) / len(p)
    inside = (at > a + 0.004) & (at < b - 0.004)
    assert inside.sum() > 5 and np.isnan(p[inside, :5]).all()
    whole = W.unpack(W.lap_points(lap()[0], RING, 80.0, LENGTH))
    assert not np.isnan(whole).any() and np.isnan(p[:, 0]).mean() < 0.06


def test_points_follow_the_track():
    p = W.unpack(W.lap_points(lap()[0], RING, 80.0, LENGTH))
    assert len(p) == round(LENGTH / W.STEP_M) and abs(np.median(p[:, 0]) - LENGTH / 80 * 3.6) < 2
    turn = W.turning(RING, len(p))
    assert turn == pytest.approx(np.full(len(p), 100 / 800), rel=0.05)  # to the left is positive
    assert W.lap_points(lap()[0], RING, 95.0, LENGTH) is None  # does not fit the lap time


def test_hidden_points_never_reach_the_network():
    rng = np.random.default_rng(0)
    car, turn = rng.normal(size=(8, N.CAR, W.WINDOW)).astype(np.float32), np.zeros((8, W.WINDOW), np.float32)
    shown = N.hide(rng, 8, 8, 32)
    assert ((~shown).sum(1) >= 8).all() and ((~shown).sum(1) <= 48).all()
    other = np.where(shown[:, None], car, 99).astype(np.float32)
    net = N.Net().eval()
    with torch.no_grad():
        assert torch.equal(net(N.together(car, shown, turn)), net(N.together(other, shown, turn)))


def test_the_network_is_small_and_only_reads_old_seasons(monkeypatch):
    assert 300_000 <= N.size_of(N.Net()) <= 1_000_000
    assert max(N.CONFIG["pretrain"]["seasons"]) == 2023
    names = {f.parent.name for held in (True, False) for f in N.pretrain_files(held)}
    assert names <= {"2018", "2019", "2020", "2021", "2022", "2023"}
    assert not set(N.pretrain_files(True)) & set(N.pretrain_files(False))
    monkeypatch.setitem(N.CONFIG["pretrain"], "seasons", [2023, 2024])
    with pytest.raises(ValueError):
        N.pretrain_files(False)


def test_inputs_do_not_name_the_driver_team_or_season():
    assert W.CHANNELS[: N.CAR] == ["speed", "throttle", "brake", "gear", "rpm"]
    assert N.Net().stem.in_channels == N.CAR + 2  # those, how the track turns, and which points are known
    assert not re.search(r"driver|team|season|number", json.dumps(W.CHANNELS))


def test_corner_windows_and_features():
    from f1ri import fingerprint as F

    assert F.corner_starts([0.05, 0.30, 0.31, 0.5, 0.99], 600).tolist() == [180 - 40, 300 - 40]  # too early, too close and too late are left out
    m = np.arange(W.WINDOW)
    v = 300 - 200 * np.exp(-(((m - 40) / 10) ** 2))
    car = np.stack([v, np.where(m < 25, 100, np.where(m < 42, 0, 100)), ((m >= 25) & (m < 38)) * 1.0, np.where(m < 30, 8, 3), np.full(W.WINDOW, 11000)])[None].astype(np.float32)
    f = dict(zip(F.FEATURES, F.by_hand(car, np.ones((1, W.WINDOW), np.float32))[0]))
    assert f["lowest_speed"] == 100 and f["lowest_at"] == 40 and f["brake_from"] == 25 and f["brake_to"] == 38 and f["full_from"] == 42 and f["lift_at"] == 25


def test_scores_separate_the_driver_from_the_car():
    from f1ri import fingerprint as F

    crew = np.array(["A", "A", "B", "B"])
    p = np.array([[0.4, 0.3, 0.2, 0.1], [0.4, 0.3, 0.2, 0.1], [0.1, 0.1, 0.4, 0.4]])
    s = F.scores(p, np.array([0, 1, 3]), np.array([1, 0, -1]), crew)
    assert s["driver"].tolist() == [1, 0, 0] and s["team_then_coin"].tolist() == [0.5, 0.5, 0.5]
    assert s["against_teammate"][:2].tolist() == [1, 0] and np.isnan(s["against_teammate"][2])
    mean, low, high = F.interval(np.array([1.0, 1, 0, 0]), np.array(["x", "x", "y", "y"]))
    assert (mean, low, high) == (0.5, 0.0, 1.0)


def test_settings_and_scores_use_later_seasons_only():
    from f1ri import fingerprint as F

    for check, learn in (F.SEASONS | F.REHEARSAL).items():
        assert max(learn) < check <= 2025
    assert not set(F.REHEARSAL) & set(F.SEASONS)


def test_training_starts_fresh_every_time():
    torch.manual_seed(0)
    x, y = torch.randn(512, 6), torch.randint(0, 3, (512,))
    x[torch.arange(512), y] += 3
    model = torch.nn.Linear(6, 3)
    start = {k: v.clone() for k, v in model.state_dict().items()}
    groups, right = [(model, 0.02)], []
    for _ in range(2):  # the second length of training must learn as well as the first
        model.load_state_dict(start)
        N.fit(model, groups, x, y, 6, 64, np.random.default_rng(0))
        right.append(float((model(x).argmax(1) == y).float().mean()))
    assert right[0] > 0.9 and right[1] == right[0]


def test_heavy_work_waits_while_the_battery_is_low():
    from f1ri import power

    levels, rests = iter([18, 20, 21]), []
    assert power.wait_for_battery(lambda: next(levels), rests.append) and rests == [30, 30]
    assert not power.wait_for_battery(lambda: 21, rests.append) and not power.wait_for_battery(lambda: None, rests.append)


def test_throttle_sensors_do_not_name_the_car():
    from f1ri import fingerprint as F

    car = np.zeros((2, 5, 3), np.float32)
    car[0, 1], car[1, 1] = [0, 50, 100], [1.4, 50, 99]
    even = F.even_throttle(car)
    assert np.array_equal(even[0, 1], even[1, 1]) and even[0, 1].tolist() == [0, 50, 100] and car[1, 1, 2] == 99
