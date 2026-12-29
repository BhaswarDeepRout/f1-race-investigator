"""One real example for each of the four groups on the home page, for each replay race.

Incidents: a two-car incident chosen in INCIDENT, with a known outcome. Drivers: the fastest laps of the winner and their teammate. Constructors: the five
quickest stops that the FIA table also lists. Races: the driver who gained the most places after the first lap (on a tie, the one who finished higher).
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import gitstore as g
from f1ri import replay as R
from f1ri import text as t

INCIDENT = {"2024-sao-paulo": "2024-sao-paulo-grand-prix-race-40", "2025-abu-dhabi": "2025-abu-dhabi-grand-prix-race-45", "2025-monaco": "2025-monaco-grand-prix-race-27"}


def punished(i, who):
    """Who was punished and for what, from the race control message or, without one, from the decision document."""
    if i.outcome == "none":
        return {}
    m = re.search(r"FOR CAR \d+ \(([A-Z]{3})\)\s*-\s*(.+)$", i.rcm_text or "")
    if m:
        return dict(who=m[1], reason=m[2].strip().lower())
    car = re.search(r"\bcar (\d+)\b", i.doc_text or "", re.I)
    return dict(who=next(c for c, d in who.items() if d["number"] == car[1]), reason=str(i.offence_text).lower())


def speeds(lap):
    """The speed trace of one lap in whole km/h."""
    return np.round(R.unpack_speed(lap["speed"])).astype(int).tolist()


def choices(race, key, who):
    """The incidents that can be shown, best first: the one chosen by hand, else two cars of the race, found in the data.
    A penalty comes before none, and lap 1 last, because there the cars are close together anyway."""
    if race["id"] in INCIDENT:
        return [INCIDENT[race["id"]]]
    here = (inc.year == race["year"]) & (inc.event.map(lambda e: t.event_key(race["year"], e)) == key)
    q = inc[here & (inc.session == "Race") & inc.found.notna() & (inc.cars.map(len) == 2) & (inc.turns.map(len) > 0)]
    q = q[np.array([len(c) == 2 and set(c) <= set(who) for c in ([c for _, c in t.CAR.findall(n)] for n in q.note)], dtype=bool)]
    return list(q.assign(none=q.outcome == "none", early=~(q.lap > 1)).sort_values(["none", "early", "found"], kind="stable").index)


OUTCOME = {"drive_through_or_heavier": "a drive-through penalty or more", "none": "no further action",
           "time_5": "a 5 second penalty", "time_10": "a 10 second penalty", "reprimand": "a reprimand", "warning": "a warning", "grid": "a grid penalty"}
D = g.DATA
WEB = g.ROOT / "web" / "public" / "data"
inc = pd.read_parquet(D / "tables" / "incidents.parquet").merge(pd.read_parquet(D / "tables" / "found.parquet")[["id", "found", "note_s"]], on="id").set_index("id")
S = {n: pd.read_parquet(D / "shared" / f"{n}.parquet") for n in ("laps", "pit_stops", "results")}
unconfirmed = pd.read_csv(g.ROOT / "results" / "table_mismatches.csv").query("check == 'pit stop lap'")  # visits that the FIA does not list as a stop
out = []
for race in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
    y, key = race["year"], t.event_key(race["year"], race["event"])
    laps, pits, res = (d[(d.year == y) & (d.event == key) & (d.session == "Race")] for d in S.values())
    file = json.loads((WEB / "races" / f"{race['id']}.json").read_text(encoding="utf-8"))
    traces = json.loads((WEB / "races" / f"{race['id']}-traces.json").read_text(encoding="utf-8"))["laps"]
    who = {d["code"]: d for d in file["drivers"]}
    t0 = float(laps[laps.lap == 1].lST.min())

    tele = pd.read_parquet(D / "races" / f"{race['id']}.parquet")
    line = np.load(D / "circuits" / f"{race['id']}.npy")
    incident = None  # a race can have none that is in the data
    for name in choices(race, key, who):
        i = inc.loc[name]
        codes = [c for _, c in t.CAR.findall(i.note)]
        try:
            said = punished(i, who)
        except (StopIteration, TypeError):  # nobody can be named for sure
            continue
        first = tele[(tele.drv == codes[0])].merge(laps[laps.drv == codes[0]][["lap", "lST"]], on="lap")
        k = (first.lST + first.t - i.found).abs().idxmin()
        share, _ = C.project(line, first.loc[[k], ["x", "y"]].to_numpy(float) / 10)
        incident = dict(cars=codes, turn=int(i.turns[0]) if len(i.turns) else None, at=round(float(i.found) - t0, 1), noted=round(float(i.note_s) - t0, 1), place=round(float(share[0]), 4),
                        outcome=OUTCOME[i.outcome], penalty=i.outcome != "none", offence=str(i.offence_text).lower(), **said)
        break

    winner = res.drv.iloc[0]
    mate = next((d["code"] for d in file["drivers"] if d["team"] == who[winner]["team"] and d["code"] != winner and traces[d["code"]]), None)
    if mate is None or not traces[winner]:  # the first team in the order of the flag with two cars that can be compared
        winner, mate = next((c, d["code"]) for c in res.drv if traces.get(c) for d in file["drivers"] if d["team"] == who[c]["team"] and d["code"] != c and traces[d["code"]])
    pair = [dict(code=c, lap=traces[c][-1]["lap"], time=traces[c][-1]["time"], tyre=traces[c][-1]["tyre"], speed=speeds(traces[c][-1])[::2]) for c in (winner, mate)]

    # For the big chart: the fastest lap, and the next best lap by another team on the same kind of tyre.
    last = sorted(((v[-1]["time"], c) for c, v in traces.items() if v))
    first = last[0][1]
    others = [c for _, c in last if who[c]["team"] != who[first]["team"]]
    rival = next((c for c in others if traces[c][-1]["tyre"] == traces[first][-1]["tyre"]), others[0])
    close = [first, rival]

    odd = set(zip(unconfirmed.driver[unconfirmed.race == f"{y}/{key}"], unconfirmed.lap[unconfirmed.race == f"{y}/{key}"]))
    quick = pits[(pits.kind == "stop") & np.array([k not in odd for k in zip(pits.drv, pits.lap)])].nsmallest(5, "seconds")
    stops = [dict(code=r.drv, team=r.team, lap=int(r.lap), seconds=round(float(r.seconds), 1), at=round(float(r.pit_in) - t0, 1)) for r in quick.itertuples()]

    done = laps[laps.finished & laps.pos.notna()].sort_values("lap")
    pos = done.groupby("drv").pos.agg(["first", "last", "size"])
    pos = pos[pos["size"] >= 0.9 * file["total_laps"]]
    best = pos.assign(gain=pos["first"] - pos["last"]).sort_values(["gain", "last"], ascending=[False, True]).index[0]
    climb = dict(code=best, start=int(pos["first"][best]), end=int(pos["last"][best]), positions=done[done.drv == best].pos.astype(int).tolist())
    out.append(dict(id=race["id"], event=race["event"], year=y, why=race["why"], teams={c: d["team"] for c, d in who.items()},
                    incident=incident, pair=pair, close=close, stops=stops, climb=climb))
(WEB / "home").mkdir(exist_ok=True)
for r in out:
    (WEB / "home" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
for r in out:
    print(r["id"], r["incident"], [(p["code"], p["time"], p["lap"]) for p in r["pair"]], [(s["code"], s["seconds"]) for s in r["stops"]], {k: v for k, v in r["climb"].items() if k != "positions"})
