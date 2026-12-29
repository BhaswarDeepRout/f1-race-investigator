"""The locked test: every feature that predicts or classifies, on a season that nothing was built on. The rules for a pass are in DECISIONS.md and in RULES below, written before 2026 was read.

    python scripts/140_locked_test.py rehearse     2025 as if it were the locked season: the tables are built again from the raw files, in a folder of their own
    python scripts/140_locked_test.py run          2026, once. Stops unless the owner has opened the test (configs/locked_test_opened.json) and nothing changed since the freeze

First every table is built, then everything is scored in one go. No score is printed before all of them are saved. A step that is done is not done again, so a stopped run can go on.
Nothing in the app is changed by this script.
"""

import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from f1ri.power import wait_for_battery  # noqa: E402

CIRCUITS = {"sao-paulo": "São Paulo Grand Prix", "abu-dhabi": "Abu Dhabi Grand Prix", "monaco": "Monaco Grand Prix"}  # full telemetry, for the artificial faults
AGAIN = ("saudi-arabian-grand-prix", "japanese-grand-prix")  # the rehearsal fetches the telemetry of these two races again and takes the other races as saved
LEAST = 10  # cases, races and weekends: the same limit as everywhere
FAULTS = "artificial faults only"
SEASONS, REASONS = Path("f1db/src/data/seasons"), ("race.yml", "race-results.yml")  # F1DB: how each car's race ended

# What must hold for a pass. `better` names the baselines whose gain must have a 95% range above 0, over whole races or weekends. `also` names further conditions, worked out in the scores.
RULES = {
    "stewards": dict(n=1, better=["usual"], also=["enough_penalties"]),
    "slow": dict(n=3, better=[], also=["better_than_the_rule_in_every_race", "right_in_8_of_10_when_it_says_something"], never="passed"),
    "fingerprint": dict(n=4, better=["lightgbm", "team_then_coin"], also=[]),
    "tyres": dict(n=7, better=["same_line"], also=[]),
    "fit": dict(n=11, better=["without_circuit"], also=[]),
    "pits": dict(n=13, better=["average"], also=[]),
    "reliability": dict(n=14, better=["field"], also=[]),
    "driver-or-car": dict(n=15, better=["equal", "old_gaps", "a_tenth_of_the_old_gaps"], also=[]),
    "forecast": dict(n=17, better=["same", "line"], also=["knowing_the_tyres_helps"]),
    "what-if": dict(n=18, better=["nothing", "without_tyres"], also=[]),
    "mistakes": dict(n=21, better=[], also=["finds_half", "picks_fewer_others_than_slow_laps", "sorts_better_than_the_loss"]),
    "similar": dict(n=25, better=["same_lap_time", "random"], also=[]),
    "progress": dict(n=26, better=["still", "shuffled", "average"], also=["also_without_monaco_2025"]),
    "following": dict(n=27, better=["no loss", "pace ahead"], also=[]),
    "development": dict(n=29, better=["nothing_develops", "average", "last"], also=["also_without_monaco_2025", "a_trend_by_chance_in_at_most_5_percent"]),
    "turning": dict(n=30, better=["place_only"], also=["chances_of_60_to_80_hold"]),
    "overtake": dict(n=32, better=["usual", "only pace", "only gap", "only tyres", "only queue"], also=["chances_of_60_to_80_hold"]),
    "telemetry": dict(n=None, better=[], also=["at_least_0.05", "range_above_0"]),
}


def verdict(name, r):
    """passed, failed or too few cases, from the rules alone."""
    rule = RULES[name]
    if min([r["cases"], *r.get("counts", {}).values()]) < LEAST and "never" not in rule:
        return "too few cases to tell"
    ok = all(r["better_than"][k]["low"] > 0 for k in rule["better"]) and all(r["also"][k] for k in rule["also"])
    if "never" in rule:
        return f"{'holds' if ok else 'does not hold'}, on {FAULTS}"
    return "passed" if ok else "failed"


def settle(f):
    """Makes sure that a file is on the disk and not only on its way there, in case the power fails."""
    with open(f, "r+b") as q:
        os.fsync(q.fileno())


def save(f, text):
    """Complete or not at all."""
    part = f.with_name(f.name + ".part")
    part.write_text(text, encoding="utf-8", newline="\n")
    settle(part)
    part.replace(f)


def mend(to, since):
    """After a sudden stop: files of the unfinished step that cannot be read are taken away, so that the step makes them again. Only in the test's own folder."""
    gone = []
    for f in to.rglob("*"):
        if f.is_file() and f.suffix in (".npz", ".json") and f.stat().st_mtime >= since - 2:
            try:
                if f.suffix == ".json":
                    json.loads(f.read_text(encoding="utf-8"))
                else:
                    with zipfile.ZipFile(f) as z:
                        assert z.testzip() is None
            except (ValueError, AssertionError, zipfile.BadZipFile, OSError, EOFError):
                f.unlink()
                gone.append(f.name)
    return gone


