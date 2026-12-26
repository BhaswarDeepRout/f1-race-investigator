"""Who is driving, from one corner? Four models on the same race weekends, checked on seasons none of them saw.

    python scripts/43_fingerprint.py settings   choose the length of training on 2023, learned from 2022
    python scripts/43_fingerprint.py score      2024 and 2025, once; refuses to run again while the result exists
    python scripts/43_fingerprint.py pedals     the winner again without gear and engine speed, which give the car away; for information, also once
    python scripts/43_fingerprint.py shuffled   the same run with drivers mixed up within each team and weekend; for testing the script
"""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import fingerprint as F
from f1ri import gitstore as g
from f1ri import net as N
from f1ri.power import wait_for_battery

MODELS = g.DATA / "models"
NAMES = ["LightGBM on hand-made features", "network from scratch", "pre-trained, new last layer only", "pre-trained, fully fine-tuned"]
SHARES, SEEDS, BATCH = [0.25, 0.5, 1.0], [0, 1, 2], 256
GRID = {NAMES[0]: [100, 200, 400, 800], NAMES[1]: [4, 8, 16], NAMES[2]: [15, 40, 100], NAMES[3]: [4, 8, 16]}  # trees, or passes over the labelled windows
RATE = {NAMES[1]: (2e-3, 2e-3), NAMES[2]: (0, 3e-3), NAMES[3]: (5e-4, 2e-3)}  # learning rate of the network and of the last layer
TREES = dict(learning_rate=0.05, num_leaves=31, min_child_samples=50, reg_lambda=5, subsample=0.8, subsample_freq=1, colsample_bytree=0.8)
CLOSE = 0.01  # the shortest training within this much of the best is chosen
CHOSEN = g.ROOT / "configs" / "fingerprint.json"


def load(check, learn, mode=""):
    """Learning and checking windows with the same drivers in both. mode: "shuffled", "pedals" or nothing."""
    parts = {}
    for y in (*learn, check):
        z = np.load(MODELS / f"corners-{y}.npz")
        parts[y] = pd.read_parquet(MODELS / f"corners-{y}.parquet"), F.even_throttle(z["car"]), z["turn"]
        if mode == "pedals":
            parts[y][1][:, 3:] = N.MEAN[3:, None]
    row, car, turn = pd.concat([parts[y][0] for y in learn], ignore_index=True), np.concatenate([parts[y][1] for y in learn]), np.concatenate([parts[y][2] for y in learn])
    q, qcar, qturn = parts[check]
    weekends = row.drop_duplicates(["year", "event", "driver"]).driver.value_counts()
    drivers = sorted(set(weekends[weekends >= F.ENOUGH].index) & set(q.driver))
    k, kq = row.driver.isin(drivers).to_numpy(), q.driver.isin(drivers).to_numpy()
    left_out = {d: int(n) for d, n in q.driver[~kq].value_counts().items()}
    row, car, turn, q, qcar, qturn = row[k].reset_index(drop=True), car[k], turn[k], q[kq].reset_index(drop=True), qcar[kq], qturn[kq]
    number = {d: i for i, d in enumerate(drivers)}
    y, yq = row.driver.map(number).to_numpy(copy=True), q.driver.map(number).to_numpy(copy=True)
    last = row[row.year == max(row.year)] if row.year.nunique() else row
    learned_team = np.array([(last[last.driver == d] if (last.driver == d).any() else row[row.driver == d]).team.mode()[0] for d in drivers])
    pairs = q.drop_duplicates(["event", "team", "driver"]).groupby(["event", "team"]).driver.apply(list)
    mate = {(e, d): next(iter(number[o] for o in crew if o != d), -1) for (e, _), crew in pairs.items() for d in crew}
    mates = np.array([mate[k] for k in zip(q.event, q.driver)])
    if mode == "shuffled":  # within one team and weekend nothing but chance is left to tell drivers apart
        rng = np.random.default_rng(9)
        for d, v in ((row, y), (q, yq)):
            for i in d.groupby(["year", "event", "team"]).indices.values():
                v[i] = rng.permutation(v[i])
        mates = np.array([mate[k] for k in zip(q.event, np.array(drivers)[yq])])
    return dict(row=row, car=car, turn=turn, y=y, q=q, qcar=qcar, qturn=qturn, yq=yq, drivers=drivers, learned_team=learned_team, mates=mates, left_out=left_out)


