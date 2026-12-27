"""The race report: fixed sentence patterns with slots. A slot can only be filled from a named place in a saved result, so every number, name and lap can be read again.

`record` holds the plain facts of one race. `Report` writes the sentences. `check` reads every slot again.
"""

import json
import re
from functools import lru_cache

import pandas as pd

from . import f1db as F
from . import gitstore as g

KINDS = {"WET": "full wet"} | {k: k.lower() for k in ("HYPERSOFT", "ULTRASOFT", "SUPERSOFT", "SOFT", "MEDIUM", "HARD", "SUPERHARD",
                                                          "INTERMEDIATE")}
TYRE = {"S": "soft", "M": "medium", "H": "hard", "I": "intermediate", "W": "full wet"}
TITLES = {"sao-paulo": "São Paulo", "emilia-romagna": "Emilia-Romagna", "70th-anniversary": "70th Anniversary"}
SLOWED = {"safety car": "safety car", "virtual safety car": "virtual safety car", "red flag": "red flag"}
FEW = 6  # changes of the lead that are told one by one


def title(event: str) -> str:
    key = event.replace("-grand-prix", "")
    return f"{TITLES.get(key) or ' '.join(w.capitalize() for w in key.split('-'))} Grand Prix"


@lru_cache
def names() -> dict[str, str]:
    return json.loads((g.ROOT / "web" / "src" / "lib" / "last-names.json").read_text(encoding="utf-8"))


@lru_cache
def tables() -> dict[str, dict]:
    out = {}
    want = dict(laps=["drv", "lap", "compound", "flag", "finished"], gaps=["drv", "lap", "order"],
                pit_stops=["drv", "lap", "kind", "tyre_after"], position_changes=["lap", "gained", "lost", "why"], results=["order", "drv"])
    for k, cols in want.items():
        d = pd.read_parquet(g.DATA / "shared" / f"{k}.parquet", columns=["year", "event", "session", *cols])
        d = d[(d.session == "Race") & (d.year <= 2025)]
        out[k] = {key: q.reset_index(drop=True) for key, q in d.groupby(["year", "event"])}
    return out


def runs(laps) -> list[list[int]]:
    """Laps in a row as first and last."""
    out = []
    for lap in sorted(laps):
        if out and lap == out[-1][1] + 1:
            out[-1][1] = lap
        else:
            out.append([int(lap), int(lap)])
    return out


