"""Write the replay file and the best-lap speed traces of each race in configs/replay_races.json, and check them against the lap table."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import circuit as C
from f1ri import gitstore as g
from f1ri import replay as R
from f1ri import tables as T
from f1ri import telemetry as tel
from f1ri import text as t

OUT = g.ROOT / "web" / "public" / "data" / "races"
OUT.mkdir(parents=True, exist_ok=True)
teams = json.loads((g.ROOT / "configs" / "teams.json").read_text(encoding="utf-8"))
S = {n: pd.read_parquet(g.DATA / "shared" / f"{n}.parquet") for n in ("laps", "pit_stops")}
KINDS = {"noted": "incident", "under_investigation": "incident", "after": "incident", "no_action": "incident", "penalty": "penalty", "reprimand": "penalty", "bw_flag": "flag"}
checks, corner_rows = {}, []


def r1(v, n=1):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


for race in json.loads((g.ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8")):
    y, ev, key = str(race["year"]), race["event"], t.event_key(race["year"], race["event"])
    tree = g.tree(y)
    raw = tel.read_json(y, tree, [f"{ev}/Race/{k}.json" for k in ("session_info", "drivers", "weather", "rcm", "corners")])
    info, rcm, wx = (raw[f"{ev}/Race/{k}.json"] for k in ("session_info", "rcm", "weather"))
    pick = {n: d[(d.year == race["year"]) & (d.event == key) & (d.session == "Race")] for n, d in S.items()}
    laps, pits = pick["laps"], pick["pit_stops"]
    line = np.load(g.DATA / "circuits" / f"{race['id']}.npy")
    corners, _ = C.corners_on(line, raw[f"{ev}/Race/corners.json"])
    length = C.closed_length(line)
    official = json.loads((OUT.parent / "circuits" / f"{race['id']}.json").read_text(encoding="utf-8"))["length"]
    t0 = float(info["session_start_time"])
    end = float(laps.sesT[laps.finished].max()) + 10
    grid = np.arange(t0, end, 1 / R.HZ)
    data = pd.read_parquet(g.DATA / "races" / f"{race['id']}.parquet")
    share, off = C.project(line, data[["x", "y"]].to_numpy(float) / 10)
    data["share"], data["off"] = share, off
    by_lap = {k: d for k, d in data[data.x.notna() & data.y.notna()].groupby(["drv", "lap"])}
    names = {d["driver"]: f"{d['fn']} {d['ln']}" for d in raw[f"{ev}/Race/drivers.json"]["drivers"] if d.get("ln")} or teams["names"]
    drivers, traces, errors, wrong_order = [], {}, [], []
    # Where the sectors end on this circuit: the middle place at which clean laps reached their official sector times.
    split = []
    for r in laps[laps.clean & laps.s1.notna() & laps.s2.notna()].nsmallest(150, "time").itertuples():
        d = by_lap.get((r.drv, r.lap))
        if d is not None:
            metres = np.maximum.accumulate(R.progress(d.share.to_numpy(), 1, 0, d.t.to_numpy(), r.time)) * official
            split.append(np.interp([r.s1, r.s1 + r.s2], d.t, R.lap_places(d.t.to_numpy(), R.read_speed(d, metres)[0], r.time)))
    sectors = [round(float(x), 4) for x in np.median(split, axis=0)]
    for drv, L in laps.sort_values("lap").groupby("drv"):
        if not L.finished.any():
            continue
        when, done = [], []
        for r in L[L.finished].itertuples():
            d = by_lap.get((drv, r.lap))
            when += [r.lST + (0.01 if r.lap > 1 else 0), r.sesT]
            done += [r.lap - 1, r.lap]
            if d is None:
                continue
            w = r.lST + d.t.to_numpy()
            p = R.progress(d.share.to_numpy(), r.lap, r.lST, w, r.sesT)
            if r.lap == 1:  # the grid is behind the line
                when[-2], done[-2] = r.lST, p[0]
            ok = (w > r.lST) & (w < r.sesT)
            when += list(w[ok])
            done += list(np.clip(p, r.lap - 1 if r.lap > 1 else -1, r.lap - 0.002)[ok])  # a lap counts only when the timing says so
        last = float(L.sesT[L.finished].iloc[-1])
        P = R.on_grid(np.array(when), np.array(done), grid, when[0], last)
        start, moves = R.pack(P, length)
        back = R.unpack(start, moves, length)
        for r in L[L.finished].itertuples():
            k = np.searchsorted(back, r.lap - 1e-3)
            errors.append(grid[min(k, len(grid) - 1)] - r.sesT)
        team = L.team.iloc[0]
        mine = pits[(pits.drv == drv) & pits.pit_out.notna()]
        drivers.append(dict(
            code=drv, name=names.get(drv, drv), number=str(L.dNum.iloc[0]), team=team, start=start, moves=moves, until=r1(last - t0),
            laps=dict(end=[r1(v - t0, 2) for v in L.sesT[L.finished]], time=[r1(v, 3) for v in L.time[L.finished]], tyre=[(c or "?")[0] for c in L.compound[L.finished]],
                      age=[int(a) if np.isfinite(a) else None for a in L.life[L.finished]]),
            pits=[dict(lap=int(p.lap), at=r1(p.pit_in - t0), out=r1(p.pit_out - t0), kind=p.kind, tyre=(p.tyre_after or "?")[0]) for p in mine.itertuples()]))
        rows = []
        for n in R.best_laps(L):
            d, r = by_lap.get((drv, n)), L[L.lap == n].iloc[0]
            if d is None or len(d) < 100:
                continue
            q = R.lap_trace(d, d.share.to_numpy(), r, sectors, official)
            rows.append(dict(lap=n, end=r1(r.sesT - t0, 2), time=r1(r.time, 3), tyre=(r.compound or "?")[0], splits=q["splits"], speed=R.pack_speed(q["speed"]), gaps=q["gaps"]))
        traces[drv] = rows
        for r in L[L.finished & L.time.notna()].itertuples():
            d = by_lap.get((drv, r.lap))
            if d is None:
                continue
            p = R.progress(d.share.to_numpy(), 1, 0, d.t.to_numpy(), r.time)
            ct = C.corner_times(p, d.t.to_numpy(), R.read_speed(d, np.maximum.accumulate(p) * official)[0], corners, r.time)
            for c in ct or []:
                corner_rows.append(dict(year=race["year"], event=key, drv=drv, lap=int(r.lap), clean=bool(r.clean), **c))
    # does the order at the end of each lap match the official position?
    P = {d["code"]: R.unpack(d["start"], d["moves"], length) for d in drivers}
    total = 0
    F = laps[laps.finished & laps.pos.notna()]
    for lap, q in F.groupby("lap"):
        crossed = {c: np.searchsorted(P[c], lap - 1e-3) for c in q.drv if c in P}
        order = q.sort_values("pos").drv.tolist()
        mine = sorted(crossed, key=lambda c: (crossed[c], order.index(c)))
        total += len(mine)
        wrong_order += [(int(lap), c) for a, c in enumerate(mine) if order[a] != c]
    st = T.track_status(info)
    st = st[(st.end > t0) & (st.start < end)]
    clock = pd.to_datetime(pd.Series(rcm["time"])) - pd.Timestamp(info["t0_date"])
    messages = [dict(at=r1(s - t0), text=t.norm(m), kind=KINDS.get(t.message_kind(m), "flag" if str(c) == "Flag" else "other"), flag=None if str(f) == "None" else f)
                for s, m, c, f in zip(clock.dt.total_seconds(), rcm["msg"], rcm["cat"], rcm["flag"]) if t0 - 60 <= s <= end]
    weather = [dict(at=r1(float(a) - t0), air=b, track=c, rain=bool(d)) for a, b, c, d in zip(wx["wT"], wx["wAT"], wx["wTT"], wx["wR"]) if t0 - 120 <= float(a) <= end]
    out = dict(id=race["id"], event=ev, year=race["year"], why=race["why"],
               date=info["session_info"]["StartDate"][:10], total_laps=int(info["total_laps"]), hz=R.HZ, unit=R.UNIT, length=round(length, 1),
               moments=len(grid), drivers=drivers, did_not_start=sorted(set(laps.drv) - {d["code"] for d in drivers}),
               status=[dict(at=r1(max(r.start - t0, 0)), status=r.status) for r in st.itertuples()], messages=messages, weather=weather)
    (OUT / f"{race['id']}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    (OUT / f"{race['id']}-traces.json").write_text(json.dumps(dict(sectors=sectors, laps=traces), separators=(",", ":")), encoding="utf-8", newline="\n")
    e = np.abs(errors)
    checks[race["id"]] = dict(drivers=len(drivers), laps=len(e), line_crossing_error_s=dict(median=r1(np.median(e), 2), worst=r1(e.max(), 2), over_1_s=int((e > 1).sum())),
                              positions_compared=total, positions_wrong=len(wrong_order), wrong=wrong_order[:20],
                              metres_from_outline=dict(median=r1(np.nanmedian(off)), p99=r1(np.nanpercentile(off, 99))),
                              laps_without_telemetry=int(sum((d, n) not in by_lap for d, n in zip(laps.drv[laps.finished], laps.lap[laps.finished]))))
cr = pd.DataFrame(corner_rows)
cr.to_parquet(g.DATA / "shared" / "corners.parquet")
total = cr.groupby(["year", "event", "drv", "lap"]).seconds.sum().reset_index().merge(S["laps"][S["laps"].session == "Race"], on=["year", "event", "drv", "lap"])
checks["corner_times"] = dict(rows=len(cr), laps=len(total), worst_difference_from_lap_time_s=r1((total.seconds - total.time).abs().max(), 4))
(g.ROOT / "results" / "replay_checks.json").write_text(json.dumps(checks, indent=1), encoding="utf-8", newline="\n")
print(json.dumps(checks, indent=1))
import gzip  # noqa: E402

for f in sorted(OUT.glob("*.json")):
    print(f.name, round(f.stat().st_size / 1024), "KB,", round(len(gzip.compress(f.read_bytes())) / 1024), "KB compressed")
