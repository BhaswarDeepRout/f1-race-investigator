"""The race report's facts and sentences for every race of 2018 to 2025, and their check. Writes results/race_records.json and results/report_check.json.

    python scripts/99_report_checks.py dev    only 2018 to 2023, printed and not saved
    python scripts/99_report_checks.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import f1db as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import report as P
from f1ri import text as t

DEV = "dev" in sys.argv
REF = g.DATA / "reference"
APP = {(r["year"], t.event_key(r["year"], r["event"])): r["id"] for r in L.races("replay_races")}


def ref(name):
    p = REF / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


records, rows, missing = {}, [], []
for y in range(2018, 2024 if DEV else 2026):
    published, stops = ref(f"results-{y}"), ref(f"stops-{y}")
    for race in F.season(y):
        e = race["event"]
        d = P.record(y, e)
        if d is None:
            missing.append(f"{y} {e}")
            continue
        records[f"{y} {e}"] = d
        r = P.Report(dict(record=d))
        P.basics(r)
        q = {c["code"]: c for c in published[e]["cars"]}
        ids = {c["id"]: c["code"] for c in published[e]["cars"]}
        by_place = {c["place"]: c["code"] for c in published[e]["cars"]}
        codes = [x["code"] for x in d["podium"]]
        road = P.tables()["results"][y, e].sort_values("order").drv.tolist()[:3]
        laps = ref(f"laps-{y}-{e}")
        leader = {lap: code for code, lap, _, pos in laps if pos == 1} if laps else {}
        mine = {i + 1: c for i, c in enumerate(d["leader"])}
        w = d["podium"][0]["code"]
        real = sorted(lap for who, lap in stops[e] if ids.get(who) == w)
        told = sorted(x["lap"] for x in d["winner_tyres"]["stops"] + d["winner_tyres"]["stopped_race"])
        grid = d["podium"][0]["grid"] or 0
        out = {x["code"] for x in d["out"] + d["not_started"] + d["disqualified"]}
        there = {c["code"] for c in published[e]["cars"] if c["status"] == "Finished" or "Lap" in c["status"]}
        rows.append(dict(race=f"{y} {e}", app=APP.get((y, e)), sentences=len(r.sentences), slots=sum(len(s["facts"]) for s in r.sentences), untraced=P.check(r.sentences, r.files),
                         winner=codes[0] == by_place["1"],
                         podium=codes == [by_place[k] for k in "123"], 
                         road_winner=road[0] == by_place["1"], road_podium=road == [by_place[k] for k in "123"], grid=int(q[w]["grid"]) == grid,
                         leader_laps=len(leader), leader_wrong=[lap for lap, c in leader.items() if mine.get(lap) != c],
                         stops=told == real, stops_told=told, stops_published=real, out_wrong=sorted(out & there)))
n = len(rows)
lapsn = sum(x["leader_laps"] for x in rows)
out = dict(races=n, not_in_timing=missing, sentences=sum(x["sentences"] for x in rows), slots=sum(x["slots"] for x in rows), untraced=sum(len(x["untraced"]) for x in rows),
           winner_right=sum(x["winner"] for x in rows), podium_right=sum(x["podium"] for x in rows), road_winner_right=sum(x["road_winner"] for x in rows),
           road_podium_right=sum(x["road_podium"] for x in rows),
           grid_right=sum(x["grid"] for x in rows), leader_races=sum(x["leader_laps"] > 0 for x in rows), leader_laps=lapsn, leader_right=lapsn - sum(len(x["leader_wrong"]) for x in rows),
           stops_right=sum(x["stops"] for x in rows), differs=[x for x in rows if x["untraced"] or not x["podium"] or not x["grid"] or x["leader_wrong"] or not x["stops"] or x["out_wrong"]],
           app={x["app"]: x for x in rows if x["app"]})
print(json.dumps({k: v for k, v in out.items() if k != "differs"}, ensure_ascii=False))
for x in out["differs"]:
    print(x["race"], {k: x[k] for k in ("podium", "grid", "leader_wrong", "stops_told", "stops_published", "out_wrong")})
if not DEV:
    for name, data in (("race_records", records), ("report_check", out)):
        (g.ROOT / "results" / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=None if name == "race_records" else 1, separators=(",", ":") if len(data) > 100 else None) + "\n",
                                                        encoding="utf-8", newline="\n")
