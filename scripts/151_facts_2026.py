"""The 18 features that were not in the locked test, held against facts of 2026. The rules are in DECISIONS.md, 2026-12-30, and were written before any result.

    python scripts/150_site_races.py facts           the one run on 2026, in the copy of that season. Writes results/facts_2026.json
    python scripts/151_facts_2026.py 2025 [name]     the same program on 2025, to find mistakes in it. Printed and not saved

These are checks against facts, not a second locked test. No verdict of that test changes, and nothing is chosen here.
"""

import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
if len(sys.argv) > 1 and sys.argv[1].isdigit():
    os.environ["FACTS_OF"] = sys.argv[1]  # the processes started below have other arguments
YEAR, NAMES = int(os.environ.get("FACTS_OF", 2026)), sys.argv[2:]
sys.argv = [sys.argv[0], "check"]  # the older checks read their own arguments when they are loaded
from f1ri import f1db as F1
from f1ri import form as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import limits as T
from f1ri import pace as P
from f1ri import perfect as Q
from f1ri import rain as R
from f1ri import report as W
from f1ri import safety as Z
from f1ri import season as N
from f1ri import steward as S
from f1ri import text as t

ROUNDS, LEAST = 10_000, 10
X, O, U = (importlib.import_module(m) for m in ("82_chain_checks", "130_round2_part3", "120_round2_part2"))
K1, K2 = (importlib.import_module(m) for m in ("51_compare_checks", "131_round2_own_speed"))
SHARED, REF, TABLES = g.DATA / "shared", g.DATA / "reference", g.DATA / "tables"
CHOSEN = json.loads((g.ROOT / "results" / "round2_part3_choices.json").read_text(encoding="utf-8"))
U.LAST, U.OF_APP = YEAR, set()  # the older checks leave out the races of the app, and here every race counts


def ref(name):
    return json.loads((REF / f"{name}.json").read_text(encoding="utf-8"))


def ranged(v, digits=4):
    """The average of one figure for each case, with its 95% range from drawing whole cases again."""
    return O.ranged(v, digits)


def pooled_range(d, by, top, below=None, digits=4):
    """A share over all cases, with its 95% range from drawing whole groups again."""
    q = d.assign(n=1.0).groupby(by)[[top, below or "n"]].sum().to_numpy(float)
    v = q[np.random.default_rng(0).integers(0, len(q), (ROUNDS, len(q)))].sum(1)
    s = v[:, 0] / v[:, 1]
    return dict(value=round(float(q[:, 0].sum() / q[:, 1].sum()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)),
                    digits), cases=int(len(d)), groups=len(q))


def answer(cases, ok):
    """Three of the four answers. The fourth, that there is no fact, is given by the rules and not by a result."""
    return "too few to tell" if cases < LEAST else "agrees" if ok else "does not agree"


def laps(session="Race"):
    d = pd.read_parquet(SHARED / "laps.parquet")
    return d[(d.year == YEAR) & (d.session == session)]


def races():
    return {e: d.reset_index(drop=True) for e, d in laps().groupby("event")}


def dry():
    d = pd.read_parquet(SHARED / "season_pace.parquet")
    d = d[d.year == YEAR]
    return set(d[~d.wet].event)


def good_points():
    """List B: the middle saved lap misses at most 5% of its speed readings, and the length of the circuit is right within 2%."""
    file = g.ROOT / "results" / "circuits.json" if YEAR <= 2025 else g.DATA.parent / "calendar" / "circuits.json"
    d = json.loads(file.read_text(encoding="utf-8"))
    off = {x["id"]: x["difference_%"] for x in d} if YEAR <= 2025 else {k: x["off_percent"] for k, x in d.items() if "off_percent" in x}  # Monaco 2026 has no positions, so no outline
    out, left = [], {}
    for y, e in O.files([YEAR]):
        miss = float(np.median(np.isnan(O.V.unpack(np.load(g.DATA / "points" / str(y) / f"{e}.npz")["points"])[:, :, 0]).mean(1)))
        long = off.get(f"{y}-{e.replace('-grand-prix', '')}")
        if miss <= 0.05 and (long is None or abs(long) <= 2):
            out.append(e)
        else:
            left[e] = dict(missing_percent=round(100 * miss, 1), length_off_percent=long)
    return out, left