def record(year: int, event: str) -> dict | None:
    """The plain facts of a race. Places, starting places, reasons and the fastest lap from F1DB; leaders, stops and flags from the timing feed."""
    race = next(r for r in F.season(year) if r["event"] == event)
    code = {c["driverId"]: F.codes()[year, c["driverId"]] for c in race["race"] if (year, c["driverId"]) in F.codes()}
    name = {d: names().get(code.get(d), d.split("-")[-1].capitalize()) for d in (c["driverId"] for c in race["race"])}
    by_code = {c: name[d] for d, c in code.items()}
    T = {k: v.get((year, event)) for k, v in tables().items()}
    if T["laps"] is None:
        return None  # one race of 2018 is not in the timing data

    def car(c):
        grid = c.get("gridPosition")
        return dict(code=code.get(c["driverId"]), name=name[c["driverId"]], place=F.place(c), grid=int(grid) if grid and grid.isdigit() else None, pit_lane=grid == "PL")

    def why(c):
        return dict(code=code.get(c["driverId"]), name=name[c["driverId"]], why=(c.get("reasonRetired") or "no reason given").lower())

    cars = race["race"]
    top = [car(c) for c in cars if F.place(c) in (1, 2, 3)]
    out = dict(year=year, event=event, title=title(event), date=race["date"], last_of_season=race is F.season(year)[-1], laps=race["laps"], planned=race["planned"], podium=top)
    out["pole"] = next((car(c) for c in cars if c.get("gridPosition") == "1"), None)
    # who crossed the line first, if not the winner
    road = T["results"].sort_values("order").drv.iloc[0] if T["results"] is not None and len(T["results"]) else None
    first = next((c for c in cars if code.get(c["driverId"]) == road), None)
    out["lost_win"] = None
    if first and road != top[0]["code"] and (first["position"] == "DSQ" or first.get("timePenalty")):
        out["lost_win"] = dict(code=road, name=by_code[road], disqualified=first["position"] == "DSQ", seconds=float(first["timePenalty"]) if first.get("timePenalty") else None)
    # leaders at the end of every lap
    q = T["gaps"]
    lead = q[(q.order == 1) & (q.lap <= race["laps"])].drop_duplicates("lap").set_index("lap").drv.to_dict() if q is not None else {}
    lead = {int(k): v for k, v in sorted(lead.items())}
    out["leader"] = [lead.get(i) for i in range(1, race["laps"] + 1)]
    count = pd.Series(list(lead.values()), dtype=object).value_counts()
    out["led"] = [dict(code=c, name=by_code.get(c, c), laps=int(n)) for c, n in sorted(count.items(), key=lambda x: (-x[1], x[0]))]
    changes, known = [], T["position_changes"]
    for lap in range(2, race["laps"] + 1):
        a, b = lead.get(lap - 1), lead.get(lap)
        if a and b and a != b:
            w = known[(known.lap == lap) & (known.gained == b) & (known.lost == a)].why if known is not None else []
            changes.append(dict(lap=lap, code=b, name=by_code.get(b, b), old=a, old_name=by_code.get(a, a), why=w.iloc[0] if len(w) else None))
    out["changes"], out["lead_changes"], out["first_lap"] = changes, len(changes), 1
    # laps on which most cars met a safety car, a virtual safety car or a red flag, as on the page about safety car luck
    d = T["laps"]
    flag = d[d.finished].groupby("lap").flag.agg(lambda s: s.mode().iloc[0])
    out["slowed"] = sorted((dict(kind=k, first=a, last=b) for k in SLOWED for a, b in runs(flag.index[flag == k])), key=lambda x: (x["first"], x["kind"]))
    # the winner's tyres
    w = top[0]["code"]
    p = T["pit_stops"][T["pit_stops"].drv == w].sort_values("lap")
    begin = d[(d.drv == w) & (d.lap == 1)].compound
    out["winner_tyres"] = dict(first=KINDS.get(str(begin.iloc[0]).upper()) if len(begin) else None,
                               stops=[dict(lap=int(r.lap), tyre=KINDS.get(str(r.tyre_after).upper()) if r.kind == "stop" else None)
                                      for r in p.itertuples() if r.kind in ("stop", "no tyre change") and r.lap < race["laps"]],
                               stopped_race=[dict(lap=int(r.lap), tyre=KINDS.get(str(r.tyre_after).upper())) for r in p.itertuples() if r.kind == "red flag"])
    out["winner_tyres"]["count"] = len(out["winner_tyres"]["stops"])
    # who did not get there
    out["out"] = [why(c) for c in cars if c.get("reasonRetired") and c["position"] not in ("DNS", "DSQ")]
    out["not_started"], out["disqualified"] = [why(c) for c in cars if c["position"] == "DNS"], [why(c) for c in cars if c["position"] == "DSQ"]
    f = race["fastest"][0] if race["fastest"] else None
    out["fastest"] = dict(code=code.get(f["driverId"]), name=name[f["driverId"]], lap=int(f["lap"]), time=f["time"]) if f else None
    won = [(x["grid"] - x["place"], x) for x in map(car, cars) if x["grid"] and x["place"]]
    best = max((n for n, _ in won), default=0)
    out["climb"] = dict(places=best, cars=[x for n, x in won if n == best]) if best > 0 else None
    return out


# Slots

def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def everyone(year: int, event: str) -> list[dict]:
    """Every car with its place, or why it has none, and its starting place."""
    race = next(r for r in F.season(year) if r["event"] == event)
    out = []
    for c in race["race"]:
        code, grid = F.codes().get((year, c["driverId"])), c.get("gridPosition") or ""
        out.append(dict(code=code or c["driverId"][:3].upper(), name=names().get(code, c["driverId"].split("-")[-1].capitalize()), place=F.place(c), end=None if F.place(c) else c["position"],
                        why=(c.get("reasonRetired") or "").lower() or None, grid=int(grid) if grid.isdigit() else "pit lane" if grid == "PL" else None))
    return out


