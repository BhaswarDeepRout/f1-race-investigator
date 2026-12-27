"""Does the locked test cope with a season that looks different? A made-up one, based on 2025: 11 teams, 22 cars, a new driver, a renamed team, a new circuit, a cancelled race.

    python scripts/143_made_up_season.py make      writes the season as local copies of the sources, in f1data/made. Nothing is downloaded
    python scripts/143_made_up_season.py run       the test script itself on it, step by step, then the scores
    python scripts/143_made_up_season.py check     what came out, to results/locked_made_up_season.json

Every figure of this season is invented. Only whether the script copes with it is looked at, never how good a feature is. The networks get one short training instead of the real one.
"""

import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
from f1ri import gitstore as g  # noqa: E402

MAIN = Path(g.CONFIG["data_dir"]).expanduser()
MADE = MAIN / "made"
# Two cars of a new team are copies of another car, a little slower. Both drivers raced before 2025, so they are also a new pair of known teammates.
COPIES = {"ALB": dict(drv="BOT", number="77", first="Valtteri", last="Bottas", id="valtteri-bottas", slower=0.10, team="Eleventh Team"),
          "STR": dict(drv="PER", number="11", first="Sergio", last="Perez", id="sergio-perez", slower=0.15, team="Eleventh Team")}
NUMBER = {"23": "ALB", "18": "STR"}
WORDS = {"BOR": "NEU", "Kick Sauber": "Audi", "Bortoleto": "Neumann", "BORTOLETO": "NEUMANN"}  # a driver nobody knows, and a team under a new name
NEW, OLD, GONE = "São Paulo Grand Prix", "Spanish Grand Prix", "Emilia Romagna Grand Prix"
FEED = {NEW: OLD, OLD: "Barcelona-Catalunya Grand Prix"}  # the name of one race moves to a circuit without a past, and its old circuit gets a new name
PAPERS = {"são-paulo-grand-prix": "madrid-grand-prix", "spanish-grand-prix": "barcelona-grand-prix"}  # the documents call both something else
PLACES = {"sao-paulo": "spain", "spain": "barcelona-catalunya", "emilia-romagna": "emilia-romagna"}
PUBLISHED = {"sao-paulo-grand-prix": "Spanish Grand Prix", "spanish-grand-prix": "Barcelona Grand Prix"}
SMALL = ("rcm.json", "session_info.json", "drivers.json", "session_laptimes.json", "weather.json", "corners.json")


def git(at, *line, **more):
    return subprocess.run(["git", "-C", str(at), *line], check=True, capture_output=True, **more).stdout


def store(real, made, files, keep):
    """A store beside the real one that shows other files under the same commit. `files`: path to new content. `keep`: path to a file id that stays."""
    sha = g.CONFIG["repos"][made.name] if made.name in g.CONFIG["repos"] else g.CONFIG["f1db"]
    made.mkdir(parents=True)
    git(made, "init", "-q")
    (made / ".git" / "objects" / "info").mkdir(exist_ok=True)
    (made / ".git" / "objects" / "info" / "alternates").write_text((real / ".git" / "objects").as_posix() + "\n", newline="\n")
    for k, v in (("uploadpack.allowFilter", "true"), ("uploadpack.allowAnySHA1InWant", "true"), ("core.autocrlf", "false")):
        git(made, "config", k, v)
    folder = made / "new"
    folder.mkdir()
    names = list(files)
    for i, p in enumerate(names):
        (folder / str(i)).write_bytes(files[p])
    ids = git(made, "hash-object", "-w", "--no-filters", "--stdin-paths", input="\n".join((folder / str(i)).as_posix() for i in range(len(names))).encode()).decode().split()
    lines = [f"100644 {b}\t{p}" for p, b in {**keep, **dict(zip(names, ids))}.items()]
    git(made, "update-index", "--index-info", input=("\n".join(lines) + "\n").encode())
    tree = git(made, "write-tree", "--missing-ok").decode().strip()
    who = {**os.environ, **{f"GIT_{a}_{b}": "made-up" for a in ("AUTHOR", "COMMITTER") for b in ("NAME", "EMAIL")}}
    new = git(made, "commit-tree", tree, "-m", "made up", env=who).decode().strip()
    (made / ".git" / "refs" / "replace").mkdir(parents=True)
    (made / ".git" / "refs" / "replace" / sha).write_text(new + "\n", newline="\n")
    (made / ".git" / "HEAD").write_text(sha + "\n", newline="\n")
    for f in folder.iterdir():
        f.unlink()
    folder.rmdir()


