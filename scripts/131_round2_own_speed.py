"""Round 2, part 3: checks against a recording that the pages do not use, the speed sensor of the car.

    python scripts/131_round2_own_speed.py choose    limits of the overtake check and of the turn check, on 2018 to 2023
    python scripts/131_round2_own_speed.py fetch     the laps of both cars for a sample of changes of order in 2024 and 2025
    python scripts/131_round2_own_speed.py look      once; writes to results/round2_part3_look.json

The timing loops in the track give the order and the sector times. The speed comes from the car, so it cannot repeat a mistake of the loops. The published positions are not used as a second
source: they lie on one fixed line (cars differ by about 3 cm sideways in every season), and nothing tells whether the place along that line was corrected with the loops.
"""

import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

M = importlib.import_module("130_round2_part3")
from f1ri import compare as K  # noqa: E402
from f1ri import gitstore as g  # noqa: E402
from f1ri import laps as L  # noqa: E402
from f1ri import perfect as P  # noqa: E402
from f1ri import replay as R  # noqa: E402
from f1ri import safety as Z  # noqa: E402
from f1ri import slow as S  # noqa: E402
from f1ri import telemetry as tel  # noqa: E402
from f1ri import text as t  # noqa: E402

DEV, UNSEEN, APP = ["2019-german", "2021-hungarian", "2023-hungarian"], [r["id"] for r in L.races("check_races")], [r["id"] for r in L.races("replay_races")]
AT = np.arange(1000) / 1000


def quick_project(line, xy):
    """As circuit.project, but only the pieces of the line beside the nearest point are looked at."""
    n = len(line)
    j = cKDTree(line).query(xy)[1]
    best, share = np.full(len(xy), np.inf), np.zeros(len(xy))
    for k in (-2, -1, 0, 1):
        i = (j + k) % n
        a, d = line[i], line[(i + 1) % n] - line[i]
        u = np.clip(((xy - a) * d).sum(1) / (d**2).sum(1), 0, 1)
        off = np.hypot(*(a + u[:, None] * d - xy).T)
        better = off < best
        best[better], share[better] = off[better], (((i + u) / n) % 1)[better]
    return share, best


def race_of(race):
    y, e = S.key_of(race)
    laps = M.table("laps", [y])
    laps = laps[(laps.session == "Race") & (laps.event == e)]
    d = pd.read_parquet(g.DATA / "races" / f"{race}.parquet")
    return y, e, laps, d[d.speed.notna()]


def driven(q):
    """Metres since the start of the lap at each reading, from the speed alone."""
    v, w = q.speed.to_numpy(float) / 3.6, q.t.to_numpy(float)
    return np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(w))]


