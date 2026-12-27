"""Choose the settings of batch 6 on 2019 to 2023 only. Writes results/season_settings.json."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import reliability as Y
from f1ri import season as N


def table(name):
    d = pd.read_parquet(g.DATA / "shared" / f"season_{name}.parquet")
    return d[d.year <= 2023]


def forecasts(level, circuits, half, pull):
    out = []
    for r in level[level.year >= 2019].drop_duplicates(["year", "event"]).itertuples():
        f = N.forecast(level, circuits, r.year, r.event, r.date, half, pull)
        if len(f):
            out.append(f.merge(level[(level.year == r.year) & (level.event == r.event)][["team", "v"]], on="team").assign(race=f"{r.year} {r.event}"))
    return pd.concat(out)


def one(job):
    half, pull = job
    d = forecasts(N.race_level(table("pace")), N.Circuits(table("circuits")), half, pull)
    return dict(half=half, pull=pull) | {k: round(float((d[k] - d.v).abs().groupby(d.race).mean().mean()), 4) for k in ("fit", "recent", "average", "last")} | dict(races=d.race.nunique())


def holds(cars):
    """How strongly to pull a team's share towards the field's, and how alike the two cars of a team end a race."""
    cars = cars[cars.end != "did not start"].assign(team=cars.team.map(lambda x: Y.SAME.get(x, x)))
    cars["stop"] = [Y.unexplained(e, n) for e, n in zip(cars.end, cars.noted)]
    tried = []
    for hold in (10, 30, 100, 300, 1000, 1e6):
        loss = {}
        for (y, date), q in cars[cars.year >= 2019].groupby(["year", "date"]):
            old = cars[(cars.date < date) & (cars.year >= y - 1)]
            field, n = old.stop.mean(), old.groupby("team").stop.agg(["sum", "size"])
            p = np.array([Y.share(*n.loc[c], field, hold)[0] if c in n.index else field for c in q.team])
            loss[(y, date)] = float(-np.where(q.stop, np.log(p), np.log(1 - p)).mean())
        tried.append(dict(hold=hold, log_loss=round(float(np.mean(list(loss.values()))), 5)))
    two = cars[cars.year >= 2019].groupby(["year", "event", "team"]).stop.agg(["sum", "size"])
    two, usual = two[two["size"] == 2]["sum"], cars[cars.year >= 2019].stop.mean()
    alike = float(((two == 2).mean() - usual**2) / (usual * (1 - usual)))
    return tried, alike


def start_range(rounds=60):
    """How much worse than the best split a race may be and still count as a possible start. A step of known size is put into random orders of real seasons at a known race.
    Only steps that the page would report count, because the range is only shown for those. The value used is the smallest one whose range holds the true start in 95% of them."""
    level, circuits, rng = N.race_level(table("pace")), N.Circuits(table("circuits")), np.random.default_rng(7)
    seasons = [m.sort_values("date").v.to_numpy(float) for y in (2021, 2022, 2023) for _, m in N.without_circuit(level[level.year == y], circuits).groupby("team")]
    seasons = [v for v in seasons if N.enough(len(v))]
    sizes = [abs(float(N.step(v[None])[2][0])) for v in seasons if N.chance_of(v, "step") <= N.SURE]
    needs, wide = [], []
    for v in seasons:
        _, k, size = (x[0] for x in N.step(v[None]))
        calm = v - np.where(np.arange(len(v)) >= k, size, 0)  # without its own clearest step
        for _ in range(rounds):
            at = int(rng.integers(N.LEAST, len(v) - N.LEAST + 1))
            made = rng.permutation(calm) + np.where(np.arange(len(v)) >= at, rng.choice(sizes) * rng.choice([-1, 1]), 0)
            if N.chance_of(made, "step", 500) > N.SURE:
                continue
            at_k, worse = N.fits(made)
            needs.append(float(worse[at_k == at][0]))
            wide.append((at_k, worse, at))
    tried = []
    for within in (1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15):
        inside = [q[w <= within] for q, w, _ in wide]
        tried.append(dict(within=within, holds=round(float(np.mean([q.min() <= at <= q.max() for q, (_, _, at) in zip(inside, wide)])), 4),
                          races=round(float(np.mean([q.max() - q.min() + 1 for q in inside])), 1)))
    return dict(steps=len(needs), sizes=[round(x, 2) for x in sorted(sizes)],
                best_split_is_the_start=round(float(np.mean([v == 0 for v in needs])), 3), tried=tried,
                used=next((x["within"] for x in tried if x["holds"] >= 0.95), None))


if __name__ == "__main__":
    start = start_range()
    print("start of a change:", start)
    with ProcessPoolExecutor(6) as ex:
        tried = list(ex.map(one, [(h, p) for h in (2.0, 4.0, 8.0, 100.0) for p in (3.0, 10.0, 30.0, 100.0)]))
    t = pd.DataFrame(tried)
    print(t.to_string())
    lean = N.leaning(table("telemetry"))
    tried_hold, alike = holds(table("cars"))
    print(tried_hold, "two cars of a team alike:", round(alike, 3))
    out = dict(chosen_on="2019 to 2023", track_fit=dict(tried=tried, used=dict(half=N.HALF, pull=N.PULL)),
               spread_kmh=dict(straight=round(float(lean.straight.std()), 3), corner=round(float(lean.corner.std()), 3)),
               start_of_a_change=start, reliability=dict(tried=tried_hold, used=Y.HOLD, two_cars_alike=round(alike, 3)))
    print(out["spread_kmh"], np.corrcoef(lean.straight, lean.corner)[0, 1].round(3))
    f = g.ROOT / "results" / "season_settings.json"
    out |= {k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if k == "setup_guess_on_2021_to_2023"}  # written by 93_season_checks.py dev
    f.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
