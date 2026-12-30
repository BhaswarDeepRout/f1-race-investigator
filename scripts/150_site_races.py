"""Add races that only the website shows. No published score, setting or frozen file can change: everything runs on a copy of the project outside the repo.

    python scripts/150_site_races.py prepare [2026]     makes the copy: f1data/site/repo and f1data/site/data, for 2026 the same two in f1data/site/2026
    python scripts/150_site_races.py fetch 2026         the published lap charts, stops and points of that season, which the data checks and the season page need
    python scripts/150_site_races.py add 2025-british   from download to finished page data of one race, then the data checks. Saved before the next one begins
    python scripts/150_site_races.py share              the files that all races share: the list of races, drivers and teams, rain and seasons

Every season has a copy of its own. The one of 2026 begins with the tables of the locked test, which are only read, and its models learn from the seasons before 2026.

The list is configs/site/races.json. The scripts of the features leave the races of configs/replay_races.json out of their scores, so that list keeps its three races.
"""

import importlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = Path.home() / "f1data"
SITE = MAIN / "site"
DONE, YEAR = SITE / "done", 2025
REPO, WORK, BASE = SITE / "repo", SITE / "data", MAIN  # of the season that is worked on; BASE is where its tables come from
PUBLIC = ROOT / "web" / "public" / "data"
LINKED = ("points", "models", "pairs")  # only read, so a link is enough
COPIED = ("shared", "tables", "reference", "f1db", "circuits")
LAPS_THEN = 4  # the quickest laps of each driver in the other season: enough to find the best one that can be compared


def season(year):
    """Everything that follows is about this season."""
    global REPO, WORK, BASE, YEAR, ENV
    old = year <= 2025
    home = SITE if old else SITE / str(year)
    REPO, WORK, BASE, YEAR = home / "repo", home / "data", MAIN if old else home / "data", max(year, 2025)
    ENV = {**os.environ, "F1DATA": str(WORK), "F1_REPOS": str(MAIN / "repos"), "F1_LAST": str(YEAR), "PYTHONUTF8": "1", "TASKS": "4", "OPENBLAS_NUM_THREADS": "1"}


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(p, data):
    part = Path(f"{p}.part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    part.replace(p)


def battery():
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Battery).EstimatedChargeRemaining"], capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else 100


def prepare():
    inside = {**os.environ, "MSYS_NO_PATHCONV": "1"}
    for d in ("scripts", "src", "configs", "results"):
        shutil.copytree(ROOT / d, REPO / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    if YEAR > 2025:
        newer()
    shutil.copytree(ROOT / "web" / "src" / "lib", REPO / "web" / "src" / "lib", dirs_exist_ok=True)
    shutil.copytree(PUBLIC, REPO / "web" / "public" / "data", dirs_exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    for d in COPIED:
        shutil.copytree(MAIN / d, WORK / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "slow", "slow-first", "full", "trace-source", "traces", "looks"))
    if (tables := MAIN / "locked" / str(YEAR)).exists():  # on top of the older ones
        for d in ("shared", "tables", "reference", "f1db"):
            shutil.copytree(tables / d, WORK / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("slow"))
    for d in LINKED:
        if not (WORK / d).exists():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(WORK / d), str((tables if tables.exists() else MAIN) / d)], check=True, capture_output=True, env=inside)
    for d in ("races", "strategy", "shared/full", "shared/traces"):
        (WORK / d).mkdir(parents=True, exist_ok=True)