def words(v) -> str:
    if not isinstance(v, str):
        raise TypeError(f"not a text: {v}")
    return v


SHOW = dict(text=words, int=lambda v: str(int(v)), ordinal=lambda v: ordinal(int(v)), percent=lambda v: str(round(v * 100)), s2=lambda v: f"{v:.2f}", plain=lambda v: f"{v:g}",
            surname=lambda v: names_by_capitals()[v], code=lambda v: names()[v], count=lambda v: str(len(v)), tyre=lambda v: TYRE[v])


@lru_cache
def names_by_capitals() -> dict[str, str]:
    return {re.sub(r"[^A-Z]", "", n.upper().translate(str.maketrans("ÜÉÓ", "UEO"))): n for n in names().values()}


def find(data, path: str):
    """One place in a file, such as podium.0.name or laps[session=Race]."""
    for step in path.split("."):
        m = re.match(r"(\w+)((?:\[\w+=[^\]]+\])+)$", step)
        if m:
            data = data[m[1]]
            for k, v in re.findall(r"\[(\w+)=([^\]]+)\]", m[2]):
                data = [x for x in data if str(x[k]) == v]
        else:
            data = data[int(step)] if isinstance(data, list) else data[step]
    return data


class Report:
    """Sentences whose slots are filled from `files`, a name and its content each."""

    def __init__(self, files: dict):
        self.files, self.sentences = files, []

    def say(self, part: str, pattern: str, *slots, lap=None, who=None, more: dict | None = None):
        """A slot is (file, path) or (file, path, how to write it)."""
        facts = [dict(file=f, at=at, how=(how or ["text"])[0]) for f, at, *how in slots]
        for x in facts:
            x["v"] = SHOW[x["how"]](find(self.files[x["file"]], x["at"]))
        assert pattern.count("{}") == len(facts), pattern
        self.sentences.append(dict(part=part, pattern=pattern, facts=facts, lap=lap, who=who) | (more or {}))


def text(s: dict) -> str:
    return s["pattern"].format(*(x["v"] for x in s["facts"]))


NUMBERS = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|twice|both|half)\b", re.I)


def check(sentences: list[dict], files: dict) -> list[str]:
    """Every slot is read again from its file. Whatever a pattern says by itself may hold no number and no name. Returns what is wrong."""
    wrong, people = [], {*names().values(), *F.NAMES.values()}
    for s in sentences:
        if NUMBERS.search(s["pattern"].replace("F1DB", "")) or any(re.search(rf"\b{re.escape(p)}\b", s["pattern"]) for p in people):
            wrong.append(f"no source: {s['pattern']}")
        if s["pattern"].count("{}") != len(s["facts"]):
            wrong.append(f"slots: {s['pattern']}")
        for x in s["facts"]:
            try:
                now = SHOW[x["how"]](find(files[x["file"]], x["at"]))
            except (KeyError, IndexError, TypeError, ValueError) as e:
                now = repr(e)
            if now != x["v"]:
                wrong.append(f"{x['file']} {x['at']}: {x['v']} but {now}")
        for lap in [s["lap"]] if s.get("lap") else []:
            if not any(x["how"] == "int" and x["v"] == str(lap) for x in s["facts"]):
                wrong.append(f"lap {lap} without a source: {s['pattern']}")
    return wrong


def listed(n: int, one: str = "{}") -> str:
    return one if n == 1 else ", ".join([one] * (n - 1)) + f" and {one}"