# --- Build --------------------------------------------------------------------------------------------------------------------------

def place(main, year):
    return main / "locked" / str(year)


def wanted(main, year):
    """The files of earlier seasons that the test takes as they are."""
    want = [f for y in range(2018, year) for f in sorted((main / "points" / str(y)).glob("*.npz"))]
    want += [main / "models" / f"corners-{y}.{e}" for y in (year - 2, year - 1) for e in ("npz", "parquet")] + [main / "models" / "pretrain-1.pt", main / "shared" / "wear_2019_2021.parquet"]
    want += [f for y in range(2018, 2023) for f in sorted((main / "shared" / "slow").glob(f"{y}-*.npz"))]
    want += [f for y in range(2018, 2023) for f in sorted((main / "shared" / "slow" / "ages").glob(f"{y}-*.npy"))]
    want += [main / "reference" / f"results-{y}.json" for y in range(2018, min(year, 2026))]
    want += [f for y in range(2018, year) for name in REASONS for f in sorted((main / SEASONS / str(y) / "races").glob(f"*/{name}"))]
    return want + [f for f in sorted((main / "pairs").glob("*.npz")) if int(f.name[:4]) < year]


def prepare(main, year):
    """Earlier seasons are taken as they are frozen. Nothing of the tested season is copied, except for the rehearsal most of its saved telemetry points and its race results."""
    to, copied, want = place(main, year), 0, wanted(main, year)
    if year <= 2025:
        want += [main / "reference" / f"results-{year}.json"] + [f for f in sorted((main / "points" / str(year)).glob("*.npz")) if f.stem not in AGAIN]
    for f in want:
        new = to / f.relative_to(main)
        if not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, new.with_name(new.name + ".part"))
            settle(new.with_name(new.name + ".part"))
            new.with_name(new.name + ".part").replace(new)
            copied += 1
    for d in ("results", "web/races", "score", "done", "tables", "shared", "strategy", "races", "models/fingerprint"):
        (to / d).mkdir(parents=True, exist_ok=True)
    print(f"{len(want)} files of earlier seasons, {copied} copied now", flush=True)


def steps(year):
    """Every step with its own command. They are the scripts of the app, which read the season from F1_LAST."""
    y = str(year)
    return [("small", ["01_fetch_small.py"]), ("tables", ["02_build_tables.py"]), ("incidents", ["03_build_incidents.py"]), ("laps", ["21_shared_tables.py"]),
        ("fia", ["22_fetch_references.py", "fia"]),
            ("results", ["84_fetch_places.py", y]), ("reasons", ["140_locked_test.py", "reasons"]),
                ("stops", ["54_pit_lane.py", "rows"]), ("pairs", ["09_fetch_pairs.py", "--go", "--new"]), ("moments", ["10_find_incidents.py"]),
            ("features", ["13_features.py"]), ("points", ["40_lap_points.py", "label", y]), ("corners", ["42_corner_windows.py", y]), ("season", ["90_season_tables.py"]),
                ("form", ["70_driver_figures.py"]),
            ("strategy", ["55_strategy_data.py"]), ("forecasts", ["56_tyres.py", "rows"]), ("chain", ["80_chain_rows.py"]), ("races", ["140_locked_test.py", "races"]),
                ("faults", ["140_locked_test.py", "faults"]),
            ("noted", ["140_locked_test.py", "noted"]), ("networks", ["140_locked_test.py", "networks"]), ("simulation", ["node", "check-tyres.mjs", "locked"])]


def environment(main, year):
    to = place(main, year)
    return {**os.environ, "F1DATA": str(to), "F1_REPOS": str(main / "repos"), "F1_LAST": str(year), "F1_RESULTS": str(to / "results"), "F1_WEB": str(to / "web"), "PYTHONUTF8": "1",
        "PYTHONWARNINGS": "ignore"}


def build(main, year):
    to, env = place(main, year), environment(main, year)
    for name, command in steps(year):
        done = to / "done" / name
        if done.exists():
            continue
        wait_for_battery()
        started = to / "done" / f"{name}.started"
        if started.exists():
            print(f"{name}: goes on after a stop, {len(mend(to, started.stat().st_mtime))} unreadable files made again", flush=True)
        else:
            save(started, "")
        began = time.time()
        line = ["node", str(HERE.parent / "web" / "tools" / command[1]), *command[2:]] if command[0] == "node" else [sys.executable, str(HERE / command[0]), *command[1:]]
        log = to / "done" / f"{name}.log"  # what a step prints is only looked at when it fails
        for again in (True, False):
            with log.open("w", encoding="utf-8") as f:
                code = subprocess.run(line, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, cwd=HERE.parent / ("web" if command[0] == "node" else "")).returncode
            failed = [q.strip() for q in log.read_text(encoding="utf-8", errors="replace").splitlines() if "FAILED" in q]
            if not (again and (code or failed)):
                break
            print(f"{name}: tried once more", flush=True)
        print(f"{name}: {time.time() - began:.0f} s" + (f", {len(failed)} races could not be read" if failed else "") + (f", FAILED, see {log}" if code else ""), flush=True)
        if code:
            sys.exit(1)
        for f in to.rglob("*"):
            if f.is_file() and f.stat().st_mtime >= began - 2:
                settle(f)
        save(to / "done" / f"{name}.left_out", "\n".join(failed))
        save(done, f"{time.time() - began:.0f}\n")