def in_store(at):
    return {x.split()[0] for x in git(at, "cat-file", "--batch-all-objects", "--batch-check").decode().splitlines()}


def renamed(text):
    for a, b in WORDS.items():
        text = re.sub(rf"\b{a}\b", b, text)
    return text


def number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def more_laps(d, seed, race):
    """Each copied car follows its original and loses a little more on every lap."""
    rng, n = np.random.default_rng(seed), len(d["drv"])
    each = [k for k, v in d.items() if isinstance(v, list) and len(v) == n]
    for drv, new in COPIES.items():
        rows, late = [i for i in range(n) if d["drv"][i] == drv], 1.0 if race else 0.0
        for i in rows:
            row, slower = {k: d[k][i] for k in each}, float(np.clip(rng.normal(new["slower"], 0.1), -0.05, 0.5))
            for k in ("lST", "pin", "pout"):  # the start of the lap, and the pits, come before this lap's own loss
                if k in row and np.isfinite(number(row[k])):
                    row[k] = round(number(row[k]) + late, 3)
            for k in ("time", "s2"):
                if np.isfinite(number(row[k])):
                    row[k] = round(number(row[k]) + slower, 3)
            late += slower if race else 0.0
            for k in ("sesT", "s2T", "s3T"):
                if k in row and np.isfinite(number(row[k])):
                    row[k] = round(number(row[k]) + late, 3)
            row |= dict(drv=new["drv"], dNum=new["number"], team=new["team"])
            for k in each:
                d[k].append(row[k])
    if race:
        end, lap = np.array([number(v) for v in d["sesT"]]), np.array(d["lap"])
        for x in np.unique(lap):
            here = [i for i in np.flatnonzero(lap == x) if np.isfinite(end[i])]
            for place, i in enumerate(sorted(here, key=lambda i: end[i]), 1):
                d["pos"][i] = place
    return d


def more_messages(d, laps, noted):
    """What race control says about a copied car's original, it says about the copy too. And a few spins, so that the mistake finder has something to look at."""
    each = [k for k, v in d.items() if isinstance(v, list) and len(v) == len(d["msg"])]
    for i in range(len(d["msg"])):
        for a, b in COPIES.items():
            old = next(n for n, c in NUMBER.items() if c == a)
            if f"{old} ({a})" in (d["msg"][i] or ""):
                for k in each:
                    d[k].append(d[k][i])
                d["msg"][-1] = d["msg"][i].replace(f"{old} ({a})", f"{b['number']} ({b['drv']})")
    if noted:
        base = np.datetime64(laps["t0"])
        for j, (drv, lap) in enumerate([(c, n) for c in ("RUS", "LEC", "GAS") for n in (14, 24, 34)]):
            i = next((i for i in range(len(laps["drv"])) if laps["drv"][i] == drv and laps["lap"][i] == lap), None)
            if i is not None:
                for k in each:
                    d[k].append(d[k][0])
                d["msg"][-1] = f"CAR {laps['dNum'][i]} ({drv}) {('SPUN', 'OFF TRACK')[j % 2]} AND CONTINUED AT TURN 5"
                d["time"][-1], d["lap"][-1] = str(base + np.timedelta64(int(number(laps["sesT"][i]) * 1000), "ms")), lap
    order = sorted(range(len(d["time"])), key=lambda i: d["time"][i])
    for k in each:
        d[k] = [d[k][i] for i in order]
    return d


def timing():
    real, tree = MAIN / "repos" / "2025", g.tree("2025")
    have, small = in_store(real), {p: b for p, b in tree.items() if p.rsplit("/", 1)[-1] in SMALL and not p.startswith(GONE)}
    raw, files, keep = {p: json.loads(b) for p, b in g.read_many("2025", small)}, {}, {}
    for i, (p, d) in enumerate(sorted(raw.items())):
        event, session, name = p.split("/")
        if name == "drivers.json":
            d["drivers"] += [dict(x, driver=c["drv"], team=c["team"], dn=c["number"], fn=c["first"], ln=c["last"]) for x in list(d["drivers"]) if (c := COPIES.get(x["driver"]))]
        elif name == "session_laptimes.json":
            d = more_laps(d, i, session in ("Race", "Sprint"))
        elif name == "rcm.json":
            laps = raw.get(f"{event}/{session}/session_laptimes.json")
            full = session == "Race" and event in (NEW, "Abu Dhabi Grand Prix", "Monaco Grand Prix")
            d = more_messages(d, laps | dict(t0=raw[f"{event}/{session}/session_info.json"]["t0_date"]) if full else None, full)
        elif name == "session_info.json" and event == NEW:
            d["session_info"]["Meeting"]["Circuit"] = dict(Key=999, ShortName="Made up")
        files[f"{FEED.get(event, event)}/{session}/{name}"] = renamed(json.dumps(d, ensure_ascii=False)).encode()
    for p, b in tree.items():  # telemetry is what is on this computer already; the copies drive the laps of their originals
        q = p.split("/")
        if p.endswith("_tel.json") and len(q) == 4 and b in have and q[0] != GONE:
            for who in (WORDS.get(q[2], q[2]), *([COPIES[q[2]]["drv"]] if q[2] in COPIES else [])):
                keep["/".join([FEED.get(q[0], q[0]), q[1], who, q[3]])] = b
    store(real, MADE / "repos" / "2025", files, keep)
    print("timing", len(files), "files changed,", len(keep), "telemetry files")