def in_app():
    """List C: the races of this season that the app shows."""
    return [r["id"] for r in L.races("replay_races") if r["year"] == YEAR]


# --- The 18 checks ------------------------------------------------------------------------------------------------------------------

def consistency():
    x = S.table(pd.read_parquet(TABLES / "incidents.parquet"), pd.read_parquet(TABLES / "features.parquet"))
    scale, rows, few = S.scales(x[x.year < YEAR]), [], 0
    for r in x[x.year == YEAR].itertuples():
        past = x[(x.note_time < r.note_time) & (x.weekend != r.weekend) & (x.offence == r.offence)]
        if len(past) <= S.NEAREST:
            few += 1
            continue
        rows.append(dict(weekend=r.weekend, near=(S.similar(r, x, scale).penalty == r.penalty).mean(), older=(past.penalty == r.penalty).mean()))
    d = pd.DataFrame(rows)
    gain = pooled_range(d.assign(gain=d.near - d.older), "weekend", "gain")
    return dict(answer=answer(len(d), gain["low"] > 0), cases=len(d), too_few_older_cases=few, similar_share=round(float(d.near.mean()), 4), any_share=round(float(d.older.mean()), 4), better_by=gain)


def teammates():
    good, _ = good_points()
    w = float(CHOSEN["teammates"]["page_now"])
    d = pd.concat(O.pooled(O.mates_race, [(YEAR, e) for e in good]), ignore_index=True)
    d = d[d.groupby("pair")["race"].transform("size") >= 10]
    m = d.groupby("pair")[[0.0, w]].mean()
    gain = ranged(m[0.0] - m[w])
    return dict(answer=answer(len(m), gain["low"] > 0), cases=len(m), values=len(d), races=len(good), miss_s=round(float(m[w].mean()), 4), even_s=round(float(m[0.0].mean()), 4), better_by=gain)


def stints(job):
    """The left-out stints of one race, with the real average from the lap times that Jolpica publishes."""
    e, d, chart = job
    out = P.left_out_stints(d, **P.SETTINGS)
    if out.empty:
        return None
    q = L.with_traffic(d)
    q = q[q.clean & q.compound.notna()]
    n, theirs, real = q.groupby(["drv", "stint"]).size(), {(c, lap): v for c, lap, v, _ in chart}, []
    for r in out.itertuples():
        last = n.loc[r.drv][n.loc[r.drv] >= 5].index.max()
        which = q[(q.drv == r.drv) & (q.stint == last)].lap
        assert len(which) == r.laps, (e, r.drv)
        v = [seconds(theirs.get((r.drv, int(k)))) for k in which]
        real.append(np.nan if any(x is None for x in v) else float(np.mean(v)))
    out["published"] = real
    return out.assign(race=e)


def seconds(x):
    if x is None:
        return None
    return float(sum(float(p) * 60**i for i, p in enumerate(reversed(str(x).split(":")))))


def pace():
    ok = dry()
    d = pd.concat(O.pooled(stints, [(e, q, ref(f"laps-{YEAR}-{e}")) for e, q in races().items() if e in ok]), ignore_index=True)
    lost, d = int(d.published.isna().sum()), d[d.published.notna()]
    m = pd.DataFrame({k: (d[k] - d.published).abs() for k in ("model", "plain", "moved")}).groupby(d.race).mean()
    gain = {k: ranged(m[k] - m.model) for k in ("plain", "moved")}
    return dict(answer=answer(len(m), all(v["low"] > 0 for v in gain.values())), cases=len(m), stints=len(d), stints_without_a_published_time=lost,
                    miss_s={k: round(float(v), 4) for k, v in m.mean().items()},
                better_than=gain, largest_difference_of_the_two_sources_s=round(float((d.real - d.published).abs().max()), 4))


def from_the_pit_lane():
    """Cars that started from the pit lane, by F1DB. They are not on the FIA's grid, while Jolpica gives them the last places."""
    codes, out = F1.codes(), set()
    for race in F1.season(YEAR):
        out |= {(race["event"], codes.get((YEAR, c["driverId"]))) for c in race["race"] if c.get("gridPosition") == "PL"}
    return out