def order_check(race):
    """The order at the end of each lap by the timing loops, and once more from the car's own speed: the start of the lap, and the time that the car needed for the length of a lap at that speed.

    The length is the car's own usual one, because every speed sensor reads a little differently. Laps through the pit lane have another length and are left out. `before`: the order one lap earlier.
    """
    y, e, laps, d = race_of(race)
    ok = laps[laps.finished & laps.sesT.notna() & laps.lST.notna() & ~laps.in_lap.astype(bool) & ~laps.out_lap.astype(bool) & (laps.lap > 1)].set_index(["drv", "lap"])
    end = {}
    for k, q in d.groupby(["drv", "lap"]):
        if k in ok.index and len(q) >= 100 and abs(q.t.iloc[-1] - (ok.sesT[k] - ok.lST[k])) < 1.5:
            m = driven(q)
            end[k] = m[-1], q.t.iloc[-1], max(q.speed.iloc[-1] / 3.6, 10)
    usual = pd.Series({k: v[0] for k, v in end.items() if ok.clean[k]}).groupby(level=0).median()
    rows = [(*k, ok.lST[k], ok.sesT[k], ok.lST[k] + w + (usual[k[0]] - m) / v) for k, (m, w, v) in end.items() if k[0] in usual.index]
    q = pd.DataFrame(rows, columns=["drv", "lap", "began", "loop", "speed"])
    for c in ("loop", "speed", "began"):
        q[f"{c}_place"] = q.groupby("lap")[c].rank()
    done = laps[laps.finished & laps.sesT.notna()]
    first = done.loc[done.groupby("lap").sesT.idxmin()].set_index("lap").drv
    lead = pd.DataFrame({c: q.loc[q.groupby("lap")[c].idxmin()].set_index("lap").drv for c in ("loop", "speed", "began")})
    lead = lead[lead.loop == first.reindex(lead.index)]  # laps on which the leader's speed is known
    tyres = M.table("pit_stops", [y])
    tyres = tyres[(tyres.event == e) & (tyres.session == "Race")]
    found = Z.periods(laps)
    k = q.lap.isin({n for p in found for n in (p["before"], Z.end_of(laps, p, tyres))})
    same, before, moved = q.loop_place == q.speed_place, q.loop_place == q.began_place, q.loop_place != q.began_place
    return dict(places=len(q), same=int(same.sum()), same_as_the_lap_before=int(before.sum()), off_s=round(float((q.speed - q.loop).abs().median()), 3), places_that_changed=int(moved.sum()),
                changed_and_same=int((same & moved).sum()), leader_laps=len(lead), leader_same=int((lead.loop == lead.speed).sum()), leader_as_the_lap_before=int((lead.loop == lead.began).sum()),
                periods=len(found), around_places=int(k.sum()), around_same=int((same & k).sum()))


def drawn_check(race):
    """How far the replay draws a car from where its own speed puts it, every half second of every lap. `even`: a car that goes round at one speed."""
    y, e, laps, d = race_of(race)
    d = d[d.x.notna() & d.y.notna()].copy()
    line = S.outline_of(race, d, laps[laps.clean].nsmallest(40, "time"))
    d["share"] = quick_project(line, d[["x", "y"]].to_numpy(float) / 10)[0]
    length = json.loads((g.ROOT / "web" / "public" / "data" / "circuits" / f"{race}.json").read_text(encoding="utf-8"))["length"]
    by, off = {k: q for k, q in d.groupby(["drv", "lap"])}, dict(drawn=[], even=[])
    for r in laps[laps.clean & laps.time.notna() & (laps.lap > 1)].itertuples():
        q = by.get((r.drv, r.lap))
        if q is None or len(q) < 100:
            continue
        w = r.lST + q.t.to_numpy(float)
        p, ok = R.progress(q.share.to_numpy(float), 1, r.lST, w, r.sesT), (w > r.lST) & (w < r.sesT)  # as in 25_replay_data.py
        grid = np.arange(np.ceil(r.lST * R.HZ), np.floor(r.sesT * R.HZ) + 1) / R.HZ  # the page plays so many moments a second and joins them
        place = R.on_grid(np.r_[r.lST + 0.01, w[ok], r.sesT], np.r_[0, np.clip(p, 0, 0.998)[ok], 1], grid, r.lST, r.sesT)
        m = driven(q)
        real = np.interp(grid - r.lST, q.t.to_numpy(float), m / m[-1])
        off["drawn"].append(np.abs(place - real) * length)
        off["even"].append(np.abs((grid - r.lST) / (r.sesT - r.lST) - real) * length)
    out = {k: dict(middle_m=round(float(np.median(np.concatenate(v))), 1), nine_of_ten_within_m=round(float(np.quantile(np.concatenate(v), 0.9)), 1)) for k, v in off.items()}
    return dict(laps=len(off["even"])) | out