def papers():
    tree, files, keep = g.tree("DDocs"), {}, {}
    mine = {p: b for p, b in tree.items() if re.match(r"(extracted|classification)/2025/", p) and p.endswith(".json")}
    have = in_store(MAIN / "repos" / "DDocs")
    keep = {p: b for p, b in tree.items() if p not in mine and b in have}
    for p, body in g.read_many("DDocs", {p: b for p, b in mine.items() if b in have}):
        q, d = p.split("/"), json.loads(body)
        slug = PAPERS.get(q[2], q[2])
        for k in ("slug", "event_slug"):
            if isinstance(d, dict) and k in d:
                d[k] = PAPERS.get(d[k], d[k])
        if q[0] == "classification" and isinstance(d, dict):
            for page in d.get("pages", []):
                for table in page["tables"]:
                    for row in list(table["rows"]):
                        for a, c in COPIES.items():
                            if row.get("driver", "").split(" ")[-1].lower() == dict(ALB="albon", STR="stroll")[a]:
                                late = {k: re.sub(r"\d\d\.\d{3}$", lambda m: f"{min(59.999, float(m[0]) + 0.2):06.3f}", v) for k, v in row.items() if k in ("q1", "q2", "q3") and v}
                                table["rows"].append(row | late | dict(driver=f"{c['first']} {c['last']}", pos="22"))
        body = renamed(json.dumps(d, ensure_ascii=False))
        files["/".join([*q[:2], slug, *q[3:]])] = body.encode()
        car = str(d.get("car_number")) if isinstance(d, dict) else ""
        if car in NUMBER:  # a decision about the original is one about the copy too
            c = COPIES[NUMBER[car]]
            copy = d | dict(car_number=c["number"], driver=f"{c['first']} {c['last']}", **{k: re.sub(rf"\bCar {car}\b", f"Car {c['number']}", d[k]) for k in ("fact", "title", "reason") if d.get(k)})
            files["/".join([*q[:2], slug, "copy-" + q[-1]])] = json.dumps(copy, ensure_ascii=False).encode()
    store(MAIN / "repos" / "DDocs", MADE / "repos" / "DDocs", files, keep)
    print("documents", len(files), "files changed")


def reasons():
    real, files = MAIN / "f1db", {}
    for d in sorted((real / "src" / "data" / "seasons" / "2025" / "races").iterdir()):
        place = d.name[3:]
        race, cars = ((d / n).read_text(encoding="utf-8") for n in ("race.yml", "race-results.yml"))
        to = f"src/data/seasons/2025/races/{d.name[:3]}{PLACES.get(place, place)}"
        if place == "emilia-romagna":  # cancelled: a race without a number of laps and without results
            files[f"{to}/race.yml"] = re.sub(r"(?m)^(laps|distance):.*\n", "", race).encode()
            continue
        blocks = re.split(r"(?m)^(?=- )", cars)
        for a, c in COPIES.items():
            old, name = next(n for n, x in NUMBER.items() if x == a), dict(ALB="alexander-albon", STR="lance-stroll")[a]
            blocks += [b.replace(f"driverNumber: {old}\n", f"driverNumber: {c['number']}\n").replace(name, c["id"]) for b in blocks if f"driverId: {name}\n" in b]
        files[f"{to}/race.yml"], files[f"{to}/race-results.yml"] = race.encode(), "".join(blocks).replace("kick-sauber", "audi").replace("gabriel-bortoleto", "new-neumann").encode()
    store(real, MADE / "f1db", files, {})
    print("reasons", len(files), "files")


