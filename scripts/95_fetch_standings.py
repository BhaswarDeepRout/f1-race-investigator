"""What the season what-if needs, and the official standings it is checked against.

    f1db/                              F1DB (CC BY 4.0): places, laps and fastest laps of every race and sprint, 2018 to 2025, at one pinned commit. The only input
    reference/sprints-<year>.json      Jolpica: places and laps of every sprint, 2021 to 2025, to check the input against
    reference/standings-<year>.json    Jolpica: the published final standings of drivers and constructors, for the check only
    reference/stops-<year>.json        Jolpica: the published pit stops of every race, to check the race report against
    reference/points-documents.json    FIA: the championship points document after the last race, for the check only

All of it stays outside the repo.
"""

import importlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import gitstore as g
from f1ri import text as t

get, REF = importlib.import_module("22_fetch_references").get, g.DATA / "reference"


def save(name, data):
    """Complete or not at all."""
    part = REF / f"{name}.part"
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    part.replace(REF / name)


def sprints(y):
    out, offset, total = {}, 0, 1
    while offset < total:
        d = get(f"https://api.jolpi.ca/ergast/f1/{y}/sprint.json?limit=100&offset={offset}")["MRData"]
        total, offset = int(d["total"]), offset + 100
        for r in d["RaceTable"]["Races"]:
            cars = out.setdefault(t.event_key(y, r["raceName"]), dict(round=int(r["round"]), cars=[]))["cars"]
            cars += [dict(id=c["Driver"]["driverId"], code=c["Driver"]["code"], team=c["Constructor"]["name"], place=c["positionText"], laps=c["laps"], status=c["status"]) for c in r["SprintResults"]]
        time.sleep(0.3)
    return out


def f1db():
    """Only the files that are needed, and nothing of 2026."""
    path, sha = g.DATA / "f1db", g.CONFIG["f1db"]
    if (path / "src").exists():
        return
    git = lambda *a, **k: subprocess.run(["git", "-C", str(path), *a], check=True, **k)  # noqa: E731
    path.mkdir(exist_ok=True)
    git("init", "-q")
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "https://github.com/f1db/f1db.git", sha)
    git("config", "remote.origin.url", "https://github.com/f1db/f1db.git")
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    files = ("race.yml", "race-results.yml", "sprint-race-results.yml", "fastest-laps.yml", "driver-standings.yml", "constructor-standings.yml")
    want = [f"/src/data/seasons/{y}/races/*/{f}" for y in range(2018, 2026) for f in files]
    git("sparse-checkout", "set", "--no-cone", "--stdin", input="\n".join(["/LICENSE", *want]).encode())
    git("checkout", "-q", sha)


def standings(y):
    d, c = (get(f"https://api.jolpi.ca/ergast/f1/{y}/{k}standings.json?limit=100")["MRData"]["StandingsTable"]["StandingsLists"][0] for k in ("driver", "constructor"))
    return dict(round=int(d["round"]),
                drivers=[dict(id=r["Driver"]["driverId"], code=r["Driver"]["code"], place=r.get("position"), points=float(r["points"]), wins=int(r["wins"])) for r in d["DriverStandings"]],
                teams=[dict(team=r["Constructor"]["name"], place=r.get("position"), points=float(r["points"]), wins=int(r["wins"])) for r in c["ConstructorStandings"]])


def stops(y):
    """The laps of every pit stop, by race and Jolpica's driver name."""
    out = {}
    for event, r in json.loads((REF / f"results-{y}.json").read_text(encoding="utf-8")).items():
        d = get(f"https://api.jolpi.ca/ergast/f1/{y}/{r['round']}/pitstops.json?limit=100")["MRData"]["RaceTable"]["Races"]
        out[event] = [[p["driverId"], int(p["lap"])] for p in (d[0]["PitStops"] if d else [])]
    return out


def documents():
    """The rows of both tables: place, name and total."""
    tree, out = g.tree("DDocs"), {}
    want = {p: b for y in range(2018, 2026) for p, b in tree.items() if re.match(rf"extracted/{y}/abu-dhabi-grand-prix/.*championship.points\.md$", p)}
    g.fetch("DDocs", list(want.values()))
    for p, body in g.read_many("DDocs", want):
        rows = [re.match(r"\| *(\d+|NC|-)? *\| *([^|]+?) *\| *([\d.]+) *\|", x) for x in body.decode("utf-8").splitlines()]
        out[p.split("/")[1]] = [dict(place=m[1], name=m[2], points=float(m[3])) for m in rows if m]
    return out


if __name__ == "__main__":
    f1db()
    for y in range(2018, 2026):
        for name, f in (("standings", standings), ("stops", stops), *([("sprints", sprints)] if y >= 2021 else [])):
            if not (REF / f"{name}-{y}.json").exists():
                save(f"{name}-{y}.json", f(y))
    if not (REF / "points-documents.json").exists():
        save("points-documents.json", documents())
    print({y: len(v) for y, v in json.loads((REF / "points-documents.json").read_text(encoding="utf-8")).items()})
    print({y: {k: len(v["cars"]) for k, v in json.loads((REF / f"sprints-{y}.json").read_text(encoding="utf-8")).items()} for y in range(2021, 2026)})
