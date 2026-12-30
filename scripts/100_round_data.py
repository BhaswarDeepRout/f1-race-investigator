"""The files behind driver or car, the rain switch point and the race report: web/public/data/races/<race>-drivercar.json, -report.json and web/public/data/rain.json.

    python scripts/100_round_data.py [drivercar] [rain] [report]
"""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import drivercar as D
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import rain as R
from f1ri import replay
from f1ri import report as P
from f1ri import season as N
from f1ri import text as t

DATA = g.ROOT / "web" / "public" / "data"
APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
MONACO = "2025 monaco-grand-prix"
CIRCUITS = {("2020", "turkish-grand-prix"), ("2021", "emilia-romagna-grand-prix"), ("2022", "monaco-grand-prix"), ("2022", "singapore-grand-prix"), ("2023", "dutch-grand-prix")}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8", newline="\n")
    part.replace(path)
    print(path.name, path.stat().st_size)


def num(x, digits=3):
    return None if x is None or x != x else round(float(x), digits)


CHOSEN = json.loads((g.ROOT / "results" / "round2_part2_choices.json").read_text(encoding="utf-8"))  # round 2, on 2018 to 2023


def drivercar():
    """The driver's part comes from qualifying, as checked in round 2, and the car's part is what is left of the race pace of this season."""
    assert CHOSEN["drivercar"]["setting"] == dict(qualifying=1, believed=D.BELIEVED)
    timed = D.quali_table(pd.read_parquet(g.DATA / "shared" / "season_qualifying.parquet").query(f"year <= {g.LAST}"))
    checked = json.loads((g.ROOT / "results" / "round2_part2_doubts.json").read_text(encoding="utf-8"))["ranges"]
    pace = pd.read_parquet(g.DATA / "shared" / "season_pace.parquet")
    pace = pace[pace.year <= g.LAST]
    for race, (y, e) in APP.items():
        date = pace[(pace.year == y) & (pace.event == e)].date.iloc[0] if ((pace.year == y) & (pace.event == e)).any() else read(DATA / "races" / f"{race}.json")["date"]
        everything = D.table(pace[pace.date <= date])
        before, today = everything[everything.date < date].reset_index(drop=True), everything[everything.race == f"{y} {e}"].set_index("drv")
        earlier = timed[timed.date < date].reset_index(drop=True)
        own = D.own_part(earlier)
        # Before the first dry race of a season nothing is known about its cars.
        cars, clean = [D.car_part(b, own, y) if (b.year == y).any() else {} for b in (before, before[before.race != MONACO])]
        rows = []
        teams = read(DATA / "home" / f"{race}.json")["teams"]
        for c, team in teams.items():
            d, car = own.get(c), cars.get(team)
            races = int(before[before.drv == c].race.nunique())
            row = dict(code=c, team=team, races=races, driver=[num(v) for v in d] if d and races >= D.KNOWN else None,
                       car=[num(v) for v in car] if car else None,
                       day=num(today.y.get(c)) if c in today.index else None)
            row["apart"] = bool(row["driver"] and d[1] * d[2] > 0)  # the range leaves out "the same as the usual driver"
            rows.append(row)
        moved = max(abs(clean[t][0] - v[0]) for t, v in cars.items()) if clean and (before.race == MONACO).any() else None
        write(DATA / "races" / f"{race}-drivercar.json", dict(dry=len(today) > 0,
              least=D.KNOWN, checked=[checked["inside"], checked["pairs"]], links=D.links(earlier), slowed=(y, e) == N.SLOWED, without_monaco=num(moved), drivers=rows))
    seasons = D.table(pace[pace.year <= 2021])
    top = sorted(D.parts(seasons)["driver"].items(), key=lambda x: x[1])
    share = D.CAR**2 / (D.CAR**2 + D.DRIVER**2 + D.SUITS**2)
    out = dict(car_share=num(share), paper_car_share=0.88, seasons=[2018, 2021], quickest=[c for c, _ in top[:3]], paper="van Kesteren and Bergkamp, 2023", paper_seasons=[2014, 2021])
    (g.ROOT / "results" / "drivercar_compare.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out)


def lines(d, old, new):
    """What was driven around a change of tyres: the middle lap time on each tyre, lap by lap, and every lap behind it. No model."""
    middle = d.groupby(["lap", "kind"]).time.median().unstack().reindex(columns=[old, new])
    out = [dict(lap=int(lap), old=num(a, 2), new=num(b, 2)) for lap, a, b in middle.reindex(range(d.lap.min(), d.lap.max() + 1)).itertuples()]
    return dict(lines=out, dots=[[int(r.lap), int(r.kind == new), num(r.time, 2), r.drv] for r in d.itertuples()])


def rain():
    """The lap from which most cars were on another kind of tyre. In round 2 that said which tyre was quicker about as well as our own calculation, so the page uses it."""
    clear = CHOSEN["rain"]["setting"]["clear"]
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[(laps.session == "Race") & (laps.year <= g.LAST)]
    out, app = [], {}
    for (y, e), q in laps.groupby(["year", "event"]):
        mine = [k for k, v in APP.items() if v == (y, e)]
        kinds = R.tyre(q.compound)
        if (kinds != "S").sum() < 20 and not mine:
            continue
        q = q.reset_index(drop=True)
        fair, changes = R.fair(q, clear), []
        for at, old, new in R.changes(q):
            d = R.near(fair, at, old, new)
            n = R.enough(d, old, new)
            changes.append(dict(at=at, old=old, new=new, laps=n) | (lines(d, old, new) if n["ok"] else {}))
        have = {k: dict(laps=int((kinds.values == k).sum()), cars=int(q.drv[kinds.values == k].nunique()), fair=int((fair.kind == k).sum())) for k in ("S", "I", "W") if (kinds.values == k).any()}
        one = dict(year=int(y), event=e, name=N.place(e), total=int(q.lap.max()), kinds=have, changes=changes, circuit=f"{y}-{e.replace('-grand-prix', '')}" if (str(y), e) in CIRCUITS else None)
        if mine:
            app[mine[0]] = one
        if (kinds != "S").sum() >= 20:
            out.append(one)
    write(DATA / "rain.json", dict(around=R.AROUND, least=[R.LEAST, R.CARS, R.BOTH], clear=clear, races=out, app=app))


def report():
    official, features = read(g.ROOT / "configs" / "official_standings.json"), read(g.ROOT / "web" / "src" / "lib" / "features.json")
    for race, (y, e) in APP.items():
        folder = DATA / "races"
        files = {k: read(folder / f"{race}-{k}.json") for k in ("pace", "racecraft", "safety", "turning", "limits", "stewards", "reliability")}
        files |= dict(record=P.record(y, e), features=features, official=official, names=P.names())
        r = P.Report(files)
        P.basics(r)
        P.rest(r)
        assert not P.check(r.sentences, files), P.check(r.sentences, files)
        film = read(folder / f"{race}.json")
        spots(r.sentences, film, files)
        order = ["result", "start", "lead", "tyres", "out", "numbers", "pages", "season"]
        r.sentences.sort(key=lambda s: order.index(s["part"]))
        write(folder / f"{race}-report.json", dict(record=files["record"], cars=cars_of(y, e, film), rain=any(x["rain"] for x in film["weather"]), sentences=r.sentences))
        print("  ", " ".join(map(P.text, r.sentences)))


def cars_of(y, e, film):
    """Every car: place, starting place and stops, for the questions."""
    pits = {d["code"]: [[p["lap"], p["kind"], p["tyre"]] for p in d["pits"]] for d in film["drivers"]}
    begin = {d["code"]: next((x for x in d["laps"]["tyre"] if x != "?"), None) for d in film["drivers"]}
    return [c | dict(first=begin.get(c["code"]), stops=pits.get(c["code"], [])) for c in P.everyone(y, e)]


def spots(sentences, film, files):
    """Where on the track the cars of a sentence were at that moment, from the race replay."""
    cars = {d["code"]: d for d in film["drivers"]}
    done = {c: replay.unpack(d["start"], d["moves"], film["length"]) for c, d in cars.items()}

    def where(code, at):
        q = done[code]
        return round(float(q[min(len(q) - 1, max(0, int(at * film["hz"])))]) % 1, 4)

    starts = {}
    for x in film["status"]:
        starts.setdefault(x["status"], []).append(x["at"])
    for s in sentences:
        s["spots"], s["at"] = [], None
        who, lap = s.get("who"), s.get("lap")
        ends = cars[who]["laps"]["end"] if who in cars else None
        if s.get("cars"):
            s["spots"] = [[c, where(c, cars[c]["until"])] for c in s["cars"] if c in cars]
        elif s.get("kind"):
            leader = files["record"]["leader"][lap - 1]
            ends = [0] + cars[leader]["laps"]["end"]
            at = min(starts.get(s["kind"], []), key=lambda x: abs(x - ends[lap]), default=None)  # the moment nearest to the lap
            if at is not None:
                s["at"], s["spots"] = at, [[leader, where(leader, at)]]
        elif s.get("why") == "on track":
            p = next((p for p in files["racecraft"]["passes"] if p["lap"] == lap and p["by"] == who and p["on"] == s["on"]), None)
            s["spots"] = [[who, p["at"]], [s["on"], p["at"]]] if p else []
        elif s.get("stop"):
            p = next((p for p in cars[who]["pits"] if p["lap"] == lap), None)
            if p:
                s["at"], s["spots"] = p["at"], [[who, where(who, p["at"])]]
        elif lap and ends and lap <= len(ends) and not s.get("whole_lap"):
            s["spots"] = [[who, 0]]
        if not s["spots"] and who in cars:  # no moment of its own: the car it is about, at the line
            s["spots"] = [[who, 0]]


for name, f in dict(drivercar=drivercar, rain=rain, report=report).items():
    if name in sys.argv or len(sys.argv) == 1:
        f()