def racecraft():
    grids, published, starts, first, no_list = X.grids(), ref(f"results-{YEAR}"), [], [], []
    for e, d in races().items():
        first.append(Z.published(d, 1, X.published(YEAR, e)))
        if (YEAR, e) not in grids:
            no_list.append(e)
            continue
        theirs = {c["code"]: int(c["grid"]) for c in published[e]["cars"] if int(c["grid"] or 0) > 0}
        starts += [dict(race=e, drv=c, ours=grids[YEAR, e].get(c), theirs=n) for c, n in theirs.items()]
    s = pd.DataFrame(starts)
    pit = from_the_pit_lane()
    lane = pd.Series([pd.isna(r.ours) and (r.race, r.drv) in pit for r in s.itertuples()])
    same, right, cars = (s.ours == s.theirs) | lane, sum(a for a, _ in first), sum(b for _, b in first)
    share = dict(starting_places=round(float(same.mean()), 4), after_lap_1=round(right / cars, 4))
    return dict(answer=answer(len(s) + cars, min(share.values()) >= 0.995), cases=len(s) + cars, share=share, starting_places=[int(same.sum()), len(s)], after_lap_1=[right, cars],
                from_the_pit_lane_in_both=int(lane.sum()), races_without_a_readable_list=no_list,
                differ=[[r.race, r.drv, None if pd.isna(r.ours) else int(r.ours), r.theirs] for r in s[~same].itertuples()])


def pressure():
    same, rows = [], []
    for e, d in races().items():
        q = L.with_traffic(d)
        q["behind_s"] = (q.lST.shift(-1) - q.lST).fillna(np.inf)  # as in form.race_rows
        f = P.fit(d)
        if f is None:
            continue
        ours = {(r.drv, int(r.lap)): r.behind_s < F.CLOSE for r in q.itertuples()}
        chart = pd.DataFrame(ref(f"laps-{YEAR}-{e}"), columns=["drv", "lap", "time", "pos"]).sort_values(["drv", "lap"])
        chart["end"] = chart.time.map(seconds).groupby(chart.drv).cumsum()  # every car's clock starts with the race
        begin = chart.assign(lap=chart.lap + 1).sort_values("end")
        behind = {(r.drv, int(r.lap)): v < F.CLOSE for r, v in zip(begin.itertuples(), (begin.end.shift(-1) - begin.end).fillna(np.inf))}
        same += [dict(race=e, ours=bool(ours[k]), theirs=bool(behind[k])) for k in zip(f["d"].drv, f["d"].lap.astype(int)) if k in ours and k in behind]
    s = pd.DataFrame(same)
    share = float((s.ours == s.theirs).mean())
    c, kinds = pd.read_parquet(SHARED / "form_change.parquet"), {}
    for k in F.KINDS:
        old, now = c[(c.kind == k) & (c.year < YEAR)], c[(c.kind == k) & (c.year == YEAR)]
        rows = []
        for r in now.itertuples():
            field, own = F.expected_change(old, r.drv)
            rows.append(dict(race=r.event, no_change=abs(r.change), field=abs(r.change - field), driver=abs(r.change - own)))
        if not rows:
            kinds[k] = dict(races=0, answer="too few to tell")
            continue
        m = pd.DataFrame(rows).groupby("race")[["no_change", "field", "driver"]].mean()
        gain = {n: ranged(m[n] - m.driver) for n in ("no_change", "field")}
        kinds[k] = dict(races=len(m), figures=len(rows), miss_s={n: round(float(v), 4) for n, v in m.mean().items()}, better_than=gain, answer=answer(len(m), all(v["low"] > 0 for v in gain.values())))
    closed = s[s.ours | s.theirs]
    return dict(answer=answer(len(s), share >= 0.95 and any(v["answer"] == "agrees" for v in kinds.values())), cases=len(s),
                behind=dict(same_share=round(share, 4), laps=len(s), close_in_one_of_them=len(closed), of_these_same=int((closed.ours == closed.theirs).sum())), kinds=kinds)