def points():
    """The saved telemetry points of 2025 with the copied cars. The race on the new circuit has none, so the script has to make them from the raw files."""
    to = MADE / "data" / "points" / "2025"
    to.mkdir(parents=True)
    for f in sorted((MAIN / "points" / "2025").glob("*.npz")):
        if f.stem in ("sao-paulo-grand-prix", "emilia-romagna-grand-prix"):
            continue
        z = dict(np.load(f))
        z["driver"], z["team"] = (np.array([WORDS.get(x, x) for x in z[k].tolist()]) for k in ("driver", "team"))
        for a, c in COPIES.items():
            i = np.flatnonzero(z["driver"] == a)
            z |= dict(points=np.concatenate([z["points"], z["points"][i]]), driver=np.r_[z["driver"], np.full(len(i), c["drv"])],
                      team=np.r_[z["team"], np.full(len(i), c["team"])], lap=np.r_[z["lap"], z["lap"][i]])
        np.savez_compressed(to / f"{'barcelona-catalunya-grand-prix' if f.stem == 'spanish-grand-prix' else f.stem}.npz", **z)
    print("points", len(list(to.iterdir())), "races")


def make():
    if MADE.exists():
        sys.exit(f"{MADE} is there already")
    g.check_disk(1.5)
    timing()
    papers()
    reasons()
    points()
    for y in range(2018, 2025):  # the seasons before are read where they are
        (MADE / "repos" / str(y)).mkdir()
        (MADE / "repos" / str(y) / ".git").write_text(f"gitdir: {(MAIN / 'repos' / str(y) / '.git').as_posix()}\n", newline="\n")
    (MADE / "gitconfig").write_text(f'[url "{(MADE / "repos" / "2025").as_uri()}"]\n\tinsteadOf = https://github.com/TracingInsights/2025.git\n[safe]\n\tdirectory = *\n'
                                    '[url "file:///nowhere/"]\n\tinsteadOf = https://\n', newline="\n")


def published():
    """The results as Jolpica would send them, read by the script that asks for them."""
    R, sent = importlib.import_module("84_fetch_places"), []
    for e, r in json.loads((MAIN / "reference" / "results-2025.json").read_text(encoding="utf-8")).items():
        if e == "emilia-romagna-grand-prix":
            continue
        cars = r["cars"] + [x | dict(id=c["id"], code=c["drv"], number=c["number"], team=c["team"], place="22") for x in r["cars"] if (c := COPIES.get(x["code"]))]
        sent.append(dict(raceName=PUBLISHED.get(e, e.replace("-", " ").title()), round=r["round"], date=r["date"], Results=[
            dict(Driver=dict(driverId=x["id"], code=WORDS.get(x["code"], x["code"])), number=x["number"], Constructor=dict(name="Audi" if x["team"] in ("Sauber", "Kick Sauber") else x["team"]),
                 grid=x["grid"], positionText=x["place"], laps=x["laps"], status=x["status"]) for x in cars]))
    R.pages = lambda path: iter(sent)
    R.season(2025)


def networks():
    """The real step with one short training, one after the other."""
    K = importlib.import_module("43_fingerprint")
    trees, fit = K.lgb.LGBMClassifier, K.N.fit
    K.lgb.LGBMClassifier = lambda n_estimators, **k: trees(n_estimators=5, **k)
    K.N.fit = lambda model, groups, x, y, passes, *more: fit(model, groups, x, y, 1, *more)
    chosen = json.loads(K.CHOSEN.read_text(encoding="utf-8"))["chosen"]
    for n in K.NAMES[:2]:
        for s in K.SEEDS:
            K.kept((n, 2025, (2023, 2024), 1.0, s, [chosen[n]], "score"))