def sector_check(race):
    """Each driver's best sectors: the official time against the time from the car's own speed, with only the lap time known."""
    r = L.Race(next(x for x in L.races("replay_races") + L.races("check_races") if x["id"] == race))
    d, rows = P.on_track(r.table), []
    d = d[d[list(P.SECTORS)].notna().all(axis=1) & d.usable]
    own = {i: K.unpinned(r.speed[i], d.time[i]) for i in d.index}
    ends = {}
    for c in d.drv.unique():  # where the sectors end comes from the laps of the other drivers
        quick = d[(d.drv != c) & d.clean].nsmallest(150, "time").index
        ends[c] = [float(np.median([np.interp(w[i], own[i], L.GRID) for i in quick])) for w in (d.s1, d.s1 + d.s2)]
    for c, q in d.groupby("drv"):
        a, b = ends[c]
        for s, lo, hi in (("s1", 0, a), ("s2", a, b), ("s3", b, 1)):
            i = q[s].idxmin()
            told = {j: float(np.interp(hi, L.GRID, own[j]) - np.interp(lo, L.GRID, own[j])) for j in q.index}
            rows.append(dict(off=abs(told[i] - q[s][i]), better=float(np.mean([told[j] >= told[i] - 1e-9 for j in q.index]))))
    q = pd.DataFrame(rows)
    return dict(sectors=len(q), off_s=round(float(q.off.median()), 3), nine_of_ten_within_s=round(float(q.off.quantile(0.9)), 3), among_the_quickest_tenth=round(float((q.better >= 0.9).mean()), 3))


# --- Is an overtake one? ----------------------------------------------------------------------------------------------------------

EVENTS = g.DATA / "shared" / "part3_events.parquet"


def meeting(a, c):
    """Where on the lap the car that ended it ahead (c) went by the other (a), by the speed of both cars, and how fast `a` was there against `c`. Low: `a` was in the pits, or stopped or crawling."""
    got = []
    for q in (a, c):
        q = q[np.isfinite(q.speed)]
        if len(q) < 100:
            return None
        m = driven(q)
        got.append([np.interp(AT, m / m[-1], v) for v in (q.t.to_numpy(float) + float(q.began.iloc[0]), q.speed.to_numpy(float))])
    (ta, va), (tc, vc) = got
    ahead = tc < ta
    if ahead.all() or not ahead[-1]:
        return None
    k = int(np.flatnonzero(~ahead).max())
    near = slice(max(k - 15, 0), k + 16)
    return dict(at=k / 1000, slow=float(np.median(va[near]) / max(np.median(vc[near]), 1)), speed=float(np.median(va[near])))


def swaps_of(years, races=None):
    d = M.table("chain_swaps", years)
    d["race"] = d.year.astype(str) + " " + d.event
    d = d[d.why.isin(("pass", "pit stop", "car failing"))]  # the speed cannot show a yellow flag or a request by the team
    return d if races is None else d[d.race.isin(races)]


def see(rows, laps_of):
    out = []
    for r in rows.itertuples():
        a, c = laps_of(r, r.on), laps_of(r, r.by)
        m = None if a is None or c is None else meeting(a, c)
        if m:
            out.append(dict(race=r.race, year=r.year, lap=r.lap, by=r.by, on=r.on, why=r.why) | m)
    return pd.DataFrame(out)


def sample():
    """The same number of overtakes and of other changes of order from every race of 2024 and 2025 without the app's: at most three each, drawn by chance."""
    d = swaps_of((2024, 2025))
    d, rng = d[~d.race.isin(M.APP)], np.random.default_rng(0)
    pick = []
    for _, q in d.groupby("race"):
        for v in (q[q.why == "pass"], q[q.why != "pass"]):
            pick += list(rng.permutation(v.index)[:3])
    return d.loc[sorted(pick)]