def strengths():
    good, _ = good_points()
    d = [r for r in K1.trap(YEAR) if r["event"] in good]
    v = ranged([r["agree"] for r in d])
    return dict(answer=answer(len(d), v["low"] > 0), cases=len(d), agrees=v, middle_gap_kmh=round(float(np.median([r["gap"] for r in d])), 1))


def quali_documents():
    """Event and car number: the times of every part of qualifying in the FIA's final classifications.
    The place says how many times a row must have. A row with fewer, and without a word such as DNF, lost a cell when the document was read. It is left out and counted."""
    tree, out, lost = g.tree("DDocs"), {}, []
    docs = {p: b for p, b in tree.items() if re.fullmatch(rf"extracted/{YEAR}/[^/]+/final-qualifying-classification\.md", p)}
    g.fetch("DDocs", list(docs.values()))
    second = 15 if YEAR <= 2025 else 16  # cars in the second part
    time = r"\b(\d):(\d\d\.\d{3})\b"
    for p, b in g.read_many("DDocs", docs):
        e, text, rows = t.event_key(YEAR, p.split("/")[2]), b.decode("utf-8", "ignore"), []
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("|") and len(cells) >= 4 and re.fullmatch(r"\d{1,2}", cells[1]) and "KM/H" not in line:
                rows.append((int(cells[0]) if cells[0].isdigit() else 99, int(cells[1]), line, re.findall(time, line)))
        if not rows:  # one line of names and a table whose columns are cut in the middle of a time, read as in 71_driver_checks.py
            cars = re.findall(r"(?<![\d.])(\d{1,2}) (\d{1,2}) [^\W\d_][\w'’.-]* (?:[^\W\d_][\w'’.-]* )?[^\W\d_]{3,}", text)
            lines = [x for x in text.splitlines() if x.startswith("|") and "---" not in x]
            if len(cars) == len(lines):
                rows = [(int(place), int(n), x, re.findall(time, x.strip().strip("|").replace(" | ", ""))) for (place, n), x in zip(cars, lines)]
        for place, n, line, found in rows:
            times = [60 * int(m) + float(x) for m, x in found]
            if len(times) < (3 if place <= 10 else 2 if place <= second else 1) and not (re.search(r"\bDN[FS]\b|\bDQ\b", line) or not times):
                lost.append([e, n])
            elif times:
                out[e, n] = times[:3]
    return out, lost


def quali_from_documents():
    """The same as a table. A document that was not read well is left out: fewer than 80% of its best times within a second of the timing feed."""
    names = pd.concat([d.drop_duplicates("drv")[["event", "drv", "dNum", "team"]] for d in races().values()])
    who, dates = {(r.event, int(r.dNum)): (r.drv, r.team) for r in names.itertuples()}, pd.read_parquet(SHARED / "season_cars.parquet")
    dates, (times, _) = dates[dates.year == YEAR].drop_duplicates("event").set_index("event").date, quali_documents()
    out = [dict(year=YEAR, event=e, date=dates[e], drv=who[e, n][0], team=who[e, n][1], part=i + 1, time=v) for (e, n), q in times.items() if (e, n) in who for i, v in enumerate(q)]
    d, feed = pd.DataFrame(out), pd.read_parquet(SHARED / "season_sectors.parquet")
    best = d.groupby(["event", "drv"]).time.min().reset_index().merge(feed[feed.year == YEAR][["event", "drv", "time"]], on=["event", "drv"], suffixes=("", "_feed"))
    ok = ((best.time - best.time_feed).abs() <= 1).groupby(best.event).mean()
    bad = sorted(set(races()) - set(ok[ok >= 0.8].index))
    return d[~d.event.isin(bad)].reset_index(drop=True), bad


