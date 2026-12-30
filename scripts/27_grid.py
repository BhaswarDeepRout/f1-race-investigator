"""Write the one file with every driver, number and team in the app, by season, from the timing data. Colours and team codes come from configs/teams.json."""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import telemetry as tel
from f1ri import text as t

WEB = g.ROOT / "web"
own, later = (json.loads((g.ROOT / "configs" / f).read_text(encoding="utf-8")) for f in ("teams.json", "site/teams-later.json"))
own |= {k: v for k, v in later.items() if k.isdigit()} | dict(names=own["names"] | later["names"])
SHOWN = [y for y in range(2024, g.LAST + 1) if str(y) in own]  # seasons of which the app shows races
laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "session", "drv", "dNum", "team"])
laps = laps[laps.session == "Race"].drop_duplicates()
names = dict(own["names"])
for y in range(2018, g.LAST + 1):
    tree = g.tree(str(y))
    for d in tel.read_json(str(y), tree, [p for p in tree if p.endswith("/Race/drivers.json")]).values():
        names |= {x["driver"]: f"{x['fn']} {x['ln']}" for x in d["drivers"] if x.get("ln") and x["driver"] not in own["names"]}
order = {y: {r["event"]: i for i, r in enumerate(json.loads((WEB / "public" / "data" / "seasons" / f"{y}.json").read_text(encoding="utf-8"))["races"])} for y in SHOWN}
need = {}  # season -> driver -> events shown in the app
for r in json.loads((WEB / "src" / "lib" / "races.json").read_text(encoding="utf-8")):
    race, ghosts = (json.loads((WEB / "public" / "data" / k / f"{r['id']}.json").read_text(encoding="utf-8")) for k in ("races", "ghosts"))
    for d, codes in ((race, [x["code"] for x in race["drivers"]]), *([(ghosts["then"], ghosts["then"]["laps"])] if ghosts["then"] else [])):
        for c in codes:
            need.setdefault(d["year"], {}).setdefault(c, set()).add(t.event_key(d["year"], d["event"]))
for f in (WEB / "public" / "data" / "circuits").glob("*.json"):
    d = json.loads(f.read_text(encoding="utf-8"))
    if str(d["year"]) not in own:  # only a map on the rain page, without a driver
        continue
    need.setdefault(d["year"], {}).setdefault(d["lap"]["driver"], set()).add(t.event_key(d["year"], d["event"]))
for y in SHOWN:  # the season what-if draws everyone who raced, with the number of the last race
    for c, q in laps[laps.year == y].groupby("drv"):
        need.setdefault(y, {}).setdefault(c, {q.sort_values("event", key=lambda e: e.map(order[y])).event.iloc[-1]})
out = {}
for y in sorted(need):
    drivers = {}
    for c, events in sorted(need[y].items()):
        q = laps[(laps.year == y) & (laps.drv == c) & laps.event.isin(events)]
        by_team = q.groupby("team").dNum.agg(lambda n: {int(x) for x in n})
        assert (by_team.map(len) == 1).all(), f"{y} {c}: more than one number in one team"
        now = q.sort_values("event", key=lambda e: e.map(order[y])).iloc[-1] if y in order else q.iloc[0]
        first, _, last = names[c].partition(" ")
        drivers[c] = dict(name=names[c], last=own["last_names"].get(c, last), number=int(now.dNum))
        if other := {k: min(v) for k, v in by_team.items() if min(v) != int(now.dNum)}:  # a stand-in who drove under another number
            drivers[c]["with"] = other
    used = sorted(set(laps[(laps.year == y) & laps.drv.isin(drivers) & laps.event.isin(set().union(*need[y].values()))].team))
    out[y] = dict(teams={k: dict(zip(("code", "main", "dark", "accent"), own[str(y)][k])) for k in used}, drivers=drivers)
raced = laps[laps.year.between(2018, g.LAST)].drv.unique()
last_names = {c: own["last_names"].get(c, names[c].partition(" ")[2]) for c in sorted({*raced, *later["names"]}) if c in names}  # also who drove in practice only, for the deleted laps
missing = sorted(set(raced) - set(names))
(WEB / "src" / "lib" / "last-names.json").write_text(json.dumps(last_names, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(len(last_names), "last names, missing:", missing)
(WEB / "src" / "lib" / "grid.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
for y, d in out.items():
    print(y, len(d["teams"]), "teams,", {c: x["number"] for c, x in d["drivers"].items()})