def inputs(car, turn):
    scaled = ((car - N.MEAN[:, None]) / N.SPREAD[:, None]).astype(np.float32)
    return N.together(scaled, np.ones((len(car), car.shape[2]), bool), turn.astype(np.float32))


def some(row, share, seed):
    """Windows from a share of the race weekends of every season."""
    if share == 1:
        return np.arange(len(row))
    rng, names = np.random.default_rng([seed, 5]), []
    for _, e in row.groupby("year").event.unique().items():
        names += [(_, x) for x in rng.permutation(sorted(e))[: round(share * len(e))]]
    want = set(names)
    return np.flatnonzero([k in want for k in zip(row.year, row.event)])


def chances(model, x):
    model.eval()
    with torch.no_grad():
        return np.concatenate([torch.softmax(model(x[i : i + 4096]), 1).numpy() for i in range(0, len(x), 4096)])


def train(job):
    """One model, one seed, one share of the labels. Returns the chance of each driver for every checked window, for each length asked for."""
    name, check, learn, share, seed, lengths, mode = job
    wait_for_battery()
    torch.set_num_threads(2)
    torch.manual_seed(seed)
    d, began, out = load(check, learn, mode), time.time(), {}
    use, classes = some(d["row"], share, seed), len(d["drivers"])
    y = d["y"][use]
    if name == NAMES[0]:
        a, b = F.by_hand(d["car"][use], d["turn"][use]), F.by_hand(d["qcar"], d["qturn"])
        for n in lengths:
            m = lgb.LGBMClassifier(n_estimators=n, random_state=seed, n_jobs=2, verbose=-1, **TREES)
            p = np.zeros((len(b), classes))
            m.fit(a, y, callbacks=[lambda e: e.iteration % 25 == 0 and wait_for_battery() or None])
            p[:, m.classes_] = m.predict_proba(b)
            out[n] = p.astype(np.float32)
        return job, out, time.time() - began
    net = N.Net()
    if name != NAMES[1]:
        net.load_state_dict(torch.load(MODELS / "pretrain-1.pt", weights_only=True)["net"])
    model, x, xq, y = N.Reader(net, classes), inputs(d["car"][use], d["turn"][use]), inputs(d["qcar"], d["qturn"]), torch.as_tensor(y)
    if name == NAMES[2]:  # the network stays as it is, so its features are worked out once
        model.eval()
        with torch.no_grad():
            x, xq = (torch.cat([model.pooled(v[i : i + 4096]) for i in range(0, len(v), 4096)]) for v in (x, xq))
        middle, wide = x.mean(0), x.std(0) + 1e-6
        x, xq, model = (x - middle) / wide, (xq - middle) / wide, model.last
        groups = [(model, RATE[name][1])]
    else:
        groups = [(model.net, RATE[name][0]), (model.last, RATE[name][1])]
    start = {k: v.clone() for k, v in model.state_dict().items()}
    for passes in lengths:
        model.load_state_dict(start)
        N.fit(model, groups, x, y, passes, BATCH, np.random.default_rng([seed, passes]))
        out[passes] = chances(model, xq)
    return job, out, time.time() - began


def kept(job):
    """Train, or read what an earlier, interrupted run already finished."""
    name, check, _, share, seed, lengths, mode = job
    file = MODELS / "fingerprint" / f"{NAMES.index(name)}-{check}-{share:g}-{seed}-{'-'.join(map(str, lengths))}{mode}.npz"
    if file.exists():
        z = np.load(file)
        return job, {n: z[str(n)] for n in lengths}, 0.0
    job, out, took = train(job)
    file.parent.mkdir(exist_ok=True)
    part = file.with_suffix(".part.npz")
    np.savez(part, **{str(n): p for n, p in out.items()})
    part.replace(file)
    return job, out, took