def upgrades():
    def one(name):
        d = pd.read_parquet(SHARED / f"season_{name}.parquet")
        return d[d.year <= YEAR].reset_index(drop=True)

    circuits, level = N.Circuits(one("circuits")), N.race_level(one("pace"))
    times, bad = quali_from_documents()
    done, quali = N.without_circuit(level[level.year == YEAR], circuits), N.without_circuit(N.qualifying_level(times), circuits)
    rows = []
    for team, m in done.groupby("team"):
        m = m.sort_values("date")
        v = m.v.to_numpy(float)
        if not N.enough(len(v)):
            continue
        k, chance, q = len(v) // 2, N.chance_of(v, "step", 2000), quali[quali.team == team]  # the page compares the two halves of the season
        day = m.date.iloc[k]
        rows.append(dict(team=team, reported=bool(chance <= N.SURE), chance=round(float(chance), 4), race=round(float(v[k:].mean() - v[:k].mean()), 3),
                         qualifying=round(float(q.v[q.date >= day].mean() - q.v[q.date < day].mean()), 3)))
    r = [x for x in rows if x["reported"]]
    same = [float(np.sign(x["race"]) == np.sign(x["qualifying"])) for x in r]
    v = ranged(same) if same else None
    return dict(answer=answer(len(r), bool(v) and v["low"] > 0.5), cases=len(r), same_way=int(sum(same)), share=v, teams=len(rows), all_teams=rows, documents_not_readable=bad)


def replay():
    checks, out = {}, {}
    for i in in_app():
        if YEAR <= 2025:
            c = json.loads((g.ROOT / "results" / "replay_checks.json").read_text(encoding="utf-8"))[i]["published_positions"]
            checks[i] = dict(places_wrong_percent=100 * c["wrong"] / c["positions"], flag_order_as_published=None, places=c["positions"])
        else:
            folder = g.DATA.parents[1] / "done" / i
            c = json.loads((folder / "checks.json").read_text(encoding="utf-8"))
            checks[i] = c | dict(places=json.loads((folder / "replay_checks.json").read_text(encoding="utf-8"))[i]["published_positions"]["positions"])
        d = K2.drawn_check(i)
        a, b = d["drawn"]["nine_of_ten_within_m"], d["even"]["nine_of_ten_within_m"]
        out[i] = dict(places=checks[i]["places"], places_wrong_percent=round(checks[i]["places_wrong_percent"], 2), flag_order_right=checks[i]["flag_order_as_published"],
                      laps=d["laps"], middle_m=d["drawn"]["middle_m"], nine_of_ten_within_m=a, one_speed_nine_of_ten_within_m=b,
                      ok=checks[i]["places_wrong_percent"] <= 0.5 and checks[i]["flag_order_as_published"] is not False and a <= 50 and a < b)
        print(i, out[i], flush=True)
    return dict(answer="agrees" if out and all(v["ok"] for v in out.values()) else "does not agree", cases=sum(v["places"] for v in out.values()), races=out)


def report():
    rows, tables = [], W.tables()
    for race in F1.season(YEAR):
        e, d = race["event"], W.record(YEAR, race["event"])
        if d is None:
            continue
        r = W.Report(dict(record=d))
        W.basics(r)
        cars = ref(f"results-{YEAR}")[e]["cars"]
        by, ids = {c["place"]: c for c in cars}, {c["id"]: c["code"] for c in cars}
        leader, mine, w = {lap: c for c, lap, _, pos in ref(f"laps-{YEAR}-{e}") if pos == 1}, {i + 1: c for i, c in enumerate(d["leader"])}, d["podium"][0]["code"]
        rows.append(dict(race=e, winner=w == by["1"]["code"], podium=[x["code"] for x in d["podium"]] == [by[k]["code"] for k in "123"], grid=(d["podium"][0]["grid"] or 0) == int(by["1"]["grid"]),
                         leader_laps=len(leader), leader_right=sum(mine.get(k) == c for k, c in leader.items()),
                         untraced=len(W.check(r.sentences, r.files)), numbers=sum(len(s["facts"]) for s in r.sentences),
                         stops=sorted(x["lap"] for x in d["winner_tyres"]["stops"] + d["winner_tyres"]["stopped_race"]) ==
                         sorted(lap for who, lap in ref(f"stops-{YEAR}")[e] if ids.get(who) == w)))
    assert tables
    d = pd.DataFrame(rows)
    share = float(d.leader_right.sum() / d.leader_laps.sum())
    ok = bool(d.winner.all() and d.podium.all() and d.grid.all() and share >= 0.99 and d.untraced.sum() == 0)
    return dict(answer=answer(len(d), ok), cases=len(d), winners=int(d.winner.sum()), podiums=int(d.podium.sum()), starting_places=int(d.grid.sum()),
                    leaders=dict(right=int(d.leader_right.sum()), laps=int(d.leader_laps.sum()),
                share=round(share, 4)), numbers=int(d.numbers.sum()), numbers_without_a_source=int(d.untraced.sum()), winners_stops_same=int(d.stops.sum()),
                differ=[r["race"] for r in rows if not (r["winner"] and r["podium"] and r["grid"] and r["untraced"] == 0)],
                stops_differ=[r["race"] for r in rows if not r["stops"]])