def fetch_events():
    d = sample()
    laps, parts, size = M.table("laps", (2024, 2025)), [], 0
    began = laps[laps.session == "Race"].set_index(["year", "event", "drv", "lap"]).lST
    for y, q in d.groupby("year"):
        tree = g.tree(str(y))
        name = {t.event_key(y, p.split("/")[0]): p.split("/")[0] for p in tree if p.endswith("/Race/corners.json")}
        want = {f"{name[r.event]}/Race/{c}/{int(r.lap)}_tel.json": (r.event, c, int(r.lap)) for r in q.itertuples() for c in (r.by, r.on)}
        files = {p: tree[p] for p in want if p in tree}
        ids = list(files.values())
        for i in range(0, len(ids), 120):
            g.fetch(str(y), ids[i : i + 120])
        for p, body in g.read_many(str(y), files):
            x, (e, c, n) = json.loads(body), want[p]
            x, size = x.get("tel", x), size + len(body)
            speed = tel.num(x["speed"]).astype(np.float32)
            parts.append(pd.DataFrame(dict(year=y, event=e, drv=c, lap=n, t=tel.num(x["time"]), speed=speed, began=float(began[y, e, c, n]))))
    pd.concat(parts, ignore_index=True).to_parquet(EVENTS)
    print(len(d), "changes of order,", len(parts), "laps,", round(size / 1e6), "MB as text; f1data", round(g.data_size_gb(), 2), "GB")


