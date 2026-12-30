"""The files behind the season what-if: web/public/data/seasons/<year>.json, places and fastest laps of every race and sprint. No points: the page works them out. Source: F1DB (CC BY 4.0).

Also writes configs/official_standings.json, the totals of the FIA's championship points documents, for the check only.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import f1db as F
from f1ri import gitstore as g
from f1ri import season as N

LAST = json.loads((g.ROOT / "web" / "src" / "lib" / "last-names.json").read_text(encoding="utf-8"))
NEW_TEAM = (2018, 13)  # Force India's team was excluded and began again as a new one in Belgium
TAKEN = {2020: [dict(team="racing-point", points=15, **{"from": 5}, why="Racing Point lost 15 points for its brake ducts. Its drivers kept theirs.")]}
F.NAMES |= {"audi": "Audi", "cadillac": "Cadillac"}  # new in 2026; the names of the checked seasons stay in the frozen file
OUT = {2018: [dict(team="force-india", **{"from": 13}, why="Force India was excluded and lost its points. The new team began in Belgium. The drivers kept theirs.")]}


def rows(cars, year, rnd):
    team = {"force-india": "racing-point-force-india"} if (year, rnd) >= NEW_TEAM and year == 2018 else {}
    return [[c["driverId"], team.get(c["constructorId"], c["constructorId"]), F.place(c) or c["position"]] for c in cars]


def outline(year, event):
    """The circuit as it was that year, where the app has its outline."""
    name = f"{year}-{event.replace('-grand-prix', '')}"
    return name if (g.ROOT / "web" / "public" / "data" / "circuits" / f"{name}.json").exists() else None


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    part.replace(path)


for y in F.YEARS:
    races, codes = F.season(y), {d: c for (year, d), c in F.codes().items() if year == y}
    out = [dict(round=r["round"], event=r["event"], name=N.place(r["event"]), date=r["date"], laps=r["laps"], planned=r["planned"],
                cars=rows(r["race"], y, r["round"]), sprint=rows(r["sprint"], y, r["round"]),
                fastest=r["fastest"][0]["driverId"] if r["fastest"] else None, circuit=outline(y, r["event"])) for r in races]
    drivers = {c[0]: dict(code=codes.get(c[0]) or c[0][:3].upper(), name=LAST.get(codes.get(c[0]), c[0].split("-")[-1].capitalize())) for r in out for c in r["cars"] + r["sprint"]}
    teams = {c[1]: F.NAMES[c[1]] for r in out for c in r["cars"]}
    write(g.ROOT / "web" / "public" / "data" / "seasons" / f"{y}.json", dict(year=y, drivers=drivers, teams=teams, races=out, taken=TAKEN.get(y, []), excluded=OUT.get(y, [])))
    print(y, len(out), "races", len(drivers), "drivers", len(teams), "teams", sum(bool(r["sprint"]) for r in out), "sprints", [d for d in drivers if d not in codes])

if g.LAST > 2025:  # the list for the check belongs to the checked seasons
    sys.exit()
official = json.loads((g.DATA / "reference" / "official.json").read_text(encoding="utf-8"))
data = dict(note="Final standings from the FIA's championship points documents after the last race of each season. In the order of the documents. Used for a check only.", seasons=official)
(g.ROOT / "configs" / "official_standings.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