def limits():
    d = T.from_messages(pd.read_parquet(TABLES / "rcm.parquet"))
    d = d[d.year == YEAR].copy()
    d["key"] = [t.event_key(YEAR, e) for e in d.event]
    tree, lists, unread = g.tree("DDocs"), [], []
    paths = {p: b for p, b in tree.items() if p.startswith(f"extracted/{YEAR}/") and "deleted-lap" in p and p.endswith(".md") and not re.search("yellow|flag", p)}
    g.fetch("DDocs", list(paths.values()))
    for p, body in g.read_many("DDocs", paths):
        session, rows = T.from_list(body.decode("utf-8", "ignore"))
        if not rows or not session:
            unread.append("/".join(p.split("/")[2:]))
        elif T.NAMES.get(session, session) in ("Qualifying", "Sprint", "Sprint Qualifying", "Race"):
            lists.append((YEAR, t.event_key(YEAR, p.split("/")[2]), session, rows))
    a = T.against_lists(d, lists)
    listed, both = int(a.listed.sum()), int(a.both.sum())
    return dict(answer=answer(listed, both / listed >= 0.95), cases=listed, found=both, share=round(both / listed, 4), sessions=len(a),
                    only_in_messages=int(a.only_messages.map(len).sum()), lists_not_readable=len(unread),
                missing=[[r.key, r.session, r.listed - r.both] for r in a.itertuples() if r.listed > r.both])


def ghost():
    good, _ = good_points()
    w = float(CHOSEN["ghost"]["page_now"])
    d = pd.DataFrame(O.pooled(O.ghost_race, [(YEAR, e) for e in good]))
    gain = ranged(d[0.0] - d[w])
    return dict(answer=answer(len(d), gain["low"] > 0), cases=len(d), laps=int(d.laps.sum()), miss_s=round(float(d[w].mean()), 4), usual_lap_s=round(float(d[0.0].mean()), 4), better_by=gain)


def perfect():
    gone = T.from_messages(pd.read_parquet(TABLES / "rcm.parquet"))
    gone = gone[gone.year == YEAR]
    gone = {(t.event_key(YEAR, r.event), r.session, int(r.car)) for r in gone.itertuples()}
    rows, (times, lost) = [], quali_documents()
    official = {k: round(min(v), 3) for k, v in times.items()}
    quali, race = Q.session_laps(YEAR, "Qualifying"), Q.on_track(laps())
    unread = sorted(set(races()) - {e for e, _ in official})
    for session, table in (("Qualifying", quali), ("Race", race)):
        for (e, n), v in table.groupby(["event", pd.to_numeric(table.dNum)]):
            b = Q.best(v)
            if b is None or (e, session, int(n)) in gone:
                continue
            if session == "Qualifying":
                real = official.get((e, int(n)))
            else:
                chart = [seconds(x[2]) for x in ref(f"laps-{YEAR}-{e}") if x[0] == v.drv.iloc[0]]
                real = min(chart) if chart else None
            if real is not None:
                rows.append(dict(session=session, race=e, drv=v.drv.iloc[0], ours=b["real"], theirs=real, same=abs(b["real"] - real) < 0.0005))
    d = pd.DataFrame(rows)
    own = {i: K2.sector_check(i) for i in in_app()}
    ok = {i: v["off_s"] <= 0.1 and v["nine_of_ten_within_s"] <= 0.2 for i, v in own.items()}
    share = d.groupby("session").same.mean()
    return dict(answer=answer(len(d), float(d.same.mean()) >= 0.99 and all(ok.values())), cases=len(d), best_laps=dict(same=int(d.same.sum()),
                    share=round(float(d.same.mean()), 4), by_session={k: round(float(v), 4) for k, v in share.items()}),
                documents_not_readable=unread, rows_that_lost_a_cell=len(lost),
                differ=[[r.session, r.race, r.drv, round(r.ours, 3), round(r.theirs, 3)] for r in d[~d.same].itertuples()], sectors=own, sectors_ok=ok)