SLOW = (0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def agreement(q, slow):
    """For each race: how often the speeds say something else than racecraft, than "every change of order is an overtake", and than "every change without a pit stop"."""
    real = q.slow >= slow
    d = pd.DataFrame(dict(race=q.race, racecraft=(q.why == "pass") != real, every_change=~real, no_pit_stop=(q.why != "pit stop") != real))
    return d.groupby("race")[["racecraft", "every_change", "no_pit_stop"]].mean().reset_index()


# --- Is it the right turn? -------------------------------------------------------------------------------------------------------

TURN_WAYS = [(before, after) for before in (0, 100) for after in (100, 200, 400)]


def turns_race(k):
    """For each deleted lap that is saved: how much faster than usual the car was around each turn. A car that runs wide carries more speed.

    Usual: the driver's own saved laps."""
    y, e = k
    d = pd.read_parquet(g.DATA / "tables" / "deleted.parquet")
    d = d[(d.year == y) & (d.key == e) & (d.session == "Race") & d.time.notna()]
    rows, v, z = M.of_points(y, e)
    m = d.merge(rows[["drv", "lap", "time"]].assign(row=np.arange(len(rows))), left_on="code", right_on="drv", suffixes=("", "_lap"))
    m = m[(m["time"] - m["time_lap"]).abs() < 0.0006]
    if m.empty:
        return None
    names, length, gone = [str(x) for x in z["names"]], float(z["length"]), np.isin(np.arange(len(rows)), m.row)
    n, out = v.shape[1], []
    spread = np.std(v[~gone] - np.median(v[~gone], axis=0), axis=0)
    for r in m.itertuples():
        own = (rows.drv == r.drv).to_numpy() & ~gone
        if str(r.turn) not in names or own.sum() < 3:
            continue
        more = v[r.row] - np.median(v[own], axis=0)
        more = more - np.median(more)
        rec = dict(race=f"{y} {e}", year=y, chance=1 / len(names))
        for before, after in TURN_WAYS:
            x = np.array([np.mean((more / (spread + 2))[np.arange(int((a - before / length) * n), int((a + after / length) * n) + 1) % n]) for a in z["corners"]])
            k_ = names.index(str(r.turn))
            rec[f"{before} m before to {after} m after"], rec[f"{before} m before to {after} m after, above"] = float(x.argmax() == k_), float((x < x[k_]).sum() / (len(x) - 1))
        out.append(rec)
    return pd.DataFrame(out) if out else None


def turns(years):
    with ProcessPoolExecutor(M.WORKERS) as ex:
        return pd.concat([x for x in ex.map(turns_race, M.files(years)) if x is not None], ignore_index=True)


def lists(years):
    """Laps in the FIA's lists against the messages: mistakes of the map, and of the messages taken as they are, for each weekend. A mistake is a lap in only one of the two."""
    from f1ri import limits as T
    I = importlib.import_module("63_incident_checks")
    rcm = pd.read_parquet(I.T / "rcm.parquet")
    rcm = rcm[rcm.year.isin(years)]
    d, plain = T.from_messages(rcm), []
    for r in rcm.itertuples():
        if b := T.DELETED.search(str(r.msg).upper()):
            plain.append(dict(year=r.year, event=r.event, session=r.session, car=int(b[1]), time=T.seconds(b[3]), turn=int(b[4])))
    plain = pd.DataFrame(plain)
    for q in (d, plain):
        q["key"] = [t.event_key(y, e) for y, e in zip(q.year, q.event)]
    tree, found = g.tree("DDocs"), []
    paths = {p: b for p, b in tree.items() if I.re.match(r"extracted/202[2-5]/", p) and "deleted-lap" in p and p.endswith(".md") and not I.re.search("yellow|flag", p)}
    paths = {p: b for p, b in paths.items() if int(p.split("/")[1]) in years}
    for p, body in g.read_many("DDocs", paths):
        session, rows = T.from_list(body.decode("utf-8", "ignore"))
        if rows and session:
            y = int(p.split("/")[1])
            found.append((y, t.event_key(y, p.split("/")[2]), T.NAMES.get(session, session), rows))
    out = []
    for name, mine in (("map", d), ("messages as they are", plain)):
        a = T.against_lists(mine, found)
        # A lap named twice stands on the plain map twice.
        named = mine[mine.time.notna()].groupby(["year", "key", "session"]).agg(all=("time", "size"))
        twice = {k: int(v["all"]) - len(set(zip(q.car, q.time))) for (k, v), (_, q) in zip(named.iterrows(), mine[mine.time.notna()].groupby(["year", "key", "session"]))}
        a["wrong"] = a.only_listed.map(len) + a.only_messages.map(len) + [twice.get(k, 0) for k in zip(a.year, a.key, a.session)]
        out.append(a.assign(race=a.year.astype(str) + " " + a.key).groupby("race").agg(listed=("listed", "sum"), both=("both", "sum"), wrong=("wrong", "sum")).add_prefix(f"{name}: "))
    return pd.concat(out, axis=1).reset_index()


def share_of(q, a, b):
    """One share over all cases, with a range from drawing whole races."""
    rng = np.random.default_rng(0).integers(len(q), size=(M.ROUNDS, len(q)))
    s = q[a].to_numpy()[rng].sum(1) / q[b].to_numpy()[rng].sum(1)
    return dict(value=round(float(q[a].sum() / q[b].sum()), 4), low=round(float(np.quantile(s, 0.025)), 4), high=round(float(np.quantile(s, 0.975)), 4), cases=len(q))


if __name__ == "__main__":
    mode = sys.argv[1]

    def with_start(laps, d):
        began = laps.set_index(["drv", "lap"]).lST
        return {k: q.assign(began=float(began.get(k, np.nan))) for k, q in d.groupby(["drv", "lap"])}

    def own_races(races):
        """All changes of order in races of which every lap is saved."""
        out = {}
        for r in races:
            y, e, laps, d = race_of(r)
            whole = with_start(laps, d)
            out[r] = see(swaps_of((y,), [f"{y} {e}"]), lambda x, c, whole=whole: whole.get((c, x.lap)))
        return out

    if mode == "fetch":
        fetch_events()
    elif mode == "choose":
        q = pd.concat(own_races(DEV).values(), ignore_index=True)
        tried = {s: agreement(q, s).racecraft.mean() for s in SLOW}
        s = min(tried, key=tried.get)
        old, n = turns(range(2022, 2024)), lists(range(2022, 2024))
        ways = [f"{a} m before to {b} m after" for a, b in TURN_WAYS]
        mean = old.groupby("race")[[*ways, "chance"]].mean().mean()
        with ProcessPoolExecutor(M.WORKERS) as ex:
            out = dict(racecraft=dict(races=DEV, events=len(q), kinds=q.why.value_counts().to_dict(), wrong_by_slowest_speed={str(k): round(float(v), 4) for k, v in tried.items()}, slowest=s,
                                      wrong=agreement(q, s).drop(columns="race").mean().round(4).to_dict()),
                       limits=dict(seasons=[2022, 2023], deleted_laps=len(old), races=int(old.race.nunique()), named_turn_has_most_extra_speed={k: round(float(mean[k]), 4) for k in ways},
                                   chance=round(float(mean.chance), 4), chosen=str(mean[ways].idxmax()),
                                   wrong_laps_by_weekend={k: round(float(n[f"{k}: wrong"].mean()), 3) for k in ("map", "messages as they are")}),
                       order_by_speed=dict(zip(DEV, ex.map(order_check, DEV))))
        M.save("round2_part3_choices.json", out)
        print(json.dumps(out, ensure_ascii=False))
    else:
        chosen = json.loads((g.ROOT / "results" / "round2_part3_choices.json").read_text(encoding="utf-8"))
        six = UNSEEN + APP
        with ProcessPoolExecutor(M.WORKERS) as ex:
            order, drawn, sector = (dict(zip(six, ex.map(f, six))) for f in (order_check, drawn_check, sector_check))
        laps = {k: q for k, q in pd.read_parquet(EVENTS).groupby(["year", "event", "drv", "lap"])}
        q, s = see(sample(), lambda r, c: laps.get((r.year, r.event, c, r.lap))), chosen["racecraft"]["slowest"]
        f, real = agreement(q, s), q.slow >= s
        own = {r: dict(changes=len(w), same=int(((w.why == "pass") == (w.slow >= s)).sum()), overtakes=int((w.why == "pass").sum()), overtakes_seen=int(((w.why == "pass") & (w.slow >= s)).sum()))
               for r, w in own_races(six).items()}
        new = turns((2024, 2025))
        app, new, w = new[new.race.isin(M.APP)], new[~new.race.isin(M.APP)], chosen["limits"]["chosen"]
        v, n = new.groupby("race")[[w, "chance", f"{w}, above"]].mean(), lists((2024, 2025))
        n = n[~n.race.isin(M.APP)]
        M.save("round2_part3_look.json", dict(
            racecraft=dict(events=len(q), races=len(f), overtakes=int((q.why == "pass").sum()), overtakes_seen=int(((q.why == "pass") & real).sum()), others=int((q.why != "pass").sum()),
                           others_seen_as_overtakes=int(((q.why != "pass") & real).sum()), right=M.ranged(1 - f.racecraft), better_than_every_change=M.ranged(f.every_change - f.racecraft),
                           better_than_no_pit_stop=M.ranged(f.no_pit_stop - f.racecraft), whole_races=own),
            limits=dict(deleted_laps=len(new), races=len(v), named_turn_has_most_extra_speed=M.ranged(v[w]), chance=round(float(v.chance.mean()), 4), better_than_chance=M.ranged(v[w] - v.chance),
                        other_turns_have_less=M.ranged(v[f"{w}, above"]), found=share_of(n, "map: both", "map: listed"), weekends=len(n),
                        wrong_laps_by_weekend={k: round(float(n[f"{k}: wrong"].mean()), 3) for k in ("map", "messages as they are")},
                        better_than_messages=M.ranged(n["messages as they are: wrong"] - n["map: wrong"]),
                        app_races={M.APP[r]: dict(deleted_laps=len(x), named_turn_has_most_extra_speed=int(x[w].sum())) for r, x in app.groupby("race")}),
            order_by_speed=order, drawn_place=drawn, best_sectors=sector))
        print((g.ROOT / "results" / "round2_part3_look.json").read_text(encoding="utf-8")[-6000:])
