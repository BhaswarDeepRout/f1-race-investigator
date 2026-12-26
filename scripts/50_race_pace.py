"""True race pace.

    python scripts/50_race_pace.py settings   choose the two settings on 2022 and 2023
    python scripts/50_race_pace.py check      left-out stints of 2024 and 2025, without the three races in the app
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pace as P
from f1ri import text as t

GRID = [(s, h) for s in (0.1, 0.3, 1, 3, 10, 30) for h in (0.3, 1, 3, 10)]


def one(job):
    (y, e), d, grid = job
    out = [P.left_out_stints(d, s, h).assign(race=f"{y}/{e}", smooth=s, hold=h) for s, h in grid]
    return pd.concat(out)


def run(years, grid, leave=(), only=None):
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[laps.year.isin(years) & (laps.session == "Race")]
    jobs = [(k, d.reset_index(drop=True), grid) for k, d in laps.groupby(["year", "event"]) if k not in leave and (only is None or k in only)]
    with ProcessPoolExecutor(7) as ex:
        return pd.concat(ex.map(one, jobs)).reset_index(drop=True)


def ranged(v, race, rounds=10_000):
    """Average over races of each race's average, with a 95% range from resampling races."""
    m = v.groupby(race).mean().to_numpy()
    s = m[np.random.default_rng(0).integers(len(m), size=(rounds, len(m)))].mean(1)
    return dict(value=round(float(m.mean()), 3), low=round(float(np.quantile(s, 0.025)), 3), high=round(float(np.quantile(s, 0.975)), 3))


if __name__ == "__main__":
    if sys.argv[1] == "settings":
        d = run([2022, 2023], GRID)
        table = d.assign(miss=(d.model - d.real).abs()).groupby(["smooth", "hold", "race"]).miss.mean().groupby(["smooth", "hold"]).mean()
        hold = table.idxmin()[1]
        close = table.xs(hold, level="hold")
        best = (close.index[close <= table.min() + 0.01].max(), hold)  # the smoothest within 0.01 seconds of the best
        plain = {k: round(float((d[k] - d.real).abs().groupby(d.race).mean().mean()), 3) for k in ("plain", "moved")}
        out = dict(chosen_on="2022 and 2023, average miss in seconds on left-out last stints", chosen=dict(smooth=float(best[0]), hold=float(best[1])),
                   tried=[dict(smooth=float(s), hold=float(h), miss=round(v, 4)) for (s, h), v in table.items()], same_stints=plain)
        (g.ROOT / "results" / "pace_settings.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(table.unstack().round(3).to_string(), "\n", best, plain, d.race.nunique(), "races")
    else:
        app = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}
        d = run([2024, 2025], [tuple(P.SETTINGS.values())], app)
        miss = {k: (d[k] - d.real).abs() for k in ("model", "plain", "moved")}
        out = dict(races=int(d.race.nunique()), stints=len(d), laps=int(d.laps.sum()), typical_miss_s={k: ranged(v, d.race) for k, v in miss.items()},
                   better_than_plain_s=ranged(miss["plain"] - miss["model"], d.race), better_than_moved_s=ranged(miss["moved"] - miss["model"], d.race))
        own, names = run([2024, 2025], [tuple(P.SETTINGS.values())], only=set(app)), app
        out["app_races"] = {}
        for k, q in own.groupby("race"):
            y, e = k.split("/")
            out["app_races"][names[int(y), e]] = dict(stints=len(q), **{m: round(float((q[m] - q.real).abs().mean()), 2) for m in ("model", "plain", "moved")})
        (g.ROOT / "results" / "pace_check.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(out, indent=1))