def last():
    from f1ri import gitstore as g
    return g.LAST


def reasons():
    """F1DB's results of the tested season, at the commit that was pinned long before. Only these two files of each race are fetched, and from no other season."""
    from f1ri import gitstore as g
    store, sha, part = g.REPOS.parent / "f1db", g.CONFIG["f1db"], g.DATA / SEASONS / f"{last()}.part"
    listed = subprocess.run(["git", "-C", str(store), "ls-tree", "-r", "-z", sha, "--", f"src/data/seasons/{last()}/races"], capture_output=True, check=True).stdout.decode()
    files = {p: q.split()[2] for r in listed.split("\0") if r for q, p in [r.split("\t")] if Path(p).name in REASONS}
    for p, blob in files.items():
        f = part / Path(p).relative_to((SEASONS / str(last())).relative_to("f1db"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(subprocess.run(["git", "-C", str(store), "cat-file", "blob", blob], capture_output=True, check=True).stdout)
    shutil.rmtree(part.with_suffix(""), ignore_errors=True)
    part.rename(part.with_suffix(""))
    print(len(files), "files", flush=True)


def full_races():
    """The three races on which the artificial faults are made. One that was not held, or has no telemetry, is left out."""
    from f1ri import gitstore as g
    tree = g.tree(str(last()))
    return [dict(id=f"{last()}-{k}", year=last(), event=e) for k, e in CIRCUITS.items() if any(p.startswith(f"{e}/Race/") and p.endswith("_tel.json") for p in tree)]


def with_positions(d):
    """In how many laps of a race the car's position moves by more than 100 m, and how many laps there are. The source gives tenths of a metre."""
    x = d.groupby(["drv", "lap"]).x
    return int(((x.max() - x.min()) > 1000).sum()), x.ngroups


def fetch_races():
    import pandas as pd

    from f1ri import gitstore as g
    from f1ri import slow as S
    F, P = importlib.import_module("20_fetch_races"), importlib.import_module("60_full_points")
    F.OUT.mkdir(exist_ok=True)
    S.FULL.mkdir(parents=True, exist_ok=True)
    g.check_disk(0.6)
    for r in full_races():
        got = F.job(r)
        moves, of = with_positions(pd.read_parquet(F.OUT / f"{r['id']}.parquet", columns=["drv", "lap", "x"]))
        if moves <= of / 2:  # without positions there is no circuit to put the laps on. The same limit as in 40_lap_points.py: the race is left out and named
            print(f"{r['id']}: FAILED: the source has car positions for {moves} of {of} laps", flush=True)
            continue
        print(got, P.build(r["id"]), flush=True)


def faults():
    from f1ri import slow as S
    B, Q = importlib.import_module("62_slow_cases"), importlib.import_module("68_slow_looks")
    Q.OUT.mkdir(parents=True, exist_ok=True)
    ids = [r["id"] for r in full_races() if (S.FULL / f"{r['id']}.npz").exists()]  # a race that was left out above has no points
    S.RACES["locked"] = ids
    for r in ids:
        print(B.build((*S.key_of(r), r, ("train", "held out"), False)), flush=True)
        if (B.OUT / f"{r}.npz").exists():
            Q.ages(B.OUT / f"{r}.npz")


def noted():
    """Laps that race control noted as a mistake. Their telemetry is only fetched when there are enough of them to say something."""
    from f1ri import noted as D
    y = last()
    D.OUT.mkdir(parents=True, exist_ok=True)
    said = D.messages([y])
    (D.OUT / "said.json").write_text(json.dumps(dict(messages=len(said))))
    if len(said) >= LEAST:
        for line in (["110_noted_laps.py", str(y)], ["113_round2_mistakes.py", "measure", str(y)]):
            subprocess.run([sys.executable, str(HERE / line[0]), *line[1:]], stdin=subprocess.DEVNULL, check=True)


def networks():
    """The same training as for 2024 and 2025: the two seasons before, three runs, the settings chosen on 2023."""
    y, K = last(), importlib.import_module("43_fingerprint")
    chosen = json.loads(K.CHOSEN.read_text(encoding="utf-8"))["chosen"]
    list(K.run([(n, y, (y - 2, y - 1), 1.0, s, [chosen[n]], "score") for n in K.NAMES[:2] for s in K.SEEDS], 3))


# --- Score --------------------------------------------------------------------------------------------------------------------------

def part3():
    return importlib.import_module("130_round2_part3")


def shaped(d, ours, baselines, unit="races", what="", **more):
    """One row a race or weekend, smaller is better. The races of the app are left out of the result and stand beside it."""
    B = part3()
    q = d[~d.race.isin(B.APP)]
    names = {k: k if isinstance(k, str) else str(k) for k in (ours, *baselines)}
    return dict(measure=what, unit=unit, cases=len(q), ours=round(float(q[ours].mean()), 4), baselines={v: round(float(q[k].mean()), 4) for k, v in names.items() if k != ours},
                better_than={v: B.ranged(q[k] - q[ours]) for k, v in names.items() if k != ours}, with_the_races_of_the_app=round(float(d[ours].mean()), 4), also={}) | more


def score_stewards(y):
    import pandas as pd

    from f1ri import gitstore as g
    R, S = importlib.import_module("112_round2_stewards"), importlib.import_module("f1ri.steward")
    pick = json.loads(R.CHOICE.read_text(encoding="utf-8"))
    x = S.table(*(pd.read_parquet(g.DATA / "tables" / f"{n}.parquet") for n in ("incidents", "features")))
    past, now = x[x.year < y], x[x.year == y]
    d = now.assign(usual=S.usual(past, now.offence)[0], model=S.Model(past, pick["pull"], pick["words"]).chance(now))
    auc, over = R.R1.auc, R.R1.over_weekends
    q = d[~d.weekend.isin(R.R1.APP)]
    said = q[~q.usual.between(*R.R1.UNSURE, inclusive="neither")]
    return dict(measure="AUC, higher is better", unit="weekends", cases=int(q.weekend.nunique()), incidents=len(q), ours=round(auc(q.penalty, q.model), 4),
        baselines=dict(usual=round(auc(q.penalty, q.usual), 4)),
                better_than=dict(usual=over(q, lambda v: auc(v.penalty, v.model) - auc(v.penalty, v.usual))), with_the_races_of_the_app=round(auc(d.penalty, d.model), 4),
                also=dict(enough_penalties=bool(min(q.penalty.sum(), (1 - q.penalty).sum()) >= LEAST)),
                page=dict(usual_auc=over(q, lambda v: auc(v.penalty, v.usual)), answered=len(said), right_when_answered=round(float(((said.usual > 0.5) == (said.penalty == 1)).mean()), 3),
                          always_no_penalty_on_the_answered=round(float(1 - said.penalty.mean()), 3)))


def score_slow(y):
    import numpy as np

    from f1ri import looks as K
    Q = importlib.import_module("68_slow_looks")
    rule = json.loads((HERE.parent / "results" / "slow_looks.json").read_text(encoding="utf-8"))
    files = [f for k in CIRCUITS if (f := Q.CASES / f"{y}-{k}.npz").exists()]
    if not files:
        return dict(measure="", unit="races", cases=0, ours=None, baselines={}, better_than={}, also=dict.fromkeys(RULES["slow"]["also"], False))
    x, can, cause, out, race, _ = Q.load(files)
    tree, p = Q.grown(), np.zeros((len(x), len(Q.F.CAUSES)))
    p[:, tree.classes_] = tree.predict_proba(K.columns(x, can))
    p, hand = K.without(p, out), K.by_rule(x, can, out)
    good, plain = (p.argmax(1) == cause).astype(float), (hand.argmax(1) == cause).astype(float)
    said = (p.max(1) >= rule["limit"]) & (p.argmax(1) != K.NONE)
    by = {str(r): dict(ours=round(float(good[race == r].mean()), 4), rule=round(float(plain[race == r].mean()), 4)) for r in sorted(set(race))}
    return dict(measure="share of artificial faults named rightly, higher is better", unit="races", cases=len(files), faults=len(cause), ours=round(float(good.mean()), 4),
        baselines=dict(rule=round(float(plain.mean()), 4)),
                better_than={}, by_race=by, says_something=round(float(said.mean()), 4), right_when_it_does=round(float(good[said].mean()), 4),
                also=dict(better_than_the_rule_in_every_race=all(v["ours"] > v["rule"] for v in by.values()), right_in_8_of_10_when_it_says_something=bool(good[said].mean() >= 0.8)))


def score_fingerprint(y):
    import numpy as np
    import pandas as pd

    from f1ri import fingerprint as F
    F.SEASONS[y] = (y - 2, y - 1)
    K, D = importlib.import_module("43_fingerprint"), importlib.import_module("71_driver_checks")
    d, (q, drivers, p) = K.load(y, F.SEASONS[y]), D.saved(y)
    assert drivers == d["drivers"] and (q.lap.to_numpy() == d["q"].lap.to_numpy()).all()
    ours, trees = (F.scores(p[k], d["yq"], d["mates"], d["learned_team"]) for k in ("network", "lightgbm"))
    t = pd.DataFrame(dict(race=f"{y} " + q.event, network=1 - ours["driver"], lightgbm=1 - trees["driver"], team_then_coin=1 - ours["team_then_coin"])).groupby("race").mean().reset_index()
    return shaped(t, "network", ["lightgbm", "team_then_coin"], "weekends", "share of corners with the wrong driver", drivers=len(drivers), chance=round(1 - 1 / len(drivers), 4),
                  teammate_preferred_rightly=round(float(np.nanmean(ours["against_teammate"])), 4), left_out_not_seen_before=d["left_out"])


def score_tyres(y):
    D = importlib.import_module("111_round2_drivers")
    b = json.loads((HERE.parent / "results" / D.CHOICE).read_text(encoding="utf-8"))["tyres"]
    r = D.wear_ahead(D.stints(), (y,), b["spread"], b["noise"])
    r = r.assign(race=r.year.astype(str) + " " + r.event, miss=(r.guess - r.real).abs(), same_line=r.real.abs(), shared_line=(r.common - r.real).abs())
    return shaped(r.groupby("race")[["miss", "same_line", "shared_line"]].mean().reset_index(), "miss", ["same_line", "shared_line"], what="seconds over 10 laps", drivers_and_races=len(r))


def round2(y):
    B = importlib.import_module("120_round2_part2")
    B.LAST, B.YEARS = y, (y,)
    return B


def score_fit(y):
    B = round2(y)
    s = B.settled("fit")
    m = B.forecast_check("fit", dict(fit=s["setting"], without_circuit=s["without_circuit"]))[0].reset_index(names=["year", "event"])
    m["race"] = m.year.astype(str) + " " + m.event
    P = part3()
    q = m[~m.race.isin(P.APP)]
    return shaped(m, "fit", ["without_circuit", "average", "last"], what="race pace in percent of a lap", page_better_than={k: P.ranged(q[k] - q.without_circuit) for k in ("average", "last")})


def nothing(name, measure, unit):
    """No case at all: too few to tell."""
    return dict(measure=measure, unit=unit, cases=0, ours=None, baselines={}, better_than={}, also=dict.fromkeys(RULES[name]["also"], False))


def score_pits(y):
    d = part3().pits([y])
    return shaped(d, "last season counts 0", ["average", "last season counts 1"], what="seconds in the pit lane against the middle stop", teams_a_race=round(float(d.teams.mean()), 1))


def score_reliability(y):
    """What the page runs is the field's share, so `field` is the page and `ours` is what was left out of it."""
    B = round2(y)
    s = B.settled("reliability")["setting"]
    _, cars = B.failures()
    now = cars[cars.year == y]
    unknown = sorted(now.event[~now.found].unique())  # no reason can be looked up for a car of these races, and that is not "no failure"
    m, said = B.failure_losses(cars[(cars.year != y) | ~cars.event.isin(unknown)], (y,), [(s["seasons_before"], s["hold"])])
    m = m.rename(columns={str((s["seasons_before"], s["hold"])): "team", str(("field", s["seasons_before"])): "field"}).reset_index(names=["year", "event"])
    m["race"] = m.year.astype(str) + " " + m.event
    said = said[~(said.year.astype(str) + " " + said.event).isin(part3().APP)]
    return shaped(m, "team", ["field"], what="log loss for a failure of the car", counts=dict(failures=int(said.failed.sum())), starts=int(said.starts.sum()), races_without_reasons=unknown)


def score_driver_or_car(y):
    import pandas as pd

    B, measure = round2(y), "gap between two new teammates in percent of a lap"
    s, z = B.settled("drivercar")["setting"], B.pairs((y,))
    if z.empty:
        return nothing("driver-or-car", measure, "pairs of teammates")
    d = dict(ours=z.real - B.mixed(z, s["qualifying"], s["believed"]), equal=z.real, old_gaps=z.real - z.old, a_tenth_of_the_old_gaps=z.real - 0.1 * z.old)
    return shaped(pd.DataFrame({k: v.astype(float).abs() for k, v in d.items()}).assign(race=z.a + " " + z.b), "ours", ["equal", "old_gaps", "a_tenth_of_the_old_gaps"], "pairs of teammates", measure)


MOVES = "gap to the teammates of a season in percent of a lap"


def score_progress(y):
    """What the page runs is `still`: no driver ever changes. `ours` is the version with levels that move."""
    import pandas as pd

    from f1ri import form as F
    from f1ri import season as N
    D = importlib.import_module("111_round2_drivers")
    b, pace = json.loads((HERE.parent / "results" / D.CHOICE).read_text(encoding="utf-8"))["progress"], pd.read_parquet(D.KEEP / "form_pace.parquet")
    pace = pace[pace.year <= y]

    def one(p):
        s = F.seasons(p)
        d = D.progress_ahead(s, p, (y,), b["base"], b["drift"], b["noise"])
        if d.empty:
            return nothing("progress", MOVES, "pairs of teammates")
        d["still"] = D.progress_ahead(s, p, (y,), b["base"], 0.0, b["noise"]).order
        return shaped(D.pairs_once(d, p).rename_axis("race").reset_index(), "order", RULES["progress"]["better"], "pairs of teammates", MOVES)

    r, less = one(pace), one(pace[(pace.year != N.SLOWED[0]) | (pace.event != N.SLOWED[1])])
    return r | dict(also=dict(also_without_monaco_2025=holds("progress", less)), without_monaco_2025=less)


def holds(name, r):
    return bool(r["better_than"]) and all(r["better_than"][k]["low"] > 0 for k in RULES[name]["better"])


def score_following(y):
    return shaped(part3().following([y]), "air", ["no loss", "pace ahead", "pace ahead in part"], what="seconds a lap")


def score_development(y):
    from f1ri import season as N
    B, C = round2(y), importlib.import_module("93_season_checks")
    s, C.YEARS = B.settled("development"), (y,)
    m, r = B.forecast_check("development", dict(development=s["setting"], nothing_develops=s["nothing_develops"]))
    m = m.reset_index(names=["year", "event"])
    trends, by_chance, _ = C.reports(C.seasons(N.race_level(C.table("pace"))), "trend")
    base, less = RULES["development"]["better"], r["without_monaco_2025"]
    return shaped(m.assign(race=m.year.astype(str) + " " + m.event), "development", base, what="race pace in percent of a lap", without_monaco_2025=less,
                  trends=dict(team_seasons=len(trends), found=int(trends.reported.sum()) if len(trends) else 0, by_chance=round(by_chance, 4)),
                  also=dict(also_without_monaco_2025=all(less[f"better_than_{k}"]["low"] > 0 for k in base), a_trend_by_chance_in_at_most_5_percent=bool(by_chance <= 0.05)))


def score_turning(y):
    B = round2(y)
    d = B.corrected(B.given(y), (y,))
    d["race"] = d.year.astype(str) + " " + d.event
    q = d[~d.race.isin(part3().APP)]
    loss, r = B.turning_figures(d)[0].reset_index(names=["year", "event"]), B.turning_figures(q)[1]
    return shaped(loss.assign(race=loss.year.astype(str) + " " + loss.event), "p", ["place_only", "new"], what="log loss for the winner", seventy=r["seventy"]["as_it_was"],
                  also=dict(chances_of_60_to_80_hold=r["seventy"]["as_it_was"]["holds"]))


def score_forecast(y):
    import numpy as np
    import pandas as pd

    from f1ri import gitstore as g
    T = importlib.import_module("56_tyres")
    rows = pd.read_parquet(g.DATA / "shared" / "forecast_rows.parquet")
    before, now = rows[rows.year < y], rows[rows.year == y].reset_index(drop=True)
    old = before[before.year == y - 1]
    said, spare = T.guess(T.learn(before), now), T.guess(T.learn(before[before.year < y - 1]), old)["no_tyres"]
    wide = T.width(old.real.to_numpy(float) - spare, old.h)
    off = now.real.to_numpy(float) - said["no_tyres"]
    d = pd.DataFrame(dict(race=now.year.astype(str) + " " + now.event, ours=np.abs(off), **{k: (said[k] - now.real).abs() for k in ("same", "line", "trees")},
                          inside=[wide[h][0] <= v <= wide[h][1] for h, v in zip(now.h, off)]))
    m = d.groupby("race").mean().reset_index()
    r = shaped(m, "ours", ["same", "line", "trees"], what="seconds a lap", forecasts=len(d), within_range=round(float(m[~m.race.isin(part3().APP)].inside.mean()), 4), within_range_aim=0.8)
    P = part3()
    q = m[~m.race.isin(P.APP)]
    r["with_tyres_better_by"] = P.ranged(q.ours - q.trees)
    r["also"] = dict(knowing_the_tyres_helps=r["with_tyres_better_by"]["low"] > 0)
    return r


def by_race(rows):
    """The simulation saves each race when it is finished, and the range of a gain is drawn in the order of the rows. In a fixed order, the same rows always give the same range."""
    return sorted(rows, key=lambda r: r["race"])


def score_what_if(y):
    import pandas as pd

    from f1ri import gitstore as g
    rows = by_race(json.loads((g.DATA / "shared" / "part3_tyres_locked.json").read_text(encoding="utf-8")))
    ids = part3().APP
    named = {v: k for k, v in ids.items()}
    d = {k: pd.DataFrame([dict(race=named.get(r["race"], r["race"]), ours=r[k]["1"], without_tyres=r[k]["0"], nothing=r[k]["nothing"]) for r in rows if r["year"] == y]) for k in ("what_if", "game")}
    base = ["nothing", "without_tyres"]
    return shaped(d["what_if"], "ours", base, what="places", beat_the_strategist_for_information=shaped(d["game"], "ours", base, what="places"))


def score_mistakes(y):
    import numpy as np
    import pandas as pd

    from f1ri import mistakes as M
    from f1ri import noted as D
    said = json.loads((D.OUT / "said.json").read_text())["messages"]
    file = D.OUT / f"seen-{y}-{y}.pkl"
    out = dict(measure="laps noted by race control that the finder picks", unit="noted laps", messages=said, cases=0, ours=None, baselines={}, better_than={},
        also=dict.fromkeys(RULES["mistakes"]["also"], False))
    if not file.exists():
        return out
    return out | judged_mistakes(pd.read_pickle(file), M, np)


def judged_mistakes(d, M, np):
    R = importlib.import_module("113_round2_mistakes")
    rule = json.loads(R.CHOICE.read_text(encoding="utf-8"))["rule"]
    r, slow = R.result(d, R.picked(d, rule)), R.result(d, (d.loss >= 0.7).to_numpy())
    clear, noted_, race = np.array([M.strength(x, rule) for x in d.to_dict("records")]), (d.label == "noted").to_numpy(), d.event.to_numpy()
    groups, rng = [np.flatnonzero(race == k) for k in np.unique(race)], np.random.default_rng(0)
    gain = []
    for _ in range(4000):
        i = np.concatenate([groups[k] for k in rng.integers(len(groups), size=len(groups))])
        if 0 < noted_[i].sum() < len(i):
            gain.append(R.R1.auc(noted_[i], clear[i]) - R.R1.auc(noted_[i], d.loss.to_numpy()[i]))
    return dict(cases=r["noted"], ours=r, baselines=dict(lap_at_least_0_7_slow=slow),
                also=dict(finds_half=r["found"] >= r["noted"] / 2, picks_fewer_others_than_slow_laps=r["others_picked"] < slow["others_picked"],
                    sorts_better_than_the_loss=bool(np.quantile(gain, 0.025) > 0)))


def score_similar(y):
    return shaped(part3().similar([y]), "speed 3", ["same_lap_time", "random"], what="seconds between how two laps split over the sectors")


def score_overtake(y):
    import pandas as pd

    from f1ri import chances as C
    P, H = part3(), importlib.import_module("82_chain_checks")
    rows = P.table("chain_pass", range(2019, y + 1))
    q = C.counted(rows[rows.year == y])
    q = q.assign(p=C.Passing(rows, y).chance(q), race=q.year.astype(str) + " " + q.event)
    q = q[~q.race.isin(P.APP)]
    s = H.seventy(q.p.to_numpy(), q.passed.to_numpy(bool), pd.Series(q.race))
    return shaped(P.overtake([y]), "all", ["usual", *[f"only {k}" for k in ("pace", "gap", "tyres", "queue")]], what="log loss", laps=len(q), passes=int(q.passed.sum()), seventy=s,
        also=dict(chances_of_60_to_80_hold=s["holds"]))


def telemetry_rows(seasons):
    """The models of Milestone 2 exactly as in commit c61e37d: text only, and text plus telemetry, each season learned from the seasons before it, from 2022 on."""
    import numpy as np
    import pandas as pd
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    from f1ri import gitstore as g
    from f1ri import inputs as I
    from f1ri import text as t
    from f1ri.features import FEATURES

    T = g.DATA / "tables"
    inc, rcm, docs, feats = (pd.read_parquet(T / f"{n}.parquet") for n in ("incidents", "rcm", "docs", "features"))
    docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
    I.check_features(feats)
    X = I.steward_inputs(inc)
    X = X[X.id.isin(feats.id)]
    I.check_no_leak(X, rcm, docs)
    X["text"], X["weekend"] = [I.note_text(r) for r in X.itertuples()], X.year.astype(str) + X.event
    X["penalty"] = X.id.map(inc.set_index("id").group.map({"penalty": 1, "no penalty": 0}))
    X = X[X.penalty.notna()].astype({"penalty": int}).merge(feats, on="id").sort_values("id").reset_index(drop=True)
    assert X.year.min() >= 2022 and (X.n_cars == 2).all() and X.session.isin(["Race", "Sprint"]).all()
    rows = []
    for y in seasons:
        tr, te = X[X.year < y], X[X.year == y].copy()
        v, m, s = TfidfVectorizer(ngram_range=(1, 2), min_df=2).fit(tr.text), tr[FEATURES].mean(), tr[FEATURES].std().replace(0, 1)
        words, tel = ([v.transform(q.text).toarray() for q in (tr, te)], [0.3 * ((q[FEATURES] - m) / s).clip(-3, 3).to_numpy() for q in (tr, te)])
        for name, (a, b) in {"text only": words, "text plus telemetry": [np.hstack(q) for q in zip(words, tel)]}.items():
            te[name] = LogisticRegression(max_iter=5000).fit(a, tr.penalty).predict_proba(b)[:, 1]
        rows.append(te)
    return pd.concat(rows, ignore_index=True)


def telemetry_gain(d, rounds=10_000):
    import numpy as np
    auc = importlib.import_module("63_incident_checks").auc
    y, a, b = d.penalty.to_numpy(), d["text plus telemetry"].to_numpy(), d["text only"].to_numpy()
    rng, groups, v = np.random.default_rng(0), list(d.groupby("weekend").indices.values()), []
    while len(v) < rounds:
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        if 0 < y[i].sum() < len(i):
            v.append(auc(y[i], a[i]) - auc(y[i], b[i]))
    low, high = np.percentile(v, [2.5, 97.5])
    return dict(measure="AUC, higher is better", unit="weekends", cases=len(groups), incidents=len(d), penalties=int(y.sum()), ours=round(auc(y, a), 4), baselines={"text only": round(auc(y, b), 4)},
                better_than={"text only": dict(value=round(auc(y, a) - auc(y, b), 4), low=round(float(low), 4), high=round(float(high), 4))},
                also={"at_least_0.05": bool(auc(y, a) - auc(y, b) >= 0.05), "range_above_0": bool(low > 0)})


def score_telemetry(y):
    return telemetry_gain(telemetry_rows([y]))


SCORES = {k: globals()[f"score_{k.replace('-', '_')}"] for k in RULES}


def score(main, year):
    """All features, a few at a time. Each is saved without being shown; the results are read together at the end."""
    to, env = place(main, year), environment(main, year)
    todo, running, bad = [k for k in RULES if not (to / "score" / f"{k}.json").exists()], {}, []
    wait_for_battery()
    while todo or running:
        while todo and len(running) < 3:
            k = todo.pop(0)
            log = (to / "score" / f"{k}.log").open("w", encoding="utf-8")
            running[k] = subprocess.Popen([sys.executable, str(HERE / "140_locked_test.py"), "score", k], env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        time.sleep(1)
        for k in [k for k, p in running.items() if p.poll() is not None]:
            if running.pop(k).returncode:
                bad.append(k)
    if bad:
        sys.exit(f"could not be scored, see score/<name>.log: {', '.join(bad)}")
    made = {k: json.loads((to / "score" / f"{k}.json").read_text(encoding="utf-8")) for k in RULES}
    return {k: dict(n=RULES[k]["n"], verdict=verdict(k, r)) | r for k, r in made.items()}


def drops(old, new):
    """How much each figure changed since 2025. Positive: worse than in 2025."""
    out = {}
    for k, r in new.items():
        a, b = old[k]["ours"], r["ours"]
        if isinstance(a, float) and isinstance(b, float):
            out[k] = dict(in_2025=a, in_2026=b, worse_by=round((a - b) if "higher is better" in r["measure"] else (b - a), 4), verdict_2025=old[k]["verdict"], verdict_2026=r["verdict"])
    return out


def main():
    what = sys.argv[1]
    if what in ("reasons", "races", "faults", "noted", "networks"):
        return dict(reasons=reasons, races=fetch_races, faults=faults, noted=noted, networks=networks)[what]()
    if what == "score":
        from f1ri import gitstore as g
        r = SCORES[sys.argv[2]](g.LAST)
        return save(g.DATA / "score" / f"{sys.argv[2]}.json", json.dumps(r, indent=1, ensure_ascii=False) + "\n")
    year = dict(rehearse=2025, run=2026)[what]
    root = Path(json.loads((HERE.parent / "configs" / "data.json").read_text(encoding="utf-8"))["data_dir"]).expanduser()
    out, old = HERE.parent / "results" / f"locked_{year}{'' if year > 2025 else '_rehearsal'}.json", HERE.parent / "results" / "locked_2025_rehearsal.json"
    if year > 2025:
        if out.exists():
            sys.exit("The locked test was run once. It is not run again.")
        if not (HERE.parent / "configs" / "locked_test_opened.json").exists():
            sys.exit("2026 is locked. The owner has not opened the test.")
        subprocess.run([sys.executable, str(HERE / "141_freeze.py"), "check"], check=True, stdin=subprocess.DEVNULL)
    prepare(root, year)
    build(root, year)
    result = score(root, year)
    frozen = HERE.parent / "configs" / "frozen.json"
    data = dict(season=year, script=hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        frozen=hashlib.sha256(frozen.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if frozen.exists() and year > 2025 else None,
                left_out={f.stem: f.read_text(encoding="utf-8").splitlines() for f in sorted((place(root, year) / "done").glob("*.left_out")) if f.stat().st_size}, features=result)
    if year > 2025:
        data["against_2025"] = drops(json.loads(old.read_text(encoding="utf-8"))["features"], result)
    save(out, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    for k, r in result.items():
        print(k, r["verdict"], r["cases"], r["ours"], r["baselines"], flush=True)


if __name__ == "__main__":
    main()
