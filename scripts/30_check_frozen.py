"""Is the rule for frozen speed readings right? Compare every stretch of unchanged speed with the car's measured positions, which the rule never sees.

If the speed really held, the distance from the speed matches the distance between measured positions. If it was frozen while the car slowed down, the speed gives too
much distance. `was_changing` is the slope of that extra distance against the distance expected if the speed had changed evenly all along: 0 or less means the
speed really held, clearly above 0 means it was frozen. Late braking gives a value between 0 and 1. The fair comparison is with stretches that were kept although the next
reading was also at least 8 km/h away. Speed and position clocks can be apart, which would look like a changing speed, so that offset is measured first in each race on
other parts of the laps. The rule was written on the three replay races and then checked on three older races.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import replay as R


def places(q):
    """Times of new measured positions, and the distance along them."""
    t, x, y = (q[c].to_numpy(float) for c in ("t", "x", "y"))
    there = np.flatnonzero(R.whole(x) & R.whole(y) & ((x != 0) | (y != 0)))
    there = there[np.r_[True, np.hypot(np.diff(x[there]), np.diff(y[there])) > 0.5]] if len(there) else there
    return t[there], np.r_[0, np.cumsum(np.hypot(np.diff(x[there]), np.diff(y[there])) / 10)]


def clock_offset(laps):
    """Seconds between the speed clock and the position clock: the shift at which both give the most similar distances, away from repeated speeds."""
    tries, cost = np.arange(-0.7, 0.71, 0.05), []
    for q in laps:
        t, v = q.t.to_numpy(), q.speed.to_numpy(float)
        when, path = places(q)
        if len(when) < 100 or len(R.holes(t, R.whole(v))) > 1:
            continue
        cut = np.flatnonzero(np.diff(v) != 0)
        a, b = np.r_[0, cut + 1], np.r_[cut, len(v) - 1]
        long = t[b] - t[a] >= R.SAME
        near = np.zeros(len(when), bool)
        for x, y in zip(t[a[long]], t[b[long]]):
            near |= (when > x - 1.5) & (when < y + 1.5)
        far = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t)) / 3.6]
        ok = ~near[4:] & ~near[:-4] & (when[4:] - when[:-4] < 2) & (when[:-4] > t[0] + 1) & (when[4:] < t[-1] - 1)
        cost.append([np.clip((np.interp(when[4:] + s, t, far) - np.interp(when[:-4] + s, t, far) - path[4:] + path[:-4])[ok], -20, 20) ** 2 @ np.ones(ok.sum()) for s in tries])
    c = np.sum(cost, axis=0)
    k = int(np.clip(np.argmin(c), 1, len(c) - 2))
    return tries[k] + 0.05 * (c[k - 1] - c[k + 1]) / (2 * (c[k - 1] - 2 * c[k] + c[k + 1]))


def stretches(race):
    d, rows = pd.read_parquet(g.DATA / "races" / f"{race}.parquet"), []
    offset = clock_offset([q for (_, lap), q in d.groupby(["drv", "lap"], sort=False) if lap > 2 and lap % 3 == 0])
    for _, q in d.groupby(["drv", "lap"], sort=False):
        t, v, rpm, throttle, brake = (q[c].to_numpy(float) for c in ("t", "speed", "rpm", "throttle", "brake"))
        when, path = places(q)
        when = when + offset
        if len(when) < 20 or not np.isfinite(v).all():
            continue
        stuck = R.frozen(t, v, rpm, throttle, brake)
        fixed, _ = R.without_frozen(t, v, rpm, throttle, brake)
        far, far_fixed = (np.r_[0, np.cumsum((s[1:] + s[:-1]) / 2 * np.diff(t)) / 3.6] for s in (v, fixed))
        ok, cut = np.flatnonzero(R.readings(v, rpm, throttle)), np.flatnonzero(np.diff(v) != 0)
        for a, b in zip(np.r_[0, cut + 1], np.r_[cut, len(v) - 1]):
            k = np.searchsorted(ok, b, side="right")
            if v[a] < 60 or t[b] - t[a] < R.SAME or not R.whole(v[a]) or k == len(ok):
                continue
            i, j = np.searchsorted(when, t[a] - 0.2) - 1, np.searchsorted(when, t[ok[k]] + 0.2)
            if i < 0 or j >= len(when) or np.diff(when[i : j + 1]).max() > 1:
                continue
            true = path[j] - path[i]
            extra, extra_fixed = (np.interp(when[j], t, f) - np.interp(when[i], t, f) - true for f in (far, far_fixed))
            rows.append((stuck[a + 1 : b + 1].any(), t[b] - t[a], v[a], (v[b] - v[ok[k]]) / 3.6 * (t[b] - t[a]) / 2, extra, extra_fixed, throttle[a : b + 1].min() > 95, v[ok[k]] - v[b]))
    return race, pd.DataFrame(rows, columns=["frozen", "seconds", "speed", "even", "extra", "extra_fixed", "flat_out", "change"]).assign(offset=offset)


def summary(d):
    x, y = d.even.to_numpy(), d.extra.clip(-25, 25).to_numpy()
    slope = (x * y).sum() / (x * x).sum()
    return dict(stretches=len(d), was_changing=round(slope, 2), standard_error=round(float(np.sqrt(((y - slope * x) ** 2).mean() / (x * x).sum())), 2))


if __name__ == "__main__":
    read = lambda n: json.loads((g.ROOT / "configs" / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
    sets = {"races the rule was written on": [r["id"] for r in read("replay_races")], "races it was only checked on": [r["id"] for r in read("frozen_check")["races"]]}
    with ProcessPoolExecutor(6) as ex:
        found = dict(ex.map(stretches, [r for s in sets.values() for r in s]))
    out = {}
    for name, races in sets.items():
        d = pd.concat([found[r] for r in races])
        steady = d[(d.seconds >= 1) & d.flat_out & (d.speed > 280)]
        falling = d[d.frozen & (d.change <= -R.CHANGED) & (d.seconds < 1)]
        out[name] = dict(races=races, frozen=summary(d[d.frozen]), kept=summary(d[~d.frozen]), kept_with_8_kmh_change_ahead=summary(d[~d.frozen & (d.change.abs() >= R.CHANGED)]),
                         frozen_under_1_s_while_slowing=dict(stretches=len(falling), metres_too_far_before=round(float(falling.extra.clip(-50, 50).mean()), 1),
                                                             metres_too_far_after=round(float(falling.extra_fixed.clip(-50, 50).mean()), 1)),
                         flat_out_above_280_for_1_s=dict(stretches=len(steady), called_frozen=int(steady.frozen.sum())),
                         by_race={r: dict(frozen=int(found[r].frozen.sum()), of=len(found[r]), clock_offset_s=round(float(found[r].offset.iloc[0]), 2)) for r in races})
    (g.ROOT / "results" / "frozen_readings.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