def setup():
    s = U.settled("setup")
    d, _ = U.leans(s["spread"])
    d, w = d[d.year == YEAR], s["setting"]["straights"]
    a = {k: U.agreement(d, w * d.straight - (1 - w) * d.corner, k) for k in ("official", "v_trap", "v_slow")}
    v = {k: ranged(x) for k, x in a.items()}
    return dict(answer=answer(v["official"]["cases"], v["official"]["low"] > 0), cases=v["official"]["cases"], agrees=v["official"], with_the_speed_trap=v["v_trap"], with_the_slow_sector=v["v_slow"])


def node(what, *more):
    f = g.DATA / "shared" / f"facts-{what}-{YEAR}.json"
    subprocess.run(["node", str(HERE / "151_facts_2026.mjs"), what, str(YEAR), str(g.DATA), str(f), *more], check=True, stdin=subprocess.DEVNULL)
    return json.loads(f.read_text(encoding="utf-8"))


def strategist():
    d = pd.DataFrame(node("game", str((g.DATA if YEAR <= 2025 else g.DATA.parents[2] / "locked" / str(YEAR)) / "strategy")))  # the same files as in the locked test, only read
    d["miss"], d["keep"], d["held"] = (d.place - d.real).abs(), (d.before - d.real).abs(), ((d.low <= d.real) & (d.real <= d.high)).astype(float)
    m = d.groupby("race")[["miss", "keep", "held"]].mean()
    gain, held = ranged(m.keep - m.miss), float(d.held.mean())
    return dict(answer=answer(len(m), gain["low"] > 0 and held >= 0.8), cases=len(m), finishers=len(d), miss_places=round(float(m.miss.mean()), 3),
                    keeping_the_places=round(float(m.keep.mean()), 3), better_by=gain,
                range_holds=round(held, 4))


def safety():
    tyres, rows = pd.read_parquet(SHARED / "pit_stops.parquet"), []
    for e, d in races().items():
        changes, theirs = tyres[(tyres.year == YEAR) & (tyres.event == e) & (tyres.session == "Race")], X.published(YEAR, e)
        for p in Z.periods(d):
            for n in (p["before"], Z.end_of(d, p, changes)):
                a, b = Z.published(d, n, theirs)
                rows.append(dict(race=e, lap=int(n), same=a, places=b))
    d = pd.DataFrame(rows)
    share = float(d.same.sum() / d.places.sum())
    return dict(answer=answer(int(d.places.sum()), share >= 0.99), cases=int(d.places.sum()), same=int(d.same.sum()), share=round(share, 4), periods=len(d) // 2, races=int(d.race.nunique()),
                differ=[[r.race, r.lap, int(r.places - r.same)] for r in d[d.same < d.places].itertuples()])