def run(jobs, workers=7):
    began = time.time()
    with ProcessPoolExecutor(workers) as ex:
        for i, f in enumerate(as_completed([ex.submit(kept, j) for j in jobs]), 1):
            job, out, took = f.result()
            print(f"{i}/{len(jobs)}  {time.time() - began:5.0f} s  {job[0]}, {job[1]}, {job[3]:.0%} of the labels, seed {job[4]}: {took:.0f} s", flush=True)
            yield job, out


def changed_teams(d, p):
    """Drivers who drive for another team than in the seasons learned from: who does the model think they are?"""
    out, best, team = {}, p.argmax(1), d["learned_team"]
    for i, code in enumerate(d["drivers"]):
        now = d["q"].team[d["yq"] == i]
        if not len(now) or now.mode()[0] == team[i]:
            continue
        w, new = best[d["yq"] == i], now.mode()[0]
        old_mates, new_mates = (np.flatnonzero((team == x) & (np.arange(len(team)) != i)) for x in (team[i], new))
        out[code] = {"windows": len(w), "from": team[i], "to": new, "called_themselves": round(float((w == i).mean()), 3),
                     "called_old_teammate": round(float(np.isin(w, old_mates).mean()), 3), "called_a_driver_of_the_new_team": round(float(np.isin(w, new_mates).mean()), 3),
                     "others_called_this_driver": round(float((best[d["yq"] != i] == i).mean()), 3)}
    return out