def newer():
    """What a season after 2025 needs, in the copy only. The files themselves are frozen or belong to the seasons that were scored."""
    teams = read(ROOT / "configs" / "teams.json")
    more = read(ROOT / "configs" / "site" / "teams-later.json")
    write(REPO / "configs" / "teams.json", teams | {k: v for k, v in more.items() if k.isdigit()} | dict(names=teams["names"] | more["names"]))
    last = REPO / "web" / "src" / "lib" / "last-names.json"
    write(last, read(last) | {c: n.partition(" ")[2] for c, n in more["names"].items()})  # a new driver's name, for the race report
    old, later = read(ROOT / "configs" / "official_standings.json"), read(ROOT / "configs" / "site" / "standings-later.json")
    write(REPO / "configs" / "official_standings.json", old | dict(seasons=old["seasons"] | later["seasons"]))
    for f, old, new in [
        ("src/f1ri/report.py", "(d.year <= 2025)", "(d.year <= g.LAST)"),
        # Without the new teams, their parts would go to the team before them in the document.
        ("src/f1ri/parts.py", 'TEAMS = {"red bull"', 'TEAMS = {"audi": "Audi", "cadillac": "Cadillac", "red bull"'),
        ("src/f1ri/parts.py", "if k in low]", "if k in low.replace('saudi', '')]"),
        ("src/f1ri/parts.py", 'or low.endswith("."):', 'or low.endswith(".") and low != "oracle red bull racing.":'),
        # The FIA's starting grids of the new season.
        ("scripts/82_chain_checks.py", "between(2020, 2025)", "between(2020, g.LAST)"),
        ("scripts/82_chain_checks.py", "extracted/202[0-5]/", "extracted/202[0-9]/"),
        # A circuit for which the source has no list of corners gets the ones that in_corners() found.
        ("src/f1ri/circuit.py", "    xy = np.column_stack([corners[\"X\"], corners[\"Y\"]]).astype(float) / 10\n",
         "    if not len(corners[\"X\"]):\n        import json\n\n        from . import gitstore as g\n        f = g.DATA / \"circuits\" / \"own-corners.json\"\n"
         "        return ([dict(c, off=0.0) for c in json.loads(f.read_text())] if f.exists() else []), []\n    xy = np.column_stack([corners[\"X\"], corners[\"Y\"]]).astype(float) / 10\n"),
    ]:
        s = (REPO / f).read_text(encoding="utf-8")
        if new in s:
            continue
        assert s.count(old) == 1, (f, old)
        (REPO / f).write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def fetch():
    """Published facts of a new season: the lap chart and the stops of every race, sprints, points, and F1DB's other lists. About 10 MB, kept to 0.8 seconds between two questions."""
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(REPO / "scripts"))
    os.environ |= {k: ENV[k] for k in ("F1DATA", "F1_REPOS", "F1_LAST")}
    P, S = importlib.import_module("84_fetch_places"), importlib.import_module("95_fetch_standings")
    ref, results = WORK / "reference", read(WORK / "reference" / f"results-{YEAR}.json")
    for e, r in results.items():
        f, code = ref / f"laps-{YEAR}-{e}.json", {x["id"]: x["code"] for x in r["cars"]}
        if not f.exists():
            rows = [(code[x["driverId"]], int(lap["number"]), x["time"], int(x["position"])) for q in P.pages(f"{YEAR}/{r['round']}/laps") for lap in q["Laps"] for x in lap["Timings"]]
            f.write_text(json.dumps(rows))
            print(e, len(rows), "laps", flush=True)
    f = ref / f"stops-{YEAR}.json"
    if not f.exists():
        write(f, {e: [[p["driverId"], int(p["lap"])] for q in P.pages(f"{YEAR}/{r['round']}/pitstops") for p in q["PitStops"]] for e, r in results.items()})
    for name, get in (("standings", S.standings), ("sprints", S.sprints)):
        if not (f := ref / f"{name}-{YEAR}.json").exists():
            write(f, get(YEAR))
    store, sha = MAIN / "f1db", read(ROOT / "configs" / "data.json")["f1db"]
    names = ("sprint-race-results.yml", "fastest-laps.yml", "pit-stops.yml", "driver-standings.yml", "constructor-standings.yml")
    listed = subprocess.run(["git", "-C", str(store), "ls-tree", "-r", "--name-only", sha, "--", f"src/data/seasons/{YEAR}/races"], capture_output=True, check=True, text=True).stdout.split()
    for p in listed:
        if Path(p).name in names and not (f := WORK / "f1db" / p).exists():
            f.write_bytes(subprocess.run(["git", "-C", str(store), "cat-file", "blob", f"{sha}:{p}"], capture_output=True, check=True).stdout)
    print("facts of", YEAR, "are here")


def tables():
    together((REPO / "scripts" / "150_site_races.py", "inside", "season"), (REPO / "scripts" / "92_declared_parts.py", "links"))


def in_season():
    """Tables of a new season that the scripts of the scores make for the older ones: lap times deleted by race control, and the parts that teams declared."""
    import pandas as pd

    from f1ri import gitstore as g
    from f1ri import limits as K
    from f1ri import text as t
    d = K.from_messages(pd.read_parquet(g.DATA / "tables" / "rcm.parquet"))
    d.assign(key=[t.event_key(y, e) for y, e in zip(d.year, d.event)]).to_parquet(g.DATA / "tables" / "deleted.parquet")
    print(d.groupby("year").size().to_dict())


