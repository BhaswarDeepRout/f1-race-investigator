"""Check the shared tables against official data and list every mismatch.

FIA tables (all races and sprints): finishing order, laps, pit stops, fastest laps. Jolpica (example races and one random race a season): every lap time
and every position at the end of a lap.
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g

S, REF = g.DATA / "shared", g.DATA / "reference"
laps, pits, res = (pd.read_parquet(S / f"{n}.parquet") for n in ("laps", "pit_stops", "results"))
fia = json.loads((REF / "fia.json").read_text(encoding="utf-8"))
EXAMPLES = ["2024/sao-paulo-grand-prix", "2025/abu-dhabi-grand-prix", "2025/monaco-grand-prix"]


def secs(s):
    m = re.fullmatch(r"(?:(\d+):)?(?:(\d+):)?(\d+(?:\.\d+)?)", str(s).strip())
    if not m:
        return None
    a = [float(x) for x in m.groups() if x is not None]
    return sum(x * 60**i for i, x in enumerate(reversed(a)))


def plain(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


names = {}  # season -> plain family name -> code
for y in range(2018, 2026):
    tree = g.tree(str(y))
    want = {p: b for p, b in tree.items() if p.endswith(("Race/drivers.json", "Sprint/drivers.json"))}
    for _, body in g.read_many(str(y), want):
        for d in json.loads(body)["drivers"]:
            if d.get("ln"):
                names.setdefault(y, {})[plain(d["ln"])] = d["driver"]
known = {k: v for y in names for k, v in names[y].items()} | {"zhou": "ZHO", "guanyuzhou": "ZHO", "hulkenberg": "HUL", "perez": "PER", "sainz": "SAI", "sainzjr": "SAI"}


def code(full, y, here):
    """Driver code from a printed name, among the drivers of this session."""
    p = plain(full)
    hit = {c for n, c in known.items() if len(n) > 2 and n in p and c in here}
    if p.startswith("michaelschumacher") or p.startswith("mickschumacher"):
        hit = {"MSC"}
    return hit.pop() if len(hit) == 1 else None


rows, compared, unread = [], {}, {}


def note(kind, where, drv, lap, ours, theirs):
    rows.append(dict(check=kind, race=where, driver=drv, lap=lap, ours=ours, official=theirs))


def count(kind, where, n=1):
    compared[(kind, where)] = compared.get((kind, where), 0) + n


for (y, ev, se), L in laps.groupby(["year", "event", "session"]):
    key = "race_classification" if se == "Race" else "sprint_classification"
    tabs = fia.get(f"{y}/{ev}", {}).get(key)
    where = f"{y}/{ev}" + ("" if se == "Race" else " (sprint)")
    if not tabs:
        unread[where] = "no FIA table"
        continue
    tabs = {re.sub(r"^RACE ?- ?", "", k).replace("_", " ").replace(" - ", " "): v for k, v in tabs.items()}
    here = set(L.drv)
    R = res[(res.year == y) & (res.event == ev) & (res.session == se)].set_index("drv")
    official = []
    for r in tabs.get("CLASSIFICATION", []):
        c = code(r["driver"], y, here)
        n = int(r["laps"]) if str(r.get("laps", "")).isdigit() else None
        if c is None or n is None:
            if n:
                unread[f"{where} {r['driver']}"] = "driver not matched"
            continue
        official.append((c, n, r["pos"], secs(r.get("time"))))
        count("laps completed", where)
        mine = int(R.laps.get(c, 0))
        if mine != n:
            note("laps completed", where, c, None, mine, n)
    classified = [c for c, _, p, _ in official if str(p).isdigit() and c in R.index]
    ours = [c for c in R.index if c in classified]
    # Time penalties added after the race are in the official time and not in ours. With them added, does the order agree?
    began = L[L.lap == 1].lST.min()
    added = {c: round(tm - (R.crossed[c] - began)) for c, _, _, tm in official if tm and tm > 600 and c in R.index}
    added = {c: v for c, v in added.items() if 3 <= v <= 120}
    fixed = sorted(classified, key=lambda c: (-R.laps[c], R.crossed[c] + added.get(c, 0)))
    # Disqualified cars are printed last without a time. Without them, does the order agree?
    out = {c for c, n, _, tm in official if not tm and n >= max(x[1] for x in official) - 1 and c in classified[-4:]} if official else set()
    after = [c for c in fixed if c not in out] == [c for c in classified if c not in out]
    for i, c in enumerate(classified):
        count("finishing order", where)
        if ours[i] != c:
            why = " (time penalty after the race)" if fixed == classified or (fixed[i] == c and not out) else " (disqualification)" if out and after else ""
            note("finishing order" + why, where, c, None, ours.index(c) + 1, i + 1)
    for r in tabs.get("FASTEST LAPS", []):
        c, tm = code(r["driver"], y, here), secs(r.get("laptime") or r.get("lap_time"))
        if c and tm and str(r["lap"]).isdigit():
            q = L[(L.drv == c) & L.time.notna()]
            count("fastest lap time", where)
            count("fastest lap number", where)
            if q.empty or abs(q.time.min() - tm) > 0.0015:
                note("fastest lap time", where, c, int(r["lap"]), None if q.empty else round(float(q.time.min()), 3), tm)
            elif int(r["lap"]) not in set(q.lap[q.time == q.time.min()]):
                note("fastest lap number", where, c, int(r["lap"]), int(q.lap[q.time.idxmin()]), int(r["lap"]))
    P = pits[(pits.year == y) & (pits.event == ev) & (pits.session == se)]
    seen = set()
    for r in tabs.get("PIT STOP DETAIL", []):
        c = code(r["driver"], y, here)
        if not c or not str(r["lap"]).isdigit():
            continue
        lap, dur = int(r["lap"]), secs(r["duration"])
        m = P[(P.drv == c) & (P.lap == lap)]
        count("pit stop lap", where)
        if m.empty:
            note("pit stop lap", where, c, lap, "no stop", f"stop of {r['duration']}")
            continue
        seen.add((c, lap))
        if dur and pd.notna(m.seconds.iloc[0]) and dur < 600:
            count("pit lane time", where)
            if abs(m.seconds.iloc[0] - dur) > 0.5:
                note("pit lane time", where, c, lap, round(float(m.seconds.iloc[0]), 1), dur)
    if tabs.get("PIT STOP DETAIL"):
        for r in P[P.kind == "stop"].itertuples():
            if (r.drv, r.lap) not in seen:
                note("pit stop lap", where, r.drv, int(r.lap), f"stop of {r.seconds:.1f}", "no stop")

    elif tabs.get("PIT STOP SUMMARY"):  # before 2024 the FIA pages give only the number of stops and the total time
        for r in tabs["PIT STOP SUMMARY"]:
            c = code(r.get("driver", ""), y, here)
            if not c or not str(r.get("stops", "")).isdigit():
                continue
            mine = P[(P.drv == c) & (P.kind != "no exit recorded")]
            if len(mine) != int(r["stops"]):  # the FIA pages count a drive through the pit lane behind the safety car in some races only
                mine = mine[mine.kind != "led through"]
            count("number of stops", where)
            if len(mine) != int(r["stops"]):
                note("number of stops", where, c, None, len(mine), int(r["stops"]))
            elif len(mine) and mine.seconds.notna().all() and secs(r["total_time"]):
                count("total pit lane time", where)
                if abs(mine.seconds.sum() - secs(r["total_time"])) > 0.5 * len(mine):
                    note("total pit lane time", where, c, None, round(float(mine.seconds.sum()), 1), secs(r["total_time"]))

for f in sorted(REF.glob("laps-*.json")):
    y, ev = re.match(r"laps-(\d{4})-(.*)", f.stem).groups()
    where = f"{y}/{ev}"
    L = laps[(laps.year == int(y)) & (laps.event == ev) & (laps.session == "Race") & laps.finished].set_index(["drv", "lap"])
    got = set()
    for c, lap, tm, pos in json.loads(f.read_text()):
        got.add((c, lap))
        count("lap time", where)
        count("position each lap", where)
        if (c, lap) not in L.index:
            note("lap time", where, c, lap, "no lap", secs(tm))
            continue
        m = L.loc[(c, lap)]
        if not abs(m.time - secs(tm)) <= 0.0015:
            note("lap time", where, c, lap, None if pd.isna(m.time) else round(float(m.time), 3), secs(tm))
        if m.pos != pos:
            note("position each lap", where, c, lap, None if pd.isna(m.pos) else int(m.pos), pos)
    for c, lap in sorted(set(L.index) - got):
        note("lap time", where, c, int(lap), None if pd.isna(L.time[(c, lap)]) else round(float(L.time[(c, lap)]), 3), "no lap")

bad = pd.DataFrame(rows)
bad.to_csv(g.ROOT / "results" / "table_mismatches.csv", index=False, encoding="utf-8")
C = pd.Series(compared)
out = {"all": {}, "examples": {}, "not_compared": unread}
for kind in dict.fromkeys(k for k, _ in compared):
    q = bad[bad.check == kind]
    why = {w: int((bad.check == f"{kind} ({w})").sum()) for w in ("time penalty after the race", "disqualification")}
    out["all"][kind] = dict(sessions=len(C[kind]), compared=int(C[kind].sum()), mismatches=len(q), sessions_with_mismatch=int(q.race.nunique()), **({"explained": why} if any(why.values()) else {}))
    out["examples"][kind] = {e: dict(compared=int(C[kind].get(e, 0)), mismatches=int((q.race == e).sum())) for e in EXAMPLES}
(g.ROOT / "results" / "table_checks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out["all"], indent=1))
print(json.dumps(out["examples"]))
print("not compared:", len(unread), list(unread.items())[:25])
print(bad[bad.race.isin(EXAMPLES)].to_string())
for k, q in bad.groupby("check"):
    print("\n", k, len(q), "in", q.race.nunique(), "sessions, most in", q.groupby("race").size().sort_values(ascending=False).head(6).to_dict())
    print(q.sample(min(6, len(q)), random_state=0).drop(columns="check").to_string())
