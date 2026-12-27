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
own = json.loads((g.ROOT / "configs" / "teams.json").read_text(encoding="utf-8"))
laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "session", "drv", "dNum", "team"])
laps = laps[laps.session == "Race"].drop_duplicates()
names = dict(own["names"])
for y in range(2018, 2026):
    tree = g.tree(str(y))
    for d in tel.read_json(str(y), tree, [p for p in tree if p.endswith("/Race/drivers.json")]).values():
        names |= {x["driver"]: f"{x['fn']} {x['ln']}" for x in d["drivers"] if x.get("ln") and x["driver"] not in own["names"]}
order = {y: {r["event"]: i for i, r in enumerate(json.loads((WEB / "public" / "data" / "seasons" / f"{y}.json").read_text(encoding="utf-8"))["races"])} for y in (2024, 2025)}
need = {}  # season -> driver -> events shown in the app
for r in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
    race, ghosts = (json.loads((WEB / "public" / "data" / k / f"{r['id']}.json").read_text(encoding="utf-8")) for k in ("races", "ghosts"))
    for d, codes in ((race, [x["code"] for x in race["drivers"]]), (ghosts["then"], ghosts["then"]["laps"])):
        for c in codes:
            need.setdefault(d["year"], {}).setdefault(c, set()).add(t.event_key(d["year"], d["event"]))
for f in (WEB / "public" / "data" / "circuits").glob("*.json"):
    d = json.loads(f.read_text(encoding="utf-8"))
    if str(d["year"]) not in own:  # only a map on the rain page, without a driver
        continue
    need.setdefault(d["year"], {}).setdefault(d["lap"]["driver"], set()).add(t.event_key(d["year"], d["event"]))
for y in (2024, 2025):  # the season what-if draws everyone who raced, with the number of the last race
    for c, q in laps[laps.year == y].groupby("drv"):
        need[y].setdefault(c, {q.sort_values("event", key=lambda e: e.map(order[y])).event.iloc[-1]})
out = {}
for y in sorted(need):
    drivers = {}
    for c, events in sorted(need[y].items()):
        q = laps[(laps.year == y) & (laps.drv == c) & laps.event.isin(events)]
        assert q.dNum.nunique() == 1, f"{y} {c}: more than one number"
        first, _, last = names[c].partition(" ")
        drivers[c] = dict(name=names[c], last=own["last_names"].get(c, last), number=int(q.dNum.iloc[0]))
    used = sorted(set(laps[(laps.year == y) & laps.drv.isin(drivers) & laps.event.isin(set().union(*need[y].values()))].team))
    out[y] = dict(teams={k: dict(zip(("code", "main", "dark", "accent"), own[str(y)][k])) for k in used}, drivers=drivers)
raced = laps[laps.year.between(2018, 2025)].drv.unique()
last_names = {c: own["last_names"].get(c, names[c].partition(" ")[2]) for c in sorted(raced) if c in names}
missing = sorted(set(raced) - set(names))
(WEB / "src" / "lib" / "last-names.json").write_text(json.dumps(last_names, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(len(last_names), "last names, missing:", missing)
(WEB / "src" / "lib" / "grid.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
for y, d in out.items():
    print(y, len(d["teams"]), "teams,", {c: x["number"] for c, x in d["drivers"].items()})