def run(*args, env=None):
    began = time.time()
    p = subprocess.run([sys.executable, "-W", "ignore", *map(str, args)], cwd=REPO, env=env or ENV, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    if p.returncode:
        raise RuntimeError(f"{args[0]} stopped:\n{p.stdout[-1500:]}\n{p.stderr[-3000:]}")
    TIMES[" ".join(Path(str(a)).stem for a in args)] = round(time.time() - began, 1)
    return p.stdout


def facts(names):
    """The checks of the 18 features against facts of 2026, once all races are built and shared. The website's own files are read from here."""
    season(2026)
    newer()
    for f in ("151_facts_2026.py", "151_facts_2026.mjs"):
        shutil.copy2(ROOT / "scripts" / f, REPO / "scripts" / f)
    event = {r["id"]: r["event"] for r in read(ROOT / "configs" / "site" / "races.json")["races"]}
    shown = [dict(id=r["id"], year=YEAR, event=event[r["id"]], why="") for r in read(ROOT / "web" / "src" / "lib" / "races.json") if r["year"] == YEAR]
    assert shown, "share comes first"
    write(REPO / "configs" / "replay_races.json", shown)
    for r in shown:
        shutil.copy2(ROOT / "web" / "public" / "data" / "circuits" / f"{r['id']}.json", REPO / "web" / "public" / "data" / "circuits" / f"{r['id']}.json")
    print(run(REPO / "scripts" / "151_facts_2026.py", YEAR, *names, env=ENV | {"F1_PAGES": str(ROOT)}))
    if not names:
        shutil.copy2(WORK / "shared" / "facts-all.json", ROOT / "results" / "facts_2026.json")


ENV = {}
TIMES = {}
season(int(os.environ.get("F1_LAST", 2025)))


def add(race):
    """One race from download to page data. Each script is the one that made the pages of the first three races."""
    then = [dict(id=f"{race['then']}-{race['id'][5:]}", year=race["then"], event=race["event"], same_circuit_as=race["id"])] if race["then"] else []  # none for a new circuit
    write(REPO / "configs" / "replay_races.json", [dict(id=race["id"], year=race["year"], event=race["event"], why="")])
    write(REPO / "configs" / "check_races.json", dict(races=then))
    rules = read(ROOT / "configs" / "tyre_rules.json")
    write(REPO / "configs" / "tyre_rules.json", rules | dict(races=rules["races"] | {race["id"]: race["tyres"]}))
    s, here = REPO / "scripts", REPO / "scripts" / "150_site_races.py"
    steps = [((s / "20_fetch_races.py",),), ((here, "inside", "then"),), ((here, "inside", "circuits"),), ((s / "33_race_traces.py",),), ((s / "25_replay_data.py",),),
             ((here, "inside", "full"), (s / "54_pit_lane.py", "app")), ((here, "inside", "strategy"),),
             ((s / "52_feature_data.py",), (s / "56_tyres.py", "app"), (s / "94_season_data.py",)), ((s / "66_incident_data.py", "links"),),
             ((s / "66_incident_data.py",), (s / "72_driver_data.py",), (s / "83_chain_data.py",)), ((s / "26_home_examples.py",),),
             ((s / "100_round_data.py", "drivercar", "rain", "report"),)]
    mark, last = WORK / f"step-{race['id']}.txt", WORK / "last-race.txt"  # after a power cut the race goes on where it stopped
    if mark.exists() and (not last.exists() or last.read_text() != race["id"]):
        mark.unlink()  # another race was built since then, and the races share some files: begin again
    last.write_text(race["id"])
    for n in range(int(mark.read_text()) if mark.exists() else 0, len(steps)):
        together(*steps[n])
        mark.write_text(str(n + 1))


def together(*jobs):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda j: run(*j), jobs))