def basics(r: Report):
    """What can be told about every race, only from its record."""
    d, R = r.files["record"], "record"
    a, b, c = d["podium"]
    who = a["code"]
    if d["lost_win"]:
        x = d["lost_win"]
        if x["disqualified"]:
            r.say("result", "{} crossed the line first in the {}, but was disqualified. So {} won, ahead of {} and {}.", (R, "lost_win.name"), (R, "title"),
                  *((R, f"podium.{i}.name") for i in range(3)), who=who)
        else:
            r.say("result", "{} crossed the line first in the {}, but got a time penalty of {} seconds. So {} won, ahead of {} and {}.", (R, "lost_win.name"), (R, "title"),
                  (R, "lost_win.seconds", "plain"),
                  *((R, f"podium.{i}.name") for i in range(3)), who=who)
    else:
        r.say("result", "{} won the {}, ahead of {} and {}.", (R, "podium.0.name"), (R, "title"), (R, "podium.1.name"), (R, "podium.2.name"), who=who)
    if a["grid"] == 1:
        r.say("start", "{} had started first.", (R, "podium.0.name"), who=who)
    elif a["pit_lane"]:
        r.say("start", "{} had started from the pit lane.", (R, "podium.0.name"), who=who)
    elif a["grid"]:
        r.say("start", "{} had started {}." if not d["pole"] else "{} had started {}, and {} first.", (R, "podium.0.name"), (R, "podium.0.grid", "ordinal"),
              *([(R, "pole.name")] if d["pole"] else []), who=who)
    if d["laps"] < d["planned"]:
        r.say("start", "The race was planned for {} laps and ended after {}." if d["laps"] > 1 else "The race was planned for {} laps, and only {} counted.", (R, "planned", "int"), (R, "laps", "int"))
    if len(d["led"]) and d["laps"] > 1:
        lead(r)
    said = set()
    for i, x in enumerate(d["slowed"]):
        again = " again" if x["kind"] in said else ""
        said.add(x["kind"])
        what = {"red flag": f"The race was stopped{again} with a red flag",
                "safety car": f"The safety car was out{again}", "virtual safety car": f"The virtual safety car was used{again}"}
        what = what[x["kind"]]
        if x["first"] == x["last"] or x["kind"] == "red flag":
            r.say("lead", f"{what} on lap {{}}.", (R, f"slowed.{i}.first", "int"), lap=x["first"], more=dict(kind=x["kind"]))
        else:
            r.say("lead", f"{what} from lap {{}} to lap {{}}.", (R, f"slowed.{i}.first", "int"), (R, f"slowed.{i}.last", "int"), lap=x["first"], more=dict(kind=x["kind"]))
    if d["laps"] > 1 and not d["slowed"]:
        r.say("lead", "There was no safety car, no virtual safety car and no red flag.")
    story = sorted((x for x in r.sentences if x["part"] == "lead"), key=lambda x: x["lap"] or 999)  # in the order of the race, what sums it up last
    r.sentences = [x for x in r.sentences if x["part"] != "lead"] + story
    tyres(r)
    for key, does, do in (("out", "stopped before the end", "stopped before the end"), ("not_started", "did not start", "did not start"), ("disqualified", "was disqualified", "were disqualified")):
        n = len(d[key])
        slots = [(R, f"{key}.{i}.{x}") for i in range(n) for x in ("name", "why")]
        if n:
            r.say("out", f"{{}} {does} ({{}})." if n == 1 else f"{{}} cars {do}: {listed(n, '{} ({})')}.", *([(R, key, "count")] if n > 1 else []), *slots,
                  more=dict(cars=[x["code"] for x in d[key]]) if key == "out" else None)
    if not d["out"] and d["laps"] > 1:
        r.say("out", "Every car that started drove to the end." if not d["disqualified"] else "No other car stopped before the end.")
    if d["fastest"]:
        r.say("numbers", "{} drove the fastest lap, {}, on lap {}.", (R, "fastest.name"), (R, "fastest.time"), (R, "fastest.lap", "int"),
              lap=d["fastest"]["lap"], who=d["fastest"]["code"], more=dict(whole_lap=True))
    if d["climb"] and len(d["climb"]["cars"]) <= FEW / 2:
        n = len(d["climb"]["cars"])
        if n == 1:
            r.say("numbers", "{} gained the most places, from {} at the start to {}.", (R, "climb.cars.0.name"), (R, "climb.cars.0.grid", "ordinal"),
                  (R, "climb.cars.0.place", "ordinal"), who=d["climb"]["cars"][0]["code"])
        else:
            r.say("numbers", f"{listed(n)} gained the most places, {{}} each.", *((R, f"climb.cars.{i}.name") for i in range(n)), (R, "climb.places", "int"))