def script():
    """The test script, reading the made-up sources and nothing else."""
    L = importlib.import_module("140_locked_test")
    L.place = lambda main, year: MADE / "data"
    real, L.AGAIN = L.environment, tuple(f.stem for f in (MAIN / "points" / "2025").glob("*.npz"))
    L.environment = lambda main, year: real(main, year) | dict(F1_REPOS=str(MADE / "repos"), GIT_CONFIG_GLOBAL=str(MADE / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", https_proxy="http://127.0.0.1:9")
    steps = L.steps
    own = dict(results="results", networks="networks")
    L.steps = lambda year: [(n, ["143_made_up_season.py", own[n]] if n in own else c) for n, c in steps(year)]
    return L


def run():
    L = script()
    real = L.prepare

    def prepare(main, year):
        real(main, year)
        (MADE / "data" / "reference" / "results-2025.json").unlink(missing_ok=True) if not (MADE / "data" / "done" / "results").exists() else None

    prepare(MAIN, 2025)
    L.build(MAIN, 2025)
    result = L.score(MAIN, 2025)
    (MADE / "scores.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print("all steps and all scores went through:", len(result))


def check():
    """Run with the environment of the test, so that every table read here is the made-up one."""
    import pandas as pd

    from f1ri import chances as C
    from f1ri import f1db, forecast, places
    B = importlib.import_module("120_round2_part2")
    B.LAST, B.YEARS = 2025, (2025,)
    shared, y = g.DATA / "shared", 2025
    laps = pd.read_parquet(shared / "laps.parquet")
    race = laps[(laps.year == y) & (laps.session == "Race")]
    names, docs = set(race.event), pd.read_parquet(g.DATA / "tables" / "docs.parquet")
    docs = docs[(docs.year == y) & ~docs.event_slug.str.contains("test")]
    fia = {k.split("/")[1] for k in json.loads((g.DATA / "reference" / "fia.json").read_text(encoding="utf-8")) if k.startswith("2025/")}
    known = dict(documents={places.t.event_key(y, e) for e in docs.event_slug}, classifications={e for e in fia if "test" not in e},
                 results=set(json.loads((g.DATA / "reference" / "results-2025.json").read_text(encoding="utf-8"))), f1db={r["event"] for r in f1db.season(y)},
                 points={f.stem for f in (g.DATA / "points" / "2025").glob("*.npz")})
    moved, old = "spanish-grand-prix", "barcelona-catalunya-grand-prix"
    past = pd.read_parquet(shared / "wear_and_fuel.parquet")
    rows = pd.read_parquet(shared / "chain_pass.parquet")
    before, now = C.counted(rows[rows.year < y]), C.counted(rows[rows.year == y])
    some = now[now.event == old].head(200)
    rate = {e: C.usual_rate(before, some.assign(event=e)) for e in (moved, old, "no-such-grand-prix")}
    was = C.usual_rate(before, some.assign(event=moved, year=2024))
    _, cars = B.failures()
    cars = cars[cars.year == y]
    level, quali, _ = B.paces()
    scores = json.loads((MADE / "scores.json").read_text(encoding="utf-8"))
    pairs = B.pairs((y,))
    eleven = race.groupby("event").agg(cars=("drv", "nunique"), teams=("team", "nunique"))
    out = dict(
        what="A made-up season based on 2025. No figure of it says anything about Formula 1 or about how good a feature is",
        races=len(names), most_cars=int(eleven.cars.max()), races_with_22_cars=int((eleven.cars == 22).sum()), most_teams=int(eleven.teams.max()),
        names_that_do_not_meet={k: sorted(v - names) + sorted(names - v) for k, v in known.items()},
        known_as={e: places.known_as(y, e) for e in (moved, old, "monaco-grand-prix")},
        new_circuit_gets_no_old_figures=dict(tyres=forecast.known_before(past, y, moved) == forecast.known_before(past, y, "no-such-grand-prix"),
                                             passing=bool(np.allclose(rate[moved], rate["no-such-grand-prix"])),
                                             speeds=B.N.Circuits(B.read("season_circuits")).before(f"{y}-12-31", places.known_as(y, moved)) is None),
        old_circuit_keeps_its_figures=dict(tyres=forecast.known_before(past, y, old) != forecast.known_before(past, y, "no-such-grand-prix"), passing=bool(np.allclose(rate[old], was))),
        reasons=dict(cars=len(cars), not_found=int((~cars.found).sum()), new_team_starts=int((cars.team == "Eleventh Team").sum())),
        new_team=dict(races_with_a_pace=int((level[level.year == y].team == "Eleventh Team").sum()), qualifyings=int((quali[quali.year == y].team == "Eleventh Team").sum())),
        renamed_team_keeps_its_past=B.Y.SAME.get("Audi") == "Sauber" and "Audi" in set(race.team),
        new_pairs=[f"{r.a} {r.b}" for r in pairs.itertuples()],
        races_that_could_not_be_read={f.stem: f.read_text(encoding="utf-8").splitlines() for f in (g.DATA / "done").glob("*.left_out") if f.stat().st_size},
        scored={k: dict(cases=v["cases"], has_a_figure=v["ours"] is not None) | ({"counts": v["counts"]} if "counts" in v else {}) for k, v in scores.items()})
    (HERE.parent / "results" / "locked_made_up_season.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


def looked_at():
    L = script()
    sys.exit(subprocess.run([sys.executable, __file__, "look"], env=L.environment(MAIN, 2025), stdin=subprocess.DEVNULL).returncode)


if __name__ == "__main__":
    dict(make=make, run=run, results=published, networks=networks, check=looked_at, look=check)[sys.argv[1]]()