def keep(race):
    """Copy what the site needs, and take the large working files of the race away."""
    made, folder = REPO / "web" / "public" / "data", DONE / race["id"]
    folder.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in (made / "races").glob(f"{race['id']}*.json")]
    for n in names:
        shutil.copy2(made / "races" / n, folder / n)
    shutil.copy2(made / "circuits" / f"{race['id']}.json", folder / "circuit.json")
    shutil.copy2(made / "ghosts" / f"{race['id']}.json", folder / "ghost.json")
    shutil.copy2(REPO / "results" / "replay_checks.json", folder / "replay_checks.json")
    shutil.copy2(REPO / "results" / "circuits.json", folder / "circuits_check.json")
    film = read(folder / f"{race['id']}.json")
    film["why"] = what_happened(film, read(folder / f"{race['id']}-report.json")["record"]["slowed"])
    (folder / f"{race['id']}.json").write_text(json.dumps(film, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    write(folder / "home.json", read(made / "home" / f"{race['id']}.json") | dict(why=film["why"]))
    write(folder / "rain-here.json", read(made / "rain.json")["app"][race["id"]])
    return len(names)


WORDS = ("no", "a", "two", "three", "four", "five", "six")


def what_happened(film, slowed):
    """One short line for the home page, from the tyres and the flags of the race."""
    kinds = {k for d in film["drivers"] for k in d["laps"]["tyre"]}
    n = {k: sum(x["kind"] == k for x in slowed) for k in ("red flag", "safety car", "virtual safety car")}
    said = ["rain"] if kinds & {"I", "W"} else []
    said += [f"{WORDS[v] if v < len(WORDS) else v} {k}{'s' if v > 1 else ''}" for k, v in n.items() if v]
    line = " and ".join([", ".join(said[:-1]), said[-1]] if len(said) > 1 else said) or "a race without a safety car"
    return line[0].upper() + line[1:]


def check(race):
    """The first three data checks of DECISIONS.md, 2026-12-29. The fourth, the pages, is web/tools/check-races.mjs."""
    import numpy as np
    import pandas as pd
    sys.path.insert(0, str(ROOT / "src"))
    from f1ri import replay as R
    from f1ri import text as t
    folder, i, key = DONE / race["id"], race["id"], t.event_key(race["year"], race["event"])
    film, c = read(folder / f"{i}.json"), read(folder / "replay_checks.json")[i]
    chart = pd.DataFrame(read(BASE / "reference" / f"laps-{race['year']}-{key}.json"), columns=["drv", "lap", "time", "pos"])
    done = {d["code"]: R.unpack(d["start"], d["moves"], film["length"]) for d in film["drivers"]}
    ends = {d["code"]: d["laps"]["end"] for d in film["drivers"]}
    result = read(BASE / "reference" / f"results-{race['year']}.json")[key]["cars"]
    flag = [x["code"] for x in result if x["status"] == "Finished" or "Lap" in x["status"]]
    last = chart.sort_values("lap").groupby("drv").tail(1).set_index("drv")
    road = sorted((d for d in flag if d in done), key=lambda d: (-int(last.lap[d]), np.searchsorted(done[d], int(last.lap[d]) - 1e-3), ends[d][-1]))
    published = sorted(road, key=lambda d: (-int(last.lap[d]), last.pos[d]))
    inc = pd.read_parquet(BASE / "tables" / "incidents.parquet")
    inc = inc[(inc.year == race["year"]) & (inc.event.map(lambda e: t.event_key(race["year"], e)) == key) & (inc.session == "Race") & (inc.outcome != "none")]
    numbers = {x["code"]: int(x["number"]) for x in result}
    fined = {d for d, n in numbers.items() if any(n in {int(v) for v in q} for q in inc.cars)} | {x["code"] for x in result if x["status"] == "Disqualified"}
    odd = [[a, b] for k, a in enumerate(flag) for b in flag[k + 1:] if a in road and b in road and road.index(a) > road.index(b) and not {a, b} & fined]
    line = next(x for x in read(folder / "circuits_check.json") if x["id"] == i)
    m, laps = np.load(WORK / "shared" / "traces" / f"{i}.npz")["missing"], c["laps"]
    v = dict(flag_order_as_published=road == published, at_the_flag=len(road), places_wrong_percent=round(100 * c["published_positions"]["wrong"] / c["published_positions"]["positions"], 2),
             swapped_without_a_penalty=odd, outline_difference_percent=line["difference_%"], worst_corner_m=line["worst_corner_m"], corners=line["corners"], corners_left_out=line["corners_left_out"],
             middle_lap_missing_percent=round(100 * float(np.median(m)), 1), laps_over_10_percent=round(100 * float((m > R.LIMIT).mean()), 1),
             laps_with_telemetry_percent=round(100 * (1 - c["laps_without_telemetry"] / laps), 1))
    v["laps_without_tyre_percent"] = without_tyre(race)
    v["passed"] = dict(flag=v["flag_order_as_published"] and v["places_wrong_percent"] <= 0.5 and not odd,
                       outline=abs(v["outline_difference_percent"]) <= 2 and v["worst_corner_m"] <= 10 and not v["corners_left_out"],
                       readings=v["middle_lap_missing_percent"] <= 5 and v["laps_over_10_percent"] <= 25 and v["laps_with_telemetry_percent"] >= 98 and v["laps_without_tyre_percent"] <= 25)
    write(folder / "checks.json", v)
    return v


def outline(points, w=260, h=112, pad=8, most=150):
    """The small picture of a circuit in the race picker, as an SVG path."""
    import numpy as np
    p = np.array(points, float).reshape(-1, 2)
    p = p[np.linspace(0, len(p) - 1, min(most, len(p))).round().astype(int)]
    lo, hi = p.min(0), p.max(0)
    s = min((w - 2 * pad) / (hi[0] - lo[0]), (h - 2 * pad) / (hi[1] - lo[1]))
    q = np.round(np.array([w / 2, h / 2]) + (p - (lo + hi) / 2) * s * [1, -1]).astype(int)
    return "M" + "L".join(f"{x} {y}" for x, y in q) + "Z"


def nothing_for(i):
    """The pages that rightly have nothing to show for a race, read from the files of the pages."""
    f = lambda name: read(PUBLIC / "races" / f"{i}-{name}.json")  # noqa: E731
    return [k for k, none in dict({"driver-or-car": not any(d["driver"] and d["car"] for d in f("drivercar")["drivers"])}, fit=not f("fit")["teams"], forecast=not f("forecast")["dry"],
                                  following=not any(t.get("close") for t in f("following")["teams"].values()), setup=not f("setup")["teams"], safety=not f("safety")["periods"],
                                  **{"what-if": f("strategy")["mixed"], "strategist": f("strategy")["mixed"]}).items() if none]


def held(i):
    """How often the band of the forecast page held the real later laps in this race, as in 56_tyres.py."""
    f = read(PUBLIC / "races" / f"{i}-forecast.json")
    if not f["dry"]:
        return None
    hit = [lo <= f["times"][c][str(int(n) + k + 1)] - m["last"] - v <= hi for c, laps in f["made"].items() for n, m in laps.items()
           for k, (v, (lo, hi)) in enumerate(zip(m["change"], f["range"])) if str(int(n) + k + 1) in f["times"][c]]
    return round(sum(hit) / len(hit), 2)


WHY = dict(flag="its timing data does not fit the published order",
           outline="its outline does not fit the official length", readings="too many of its readings are missing", pages="some of its pages could not be filled")


def without_tyre(race):
    """Percent of the laps for which the source has no kind of tyre."""
    import pandas as pd
    sys.path.insert(0, str(ROOT / "src"))
    from f1ri import text as t
    which = [("year", "==", race["year"]), ("event", "==", t.event_key(race["year"], race["event"])), ("session", "==", "Race")]
    q = pd.read_parquet(BASE / "shared" / "laps.parquet", columns=["compound"], filters=which)
    return round(100 * float(q.compound.isna().mean()), 1)


def from_the_pit_lane(film, race):
    """Cars that stand more than eight metres ahead of the middle of the cars with a better place on the official grid.
    The distance between the places differs, and at some circuits the pit exit is close to the grid."""
    sys.path.insert(0, str(ROOT / "src"))
    from f1ri.text import event_key
    grid = {c["code"]: int(c["grid"]) for c in read(BASE / "reference" / f"results-{race['year']}.json")[event_key(race["year"], race["event"])]["cars"]}
    at = {d["code"]: d["start"] * film["unit"] for d in film["drivers"] if grid.get(d["code"])}
    better = {c: [at[x] for x in at if grid[x] < grid[c]] for c in at}
    return [c for c in at if better[c] and at[c] - statistics.median(better[c]) > 8]


def share():
    """What all races share. The first three races keep their files; the others come from f1data/site/done, if they passed their data checks."""
    listed = read(ROOT / "configs" / "site" / "races.json")["races"]
    old = {r["id"] for r in read(ROOT / "configs" / "replay_races.json")}
    homes, rain, checks = {}, read(PUBLIC / "rain.json"), {}
    for r in listed:
        season(r["year"])
        i, folder = r["id"], DONE / r["id"]
        if i in old:
            homes[i] = read(PUBLIC / "home" / f"{i}.json")
            continue
        gone = without_tyre(r)
        if not (folder / "checks.json").exists() and gone <= 25:
            continue  # not built yet
        checks[i] = read(folder / "checks.json") if gone <= 25 else dict(laps_without_tyre_percent=gone, passed=dict(readings=False))
        if not all(checks[i]["passed"].values()):
            print("left out:", i, checks[i])
            continue
        for f in folder.glob(f"{i}*.json"):
            # The encoded speeds can hold the letters of a user folder by chance. JSON may write the first of them in another way.
            word = Path.home().name.encode()
            (PUBLIC / "races" / f.name).write_bytes(f.read_bytes().replace(word, b"\\u%04x" % word[0] + word[1:]))
        film, cars = read(folder / f"{i}.json"), read(folder / f"{i}-reliability.json")["cars"]
        ends, homes[i] = {c["drv"]: c["end"] for c in cars}, read(folder / "home.json")
        if also := {c["drv"]: c["team"] for c in cars if c["drv"] not in homes[i]["teams"]}:  # no full lap, but an incident may be about them
            homes[i]["also"] = film["also"] = also
        # A car that never left the garage has no file in the source, but the results name it.
        film["did_not_start"] += sorted(c for c, end in ends.items() if end == "did not start" and c not in film["did_not_start"])
        film["pit_lane"] = from_the_pit_lane(film, r)
        small(PUBLIC / "races" / f"{i}.json", film)
        if out := [c for c in film["did_not_start"] if ends.get(c, "did not start") != "did not start"]:  # without a full lap, but they did start
            small(PUBLIC / "races" / f"{i}.json", film | dict(did_not_start=[c for c in film["did_not_start"] if c not in out], out_on_lap_1=out))
        shutil.copy2(folder / "circuit.json", PUBLIC / "circuits" / f"{i}.json")
        shutil.copy2(folder / "ghost.json", PUBLIC / "ghosts" / f"{i}.json")
        rain["app"][i] = read(folder / "rain-here.json")
        small(PUBLIC / "home" / f"{i}.json", homes[i])
    shown, slowed = [r for r in listed if r["id"] in homes], {tuple(x) for x in read(ROOT / "configs" / "site" / "unusual.json")["slowed"]}
    index, untimed = [], without_qualifying({r["year"] for r in shown})
    for r in shown:
        i = r["id"]
        tyres = {k for d in read(PUBLIC / "races" / f"{i}.json")["drivers"] for k in d["laps"]["tyre"]}
        index.append({"id": i, "name": f"{r['place']} {r['year']}", "place": r["place"], "event": r["event"], "year": r["year"], "round": r["round"], "date": r["date"], "words": r["words"],
                      "empty": nothing_for(i),
                      **{k: r[k] for k in ("circuit", "land") if k in r}, **({"own": True} if read(PUBLIC / "circuits" / f"{i}.json").get("own") else {}),
                      **({"untimed": True} if r["year"] in untimed else {}),
                      **({"wet": True} if tyres & {"I", "W"} else {}), **({"slowed": True} if (r["year"], i[5:]) in slowed else {})})
    write(ROOT / "web" / "src" / "lib" / "races.json", index)
    write(ROOT / "web" / "src" / "lib" / "left-out.json", [
        {k: r[k] for k in ("id", "place", "event", "year", "round", "words")} | dict(why=" and ".join(WHY[k] for k, ok in checks[r["id"]]["passed"].items() if not ok))
        for r in listed if r["id"] in checks and r["id"] not in homes])
    small(PUBLIC / "rosters.json", [dict(id=i, year=h["year"], teams=h["teams"]) for i, h in homes.items()])
    small(PUBLIC / "outlines.json", {i: outline(read(PUBLIC / "circuits" / f"{i}.json")["points"]) for i in homes})
    small(PUBLIC / "rain.json", rain)
    new = [r["id"] for r in shown if r["id"] not in old]
    out = subprocess.run(["node", "tools/site-races.mjs", *new], cwd=ROOT / "web", capture_output=True, text=True, encoding="utf-8", check=True).stdout
    write(ROOT / "web" / "src" / "lib" / "simulated-more.json", {i: v | dict(within_range=held(i)) for i, v in json.loads(out).items()})
    path = ROOT / "results" / "site_races.json"
    write(path, dict(note="Data checks of the races that only the website shows. The limits are in DECISIONS.md, 2026-12-29. No published score uses this file.", races=checks))
    calendar({r["id"] for r in shown})
    season(max(r["year"] for r in shown))  # its tables hold the older seasons too
    # The season page links to every circuit in the app, and every driver needs a name, a number and a helmet. The names of new drivers come from the second one, so the first runs again.
    for f in ("96_season_points.py", "27_grid.py", "96_season_points.py"):
        subprocess.run([sys.executable, str(ROOT / "scripts" / f)], cwd=ROOT, env=ENV | ({} if YEAR > 2025 else {"F1DATA": str(MAIN)}), stdin=subprocess.DEVNULL, capture_output=True, check=True)
    # The slowed races of a season after 2025 count in its figures, as in the locked test, so the pages of that season name them. Monaco 2025 has a text of its own.
    days = {y: read(PUBLIC / "seasons" / f"{y}.json")["races"] for y in {r["year"] for r in index} if y > 2025}
    for r in index:
        if odd := [[d["name"], d["round"]] for d in days.get(r["year"], []) if (r["year"], d["event"].replace("-grand-prix", "")) in slowed]:
            r["odd"] = odd
    write(ROOT / "web" / "src" / "lib" / "races.json", index)
    print(len(shown), "races:", ", ".join(r["id"] for r in shown))


def without_qualifying(years):
    """Seasons for which the source has no table of official qualifying times."""
    import pandas as pd
    season(max(years))
    return set(years) - set(pd.read_parquet(BASE / "shared" / "season_qualifying.parquet", columns=["year"]).year)


def calendar(shown):
    """The circuits of the home page: from the last season raced so far if its outline passes the check and has as many corners, else the ones of configs/calendar.json."""
    from f1ri.text import event_key
    c, now = read(ROOT / "configs" / "calendar.json"), SITE / "2026" / "calendar"
    for r in c["races"]:
        y, e = r.pop("outline_year"), r.pop("outline_event")
        r["circuit"] = f"{y}-{event_key(y, e).replace('-grand-prix', '')}" if y else None
        key = event_key(y, e) if y else f"{event_key(2026, r['name'])} on a new circuit"
        had = len(read(PUBLIC / "circuits" / f"{r['circuit']}.json")["corners"]) if y else 0
        if new := next((x for x in read(now / "circuits.json").values() if x["known_as"] == key and x["ok"] and x["corners"] >= had), None):
            r["circuit"] = new["id"]
            if new["id"] not in shown:
                shutil.copy2(now / f"{new['id']}.json", PUBLIC / "circuits" / f"{new['id']}.json")
    c["note"] = "Outlines come from the latest race held on that circuit whose data passes the outline check, up to the season of 2026."
    path, keep_ = ROOT / "results" / "site_races.json", ("official_m", "off_percent", "worst_corner_m", "corners", "corners_left_out", "ok", "why")
    write(path, read(path) | dict(circuits={i: {k: x[k] for k in keep_ if k in x} for i, x in read(now / "circuits.json").items()}))  # the outline check of every circuit of 2026
    (PUBLIC / "calendar.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def small(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")


def unusual():
    """The caution of DECISIONS.md, 2026-12-29: races in which far more laps than usual of that season were slow on a clear, dry track."""
    import pandas as pd

    def of(year, folder):
        d = pd.read_parquet(folder / "shared" / "laps.parquet", filters=[("year", "==", year)])
        d = d[d.session == "Race"]  # a sprint is another race
        wet = set(d[d.compound.isin(["INTERMEDIATE", "WET"])].event)
        d = d[d.time.notna() & (d.lap > 1) & ~d.in_lap & ~d.out_lap & (d.flag == "clear") & d.compound.isin(["SOFT", "MEDIUM", "HARD"])]
        share = (d.time > 1.03 * d.groupby(["event", "drv"]).time.transform("median")).groupby(d.event).mean()
        dry = share[~share.index.isin(wet)].sort_values(ascending=False)
        middle = float(dry.median())
        found = [[year, e.replace("-grand-prix", "")] for e in dry.index if dry[e] >= 0.05 and dry[e] > 3 * middle]
        return found, dict(middle_share=round(middle, 4), shares={e.replace("-grand-prix", ""): round(float(v), 4) for e, v in dry.items()}, rain=sorted(e.replace("-grand-prix", "") for e in wet))

    (one, first), (two, second) = of(2025, MAIN), of(2026, SITE / "2026" / "data")
    write(ROOT / "configs" / "site" / "unusual.json", dict(why="Races with a caution, because far more laps than usual were slow on a clear, dry track. "
          "The rule is in DECISIONS.md, 2026-12-29. Made by scripts/150_site_races.py unusual.", slowed=one + two, **first, **{"2026": second}))
    print(json.dumps(read(ROOT / "configs" / "site" / "unusual.json"), indent=1))


# --- The parts that run inside the copy ---

def inside(step):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    globals()[f"in_{step}"]()


def in_then():
    """The quickest laps of the same circuit in the other season, for the ghost lap. Only these laps are loaded, not the whole race."""
    import numpy as np
    import pandas as pd

    from f1ri import gitstore as g
    from f1ri import laps as L
    from f1ri import telemetry as tel
    F = importlib.import_module("20_fetch_races")
    r = next(iter(L.races("check_races")), None)
    if not r or (WORK / "races" / f"{r['id']}.parquet").exists():
        return
    laps = L.of_race(pd.read_parquet(g.DATA / "shared" / "laps.parquet"), r)
    laps = laps[laps.finished & laps.time.notna() & (laps.lap > 1)].sort_values("time")
    top, clean = laps.groupby("drv").head(LAPS_THEN), laps[laps.clean].groupby("drv").head(LAPS_THEN)
    y, tree, parts = str(r["year"]), g.tree(str(r["year"])), []
    want = {p: tree[p] for d in (top, clean) for q in d.itertuples() if (p := f"{r['event']}/Race/{q.drv}/{int(q.lap)}_tel.json") in tree}
    g.fetch(y, list(want.values()))
    for p, body in g.read_many(y, want):
        d = json.loads(body)
        d = d.get("tel", d)
        _, _, drv, name = p.split("/")
        f = {k: tel.num(d[k]).astype(np.float32) if k in d else np.full(len(d["time"]), np.nan, np.float32) for k in F.FIELDS}
        parts.append(pd.DataFrame(dict(drv=drv, lap=int(name.split("_")[0]), t=tel.num(d["time"]), dist=tel.num(d["distance"]).astype(np.float32), **f)))
    pd.concat(parts, ignore_index=True).sort_values(["drv", "lap", "t"]).to_parquet(WORK / "races" / f"{r['id']}.parquet")
    print(len(want), "laps of", r["id"])


def in_corners(r=None):
    """Corners of our own for a circuit without a list in the source: every place where the middle of the quickest laps is slowest between two faster parts.
    They get letters, so that nobody takes them for the turn numbers in the messages of race control."""
    from f1ri import gitstore as g
    from f1ri import laps as L
    from f1ri import telemetry as tel
    r, f = r or L.races("replay_races")[0], WORK / "circuits" / "own-corners.json"
    f.unlink(missing_ok=True)
    y, p = str(r["year"]), f"{r['event']}/Race/corners.json"
    g.fetch(y, [g.tree(y)[p]])
    if tel.read_json(y, g.tree(y), [p])[p]["X"]:
        return
    import numpy as np

    from f1ri import text as t
    from f1ri import windows as W
    z = np.load(WORK / "points" / y / f"{t.event_key(r['year'], r['event'])}.npz")
    v = np.nanmedian(W.unpack(z["points"])[:, :, 0], axis=0)
    at = slowest(v)
    write(f, [dict(name=chr(65 + k), at=round((i + 0.5) / len(v), 4)) for k, i in enumerate(at)])
    print(len(at), "corners of our own:", [(chr(65 + k), round(float(v[i]))) for k, i in enumerate(at)])


def slowest(v, drop=10):
    """Places where the speed is at its lowest, with at least `drop` km/h more on both sides before a slower place comes. The lap is a circle."""
    n, out = len(v), []
    for i in range(n):
        if v[i] > min(v[i - 1], v[(i + 1) % n]) or v[i] == v[i - 1]:
            continue
        for step in (1, -1):
            k = next((k for k in range(1, n) if v[(i + step * k) % n] < v[i] or v[(i + step * k) % n] >= v[i] + drop), 0)
            if v[(i + step * k) % n] < v[i] + drop:
                break
        else:
            out.append(i)
    return out


def in_circuits():
    import pandas as pd

    from f1ri import laps as L
    from f1ri import text as t
    in_corners()
    C = importlib.import_module("24_circuits")
    rows = pd.DataFrame([C.build((r["year"], r["event"])) for r in L.races("replay_races") + L.races("check_races")])
    for r in L.races("replay_races"):
        f = REPO / "web" / "public" / "data" / "circuits" / f"{r['id']}.json"
        if (d := read(f))["corners"] and d["corners"][0]["name"] == "A":
            small(f, own(d, r["year"], t.event_key(r["year"], r["event"])))
    rows["difference_%"] = (100 * (rows.outline_m / rows.official_m - 1)).round(2)
    rows.to_json(REPO / "results" / "circuits.json", orient="records", indent=1)
    print(rows.to_string())


def own(d, year, key):
    """A circuit with letters for corners says so, with the number of turns that F1DB gives."""
    import re
    for f in (WORK / "f1db" / "src" / "data" / "seasons" / str(year) / "races").glob("*/race.yml"):
        q = dict(re.findall(r"^(\w+): (.+)$", f.read_text(encoding="utf-8"), re.M))
        if q["grandPrixId"] == {"spanish-grand-prix": "spain"}.get(key, key.replace("-grand-prix", "")):
            return d | dict(own=True, turns=int(q["turns"]))
    raise RuntimeError(key)


def in_calendar():
    """Every circuit of the season, for the home page and the season page: a few laps of each race."""
    from f1ri import gitstore as g
    from f1ri import text as t
    from f1ri.places import known_as, races
    C, out, to = importlib.import_module("24_circuits"), {}, SITE / str(g.LAST) / "calendar"
    to.mkdir(exist_ok=True)
    names = sorted({p.split("/")[0] for p in g.tree(str(g.LAST)) if p.endswith("/Race/corners.json")})
    for e in names:
        key, i = t.event_key(g.LAST, e), C.name_of(g.LAST, t.event_key(g.LAST, e))
        in_corners(dict(year=g.LAST, event=e))
        try:
            x = C.build((g.LAST, e))
        except IndexError:  # no lap has car positions, so there is nothing to draw
            out[i] = dict(id=i, known_as=known_as(g.LAST, key), ok=False, corners=0, why="no car positions in the source")
            print(i, out[i], flush=True)
            continue
        f = REPO / "web" / "public" / "data" / "circuits" / f"{i}.json"
        off = 100 * (x["outline_m"] / x["official_m"] - 1)
        d = read(f)
        if d["corners"] and d["corners"][0]["name"] == "A":
            small(f, own(d, g.LAST, key))
        shutil.copy2(f, to / f.name)
        day = races()
        out[i] = x | dict(known_as=known_as(g.LAST, key), off_percent=round(off, 2), ok=abs(off) <= 2 and x["worst_corner_m"] <= 10 and not x["corners_left_out"],
                          at=day[(day.year == g.LAST) & (day.name == key)].circuit_name.iloc[0])
        print(i, out[i], flush=True)
    write(to / "circuits.json", out)


def in_full():
    F = importlib.import_module("60_full_points")
    from f1ri import laps as L
    for r in L.races("replay_races"):
        print("{}: {} of {} laps, {} missing, {} corners, {} m".format(*F.build(r["id"])))


def in_strategy():
    """As in 55_strategy_data.py, for one race. What the earlier races say is worked out once and kept."""
    import pickle
    from concurrent.futures import ProcessPoolExecutor

    from f1ri import gitstore as g
    from f1ri import laps as L
    from f1ri import text as t
    S = importlib.import_module("55_strategy_data")
    laps, stops, normal = S.load()
    by, tyre, good = ({k: d for k, d in x.groupby(["year", "event"])} for x in (laps, stops[stops.kind == "stop"], normal))
    empty, seen = stops.iloc[:0], WORK / "strategy" / "past.pkl"
    if not seen.exists():
        with ProcessPoolExecutor(g.WORKERS) as ex:
            past = [r for r in ex.map(S.look_back, [(k, d, good.get(k, tyre.get(k, empty))) for k, d in by.items()]) if r]
        seen.write_bytes(pickle.dumps(past))
    past, rules = pickle.loads(seen.read_bytes()), read(REPO / "configs" / "tyre_rules.json")["races"]
    for r in L.races("replay_races"):
        k = (r["year"], t.event_key(r["year"], r["event"]))
        print(S.build((k, r["id"], by[k], stops[(stops.year == k[0]) & (stops.event == k[1])], good.get(k, normal.iloc[:0]), S.usual_before(past, *k), rules[r["id"]])))


if __name__ == "__main__":
    todo, *rest = sys.argv[1:]
    listed = {r["id"]: r for r in read(ROOT / "configs" / "site" / "races.json")["races"]}
    if todo in ("prepare", "fetch") and rest:
        season(int(rest[0]))
    if todo == "inside":
        inside(rest[0])
    elif todo == "prepare":
        prepare()
    elif todo == "fetch":
        tables()
        fetch()
    elif todo == "calendar":
        season(2026)
        run(REPO / "scripts" / "150_site_races.py", "inside", "calendar")
    elif todo == "facts":
        facts(rest)
    elif todo == "share":
        share()
    elif todo == "unusual":
        unusual()
    elif todo == "add":
        for name in rest:
            season(listed[name]["year"])
            if YEAR > 2025:
                newer()
            if battery() <= 22:
                sys.exit("battery at 22% or less: stopped before the next race")
            if shutil.disk_usage(MAIN).free / 2**30 < 12.3:
                sys.exit("less than 12.3 GB free: stopped before the next race")
            began = time.time()
            TIMES.clear()
            try:
                add(listed[name])
            except RuntimeError as e:  # the next race does not wait for this one
                print(name, 'STOPPED', str(e)[-1500:], flush=True)
                continue
            print(name, keep(listed[name]), "files,", round(time.time() - began), "s", TIMES, flush=True)
            print(json.dumps(check(listed[name]), ensure_ascii=False), flush=True)
            for f in (*([] if YEAR > 2025 else [WORK / "races" / f"{name}.parquet"]), WORK / "shared" / "full" / f"{name}.npz"):  # the largest working files; the download itself stays
                f.unlink(missing_ok=True)