def lead(r: Report):
    d, R = r.files["record"], "record"
    if d["lead_changes"] == 0:
        return r.say("lead", "{} led at the end of every lap.", (R, "led.0.name"), who=d["led"][0]["code"])
    first = [x["code"] for x in d["led"]].index(d["leader"][0])
    r.say("lead", "{} led at the end of lap {}.", (R, f"led.{first}.name"), (R, "first_lap", "int"), lap=1, who=d["leader"][0])
    many = d["lead_changes"] > FEW
    for i, c in enumerate(d["changes"]):
        if many and i < d["lead_changes"] - 1:
            continue
        why = {"on track": " on the track", "pit stop": " through the pit stops", "safety car": " behind the safety car", "virtual safety car": " during the virtual safety car"}.get(c["why"], "")
        start = "The last change of the lead came on lap {}, when" if many else "On lap {},"
        r.say("lead", f"{start} {{}} took the lead from {{}}{why}.", (R, f"changes.{i}.lap", "int"), (R, f"changes.{i}.name"), (R, f"changes.{i}.old_name"),
              lap=c["lap"], who=c["code"], more=dict(on=c["old"], why=c["why"]))
    if d["lead_changes"] == 1:
        return r.say("lead", "The lead did not change again.")
    alone = len(d["led"]) < 2 or d["led"][0]["laps"] > d["led"][1]["laps"]
    most = [(R, "led.0.laps", "int")] if alone else [(R, "led.1.name"), (R, "led.0.laps", "int")]
    r.say("lead", "The lead changed {} times at the line. {} " + ("led the most laps, {}." if alone else "and {} led the most laps, {} each."),
          (R, "lead_changes", "int"), (R, "led.0.name"), *most, who=d["led"][0]["code"])


def tyres(r: Report):
    d, R, T = r.files["record"], "record", "winner_tyres"
    t, who = d[T], d["podium"][0]["code"]
    if not t["first"] or d["laps"] == 1:
        return
    name, begin = (R, "podium.0.name"), (R, f"{T}.first")
    if not t["count"] and not t["stopped_race"]:
        return r.say("tyres", "{} drove the whole race on the {} tyres from the start.", name, begin, who=who)
    if not t["count"]:
        r.say("tyres", "{} started on {} tyres and never made a pit stop while the race was running.", name, begin, who=who)
    events = sorted([(x["lap"], "stops", i, x) for i, x in enumerate(t["stops"])] + [(x["lap"], "stopped_race", i, x) for i, x in enumerate(t["stopped_race"])], key=lambda x: x[:3])
    if t["count"] and events[0][1] == "stopped_race":
        r.say("tyres", "{} started on {} tyres.", name, begin, who=who)
    for k, (at, kind, i, x) in enumerate(events):
        lap, new = (R, f"{T}.{kind}.{i}.lap", "int"), [(R, f"{T}.{kind}.{i}.tyre")] if x["tyre"] else []
        if kind == "stopped_race":
            if new:
                r.say("tyres", "While the race was stopped on lap {}, the car got {} tyres.", lap, *new, lap=at, who=who)
            continue
        begins = "{} started on {} tyres and stopped on lap {}" if k == 0 else "{} stopped again on lap {}" if i else "{} stopped on lap {}"
        r.say("tyres", begins + (" for {} tyres." if new else " without new tyres."), name, *([begin] if k == 0 else []), lap, *new, lap=at, who=who, more=dict(stop=True))