if __name__ == "__main__":
    kind = sys.argv[1]
    result = g.ROOT / "results" / "fingerprint.json"
    if kind == "settings":
        (check, learn), table = next(iter(F.REHEARSAL.items())), {n: {} for n in NAMES}
        d = load(check, learn)
        for job, out in run([(n, check, learn, 1.0, 0, GRID[n], "") for n in NAMES]):
            table[job[0]] = {k: round(float((p.argmax(1) == d["yq"]).mean()), 4) for k, p in out.items()}
        chosen = {n: min(k for k, v in t.items() if v >= max(t.values()) - CLOSE) for n, t in table.items()}
        note = f"{check}, learned from {learn[0]}, seed 0, share of windows with the right driver"
        CHOSEN.write_text(json.dumps(dict(chosen_on=note, tried=table, chosen=chosen), indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(table, indent=1), chosen)
        sys.exit()
    mixed = kind == "shuffled"
    if kind == "score" and result.exists():
        sys.exit("Scored already. The result is in results/fingerprint.json.")
    chosen = json.loads(CHOSEN.read_text(encoding="utf-8"))["chosen"]
    seeds, shares = (SEEDS[:1], [1.0]) if mixed else (SEEDS, SHARES)
    if kind == "pedals":
        out, name = json.loads(result.read_text(encoding="utf-8")), json.loads(result.read_text(encoding="utf-8"))["winner"]
        if "without_gear_and_engine_speed" in out:
            sys.exit("Done already.")
        data = {c: load(c, learn, "pedals") for c, learn in F.SEASONS.items()}
        found = {(j[1], j[4]): next(iter(o.values())) for j, o in run([(name, c, learn, 1.0, s, [chosen[name]], "pedals") for c, learn in F.SEASONS.items() for s in SEEDS], 6)}
        each = [F.scores(np.asarray(found[c, s]), d["yq"], d["mates"], d["learned_team"]) for s in SEEDS for c, d in data.items()]
        weekend = np.concatenate([(str(c) + d["q"].event).to_numpy() for c, d in data.items()])
        both = {k: np.mean([np.concatenate([each[2 * i][k], each[2 * i + 1][k]]) for i in range(len(SEEDS))], axis=0) for k in each[0]}
        out["without_gear_and_engine_speed"] = {k: dict(zip(("mean", "low", "high"), (round(x, 4) for x in F.interval(v, weekend)))) for k, v in both.items()}
        result.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(out["without_gear_and_engine_speed"], indent=1))
        sys.exit()
    data = {check: load(check, learn, kind) for check, learn in F.SEASONS.items()}
    jobs = [(n, c, learn, s, seed, [chosen[n]], kind) for s in shares[::-1] for n in NAMES for c, learn in F.SEASONS.items() for seed in seeds]
    found = {job[:2] + job[3:5]: next(iter(out.values())) for job, out in run(jobs)}
    weekend = np.concatenate([(str(c) + d["q"].event).to_numpy() for c, d in data.items()])
    season = np.concatenate([np.full(len(d["yq"]), c) for c, d in data.items()])
    made, table = {}, {}

    def spanned(v):
        return dict(zip(("mean", "low", "high"), (round(x, 4) for x in F.interval(v, weekend))))

    for n in NAMES:
        for s in shares:
            each = []
            for seed in seeds:
                both = [F.scores(found[n, c, s, seed], d["yq"], d["mates"], d["learned_team"]) for c, d in data.items()]
                each.append({k: np.concatenate([q[k] for q in both]) for k in both[0]})
            made[n, s] = {k: np.mean([e[k] for e in each], axis=0) for k in each[0]}
            table.setdefault(n, {})[f"{s:.0%}"] = {k: spanned(made[n, s][k]) | dict(seeds=[round(float(np.nanmean(e[k])), 4) for e in each]) for k in each[0]}
    full = {n: made[n, 1.0] for n in NAMES}

    ahead = {f"{a} minus {b}": {f"{s:.0%}": spanned(made[a, s]["driver"] - made[b, s]["driver"]) for s in shares}
             for a, b in ((NAMES[1], NAMES[0]), (NAMES[2], NAMES[0]), (NAMES[3], NAMES[0]), (NAMES[2], NAMES[1]), (NAMES[3], NAMES[1]), (NAMES[3], NAMES[2]))}
    best = NAMES[0]
    for n in NAMES[1:]:  # from simple to complex; a more complex one must earn its place
        if spanned(full[n]["driver"] - full[best]["driver"])["low"] > 0:
            best = n
    seasons = {str(c): {n: {k: round(float(np.nanmean(v[season == c])), 4) for k, v in full[n].items()} for n in NAMES} for c in data}
    lap = {}
    for n in NAMES:  # all corners of a lap together, for information
        lap[n] = {}
        for c, d in data.items():
            sums = [pd.DataFrame(np.log(found[n, c, 1.0, seed] + 1e-6)).groupby([d["q"].event.to_numpy(), d["yq"], d["q"].lap.to_numpy()]).sum() for seed in seeds]
            lap[n][str(c)] = round(float(np.mean([(x.to_numpy().argmax(1) == x.index.get_level_values(1)).mean() for x in sums])), 4)
    out = dict(
        windows=int(len(weekend)), weekends=int(len(set(weekend))),
        drivers={str(c): len(d["drivers"]) for c, d in data.items()}, chance={str(c): round(1 / len(d["drivers"]), 4) for c, d in data.items()},
        left_out_not_seen_before={str(c): d["left_out"] for c, d in data.items()}, settings=chosen, scores=table, differences_in_driver_right=ahead, winner=best,
        more_than_the_team={n: spanned(full[n]["driver"] - full[n]["team_then_coin"]) for n in NAMES}, tells_teammates_apart=bool(F.interval(full[best]["against_teammate"], weekend)[1] > 0.5),
        by_season=seasons, whole_lap_driver_right=lap,
        changed_teams={str(c): {n: changed_teams(d, np.mean([found[n, c, 1.0, s] for s in seeds], axis=0)) for n in NAMES} for c, d in data.items()})
    text = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    if mixed:
        print(text)
    else:
        result.write_text(text, encoding="utf-8", newline="\n")
        print(json.dumps({k: out[k] for k in ("windows", "winner", "tells_teammates_apart", "scores")}, indent=1))