def rain():
    s, each, stops = U.settled("rain")["setting"], [], [0, 0]
    tyres, published, results = pd.read_parquet(SHARED / "pit_stops.parquet"), ref(f"stops-{YEAR}"), ref(f"results-{YEAR}")
    for e, q in races().items():
        if (R.tyre(q.compound) != "S").sum() < 20:
            continue
        r = R.held_out(q, clear=s["clear"], behind=s["behind"])
        each.append(dict(race=e, changes=len(R.changes(q)), measured=int(r["at"].nunique()) if len(r) else 0, pairs=len(r), right=round(float((r.says == r.real).mean()), 4) if len(r) else None,
                         most=round(float((r.most == r.real).mean()), 4) if len(r) else None))
        ids = {c["id"]: c["code"] for c in results[e]["cars"]}
        theirs = {(ids.get(a), n) for a, n in published[e]}
        mine = tyres[(tyres.year == YEAR) & (tyres.event == e) & (tyres.session == "Race") & (tyres.kind == "stop") & tyres.changed]
        stops[0] += sum((r.drv, int(r.lap)) in theirs for r in mine.itertuples())
        stops[1] += len(mine)
    m, n = [r for r in each if r["pairs"]], sum(r["measured"] for r in each)
    gain = ranged([r["right"] - r["most"] for r in m]) if m else None
    return dict(answer=answer(n, bool(gain) and gain["low"] > 0), cases=n, races_with_both_kinds=len(each), races_measured=len(m), pairs=sum(r["pairs"] for r in m),
                    right=ranged([r["right"] for r in m]) if m else None,
                most_used=ranged([r["most"] for r in m]) if m else None, better_by=gain, stops_same=stops, each=each)


def season():
    tree = g.tree("DDocs")
    docs = {p: b for p, b in tree.items() if re.match(rf"extracted/{YEAR}/abu-dhabi-grand-prix/.*championship.points.*\.md$", p)}
    if YEAR <= 2025:
        o = ref("official")[str(YEAR)]
        table = dict(drivers=o["drivers"], teams=o["teams"])
    else:
        g.fetch("DDocs", list(docs.values()))
        assert len(docs) == 1, sorted(docs)  # one document, so it is the last form of it
        text, table, now = dict(g.read_many("DDocs", docs)).popitem()[1].decode("utf-8"), dict(drivers=[], teams=[]), "drivers"
        for line in text.splitlines():
            if line.startswith("Constructors"):
                now = "teams"
            if m := re.match(r"\| *(?:\d+|NC|-)? *\| *([^|]+?) *\| *(\d[\d.]*) *\|", line):
                table[now].append([m[1], float(m[2])])
    f = g.DATA / "shared" / f"facts-official-{YEAR}.json"
    f.write_text(json.dumps(table), encoding="utf-8")
    d = node("standings", str(f))
    wrong = d["drivers"] + d["teams"]
    return dict(answer="agrees" if d["rows"] and not wrong else "does not agree", cases=d["rows"], drivers=len(table["drivers"]), teams=len(table["teams"]),
                    wrong=len(wrong), differ=wrong, without_the_real_points_rules_wrong=d["simple"])


def ask():
    d = node("ask")
    n = pd.DataFrame(d)
    right, wrong, base = int((n.result == "right").sum()), int((n.result == "wrong").sum()), int(n.baseline.sum())
    return dict(answer=answer(len(n), right > base and wrong <= 0.05 * len(n)), cases=len(n), right=right, wrong=wrong, cannot=int((n.result == "cannot").sum()), best_word_match_right=base,
                races=int(n.race.nunique()), not_right=[r for r in d if r["result"] != "right"])


CHECKS = dict(consistency=consistency, teammates=teammates, pace=pace, racecraft=racecraft, pressure=pressure, strengths=strengths, upgrades=upgrades, replay=replay,
                ask=ask, report=report, limits=limits,
              ghost=ghost, perfect=perfect, setup=setup, strategist=strategist, safety=safety, **{"rain-switch": rain}, season=season)

if __name__ == "__main__":
    out = {}
    for name in NAMES or CHECKS:
        out[name] = CHECKS[name]()
        print(name, json.dumps(out[name], ensure_ascii=False)[:1500], flush=True)
    if YEAR > 2025:
        good, left = good_points()
        f = g.DATA / "shared" / f"facts-{'all' if not NAMES else '-'.join(NAMES)}.json"
        text = json.dumps(dict(note="Checks of the 18 features that were not in the locked test, against facts of 2026. Rules: DECISIONS.md, 2026-12-30. Not a second locked test.",
                               races=dict(lap_tables=len(races()), quickest_laps=sorted(good), left_out_of_the_quickest_laps=left,
                         in_the_app=in_app()), checks=out), indent=1, ensure_ascii=False, allow_nan=False)
        f.write_text(text + "\n", encoding="utf-8", newline="\n")
        print("saved", f)