def rest(r: Report):
    """What the app's own pages add for its races. Where a feature did not pass its check, the sentence says so."""
    f = r.files
    pace = f["pace"]["drivers"]
    level = [i for i, x in enumerate(pace) if x["low"] <= pace[0]["high"]]
    if len(level) == 1:
        r.say("pages", "With tyres, fuel and traffic taken out, {} had the best race pace, {} s a lap. {} came next with {} s.",
              ("pace", "drivers.0.code", "code"), ("pace", "drivers.0.pace", "s2"),
              ("pace", "drivers.1.code", "code"), ("pace", "drivers.1.pace", "s2"), who=pace[0]["code"], more=dict(page="pace"))
    else:
        shown = level[:4]
        r.say("pages", f"With tyres, fuel and traffic taken out, {listed(len(shown))}{' and others' if len(level) > 4 else ''} had the best race pace, too close to separate.",
              *(("pace", f"drivers.{i}.code", "code") for i in shown), who=pace[0]["code"], more=dict(page="pace"))
    if f["record"]["event"] == "monaco-grand-prix" and f["record"]["year"] == 2025:
        r.say("pages", "Some cars drove slowly on purpose here, so this is not a normal race pace.", more=dict(page="pace"))
    made = {c: x["made"] for c, x in f["racecraft"]["drivers"].items()}
    best = [c for c, n in made.items() if n == max(made.values())]
    if len(best) <= 3:
        r.say("pages", f"{listed(len(best))} made the most overtakes on the track, {{}}{' each' if len(best) > 1 else ''}.",
              *(("names", c) for c in best), ("racecraft", f"drivers.{best[0]}.made", "int"),
              who=best[0], more=dict(page="racecraft"))
    luck = [(x["places"], i, k) for i, p in enumerate(f["safety"]["periods"]) for k, x in enumerate(p["cars"])]
    if luck and max(luck)[0] > 0:
        n, i, k = max(luck, key=lambda x: (x[0], -x[1], -x[2]))
        if sum(x[0] == n for x in luck) == 1:
            r.say("pages", "{} gained the most places while everyone was slowed, {} from lap {} to lap {}.",
                  ("safety", f"periods.{i}.cars.{k}.drv", "code"), ("safety", f"periods.{i}.cars.{k}.places", "int"),
                  ("safety", f"periods.{i}.first", "int"), ("safety", f"periods.{i}.last", "int"),
                  lap=f["safety"]["periods"][i]["first"], who=f["safety"]["periods"][i]["cars"][k]["drv"], more=dict(page="safety"))
    marked = {tuple(x) for x in f["turning"]["turns"]}
    points = [(abs(p["after"] - p["before"]), i) for i, p in enumerate(f["turning"]["points"]) if (p["lap"], p["code"]) in marked]
    if points:
        i = max(points)[1]
        p = f["turning"]["points"][i]
        r.say("pages", "The largest swing in the chances to win came on lap {}: {} went from {}% to {}%. The model behind this {}.",
              ("turning", f"points.{i}.lap", "int"), ("turning", f"points.{i}.code", "code"),
              ("turning", f"points.{i}.before", "percent"), ("turning", f"points.{i}.after", "percent"), ("features", "turning.state"),
              lap=p["lap"], who=p["code"], more=dict(page="turning"))
    gone = len(find(f["limits"], "laps[session=Race]"))
    if gone:
        r.say("pages", "In the race, {} lap times were deleted for leaving the track.", ("limits", "laps[session=Race]", "count"), more=dict(page="limits"))
    ends = {c["drv"]: (i, c["end"]) for i, c in enumerate(f["reliability"]["cars"])}
    silent = [i for i, x in enumerate(f["record"]["out"]) if ends.get(x["code"], (0, ""))[1] == "unknown"]
    if silent:
        r.say("out", f"The reasons come from F1DB. The source of the page Reliability names none for {listed(len(silent))}.",
              *(("record", f"out.{i}.name") for i in silent), more=dict(page="reliability"))
    if find(f["stewards"], "cases[session=Race]"):
        r.say("pages", "Our list holds {} incidents of the race that the race director had noted. {} of them ended with a penalty or a reprimand.",
              ("stewards", "cases[session=Race]", "count"),
              ("stewards", "cases[session=Race][penalty=True]", "count"), more=dict(page="stewards"))
    if f["record"].get("last_of_season"):
        y = f["record"]["year"]
        r.say("season", "It was the last race of the season. {} became champion with {} points, ahead of {} with {}.",
              ("official", f"seasons.{y}.drivers.0.0", "surname"),
              ("official", f"seasons.{y}.drivers.0.1", "plain"),
              ("official", f"seasons.{y}.drivers.1.0", "surname"), ("official", f"seasons.{y}.drivers.1.1", "plain"), more=dict(page="season"))
