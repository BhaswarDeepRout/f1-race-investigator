"""The shared tables every feature uses. Each function takes the raw files of one session and returns one table.

How each number is worked out is written in docs/how-it-is-worked-out.md.
"""

import numpy as np
import pandas as pd

STATUS_NAMES = {"1": "clear", "2": "yellow", "4": "safety car", "5": "red flag", "6": "virtual safety car", "7": "virtual safety car"}
SLOW_LAP = 1.07  # a lap this much slower than the driver's usual lap in the stint is not a clean lap
MIN_LAPS = 3  # fewer laps than this and a number based on them is hidden

NUMERIC = ["lap", "time", "s1", "s2", "s3", "lST", "sesT", "pin", "pout", "stint", "life", "pos"]


def raw_laps(raw: dict) -> pd.DataFrame:
    """The published lap file as numbers. `del`, `iacc`, `pb` and `status` are not used, because they can change after the lap."""
    d = pd.DataFrame({k: raw[k] for k in ["drv", "dNum", "team", "compound", *NUMERIC]})
    for c in NUMERIC:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["compound"] = d.compound.replace({"None": None, "nan": None, "UNKNOWN": None})
    d = d.sort_values(["drv", "lap"], kind="stable").drop_duplicates(["drv", "lap"], keep="last").reset_index(drop=True)
    d["lST"] = d.lST.fillna(d.groupby("drv").sesT.shift())
    # The last row of a car that stopped is a lap it never finished: no lap time and no third sector. (Lap 1 of a sprint has no lap time either.)
    last = d.lap == d.groupby("drv").lap.transform("max")
    d["finished"] = d.time.notna() | (d.pos.notna() & ~(last & d.s3.isna()))
    # Tyres changed since the lap before: another compound, or a tyre age that does not simply go up by one.
    p = d.groupby("drv")[["compound", "life", "stint"]].shift()
    age_jump = d.life.notna() & p.life.notna() & (d.life != p.life + 1)
    other = d.compound.notna() & p.compound.notna() & (d.compound != p.compound)
    unknown_age = d.life.isna() | p.life.isna()
    d["new_tyres"] = (d.stint != p.stint) & (other | age_jump | unknown_age) & p.stint.notna()
    # The source sometimes notes a tyre change a few laps late. Give it to the last lap out of the pits, if that is at most four laps back.
    for i in np.flatnonzero(d.new_tyres & d.pout.isna()):
        back = [j for j in range(i - 1, max(i - 5, -1), -1) if d.drv[j] == d.drv[i]]
        out = next((j for j in back if pd.notna(d.pout[j])), None)
        if out is not None and not d.new_tyres[out]:
            d.loc[out, "new_tyres"], d.loc[i, "new_tyres"] = True, False
    return d


def track_status(info: dict) -> pd.DataFrame:
    """When each track status began and ended, in session seconds."""
    s = info["track_status"]
    d = pd.DataFrame(dict(start=pd.to_numeric(pd.Series(s["Time"]), errors="coerce"), code=[str(x) for x in s["Status"]]))
    d = d.sort_values("start", kind="stable")
    d["end"] = d.start.shift(-1).fillna(np.inf)
    d["status"] = d.code.map(STATUS_NAMES).fillna("clear")
    return d[["start", "end", "status"]].reset_index(drop=True)


def lap_status(laps: pd.DataFrame, status: pd.DataFrame) -> pd.Series:
    """The most serious status that was shown at any time during each lap."""
    order = ["red flag", "safety car", "virtual safety car", "yellow"]
    out = pd.Series("clear", index=laps.index)
    for name in reversed(order):
        for r in status[status.status == name].itertuples():
            out[(laps.lST < r.end) & (laps.sesT > r.start)] = name
    return out


def clean_laps(raw: dict, info: dict) -> pd.DataFrame:
    """Every lap, with `clean` and, when it is not clean, the first reason why."""
    d = raw_laps(raw)
    status = track_status(info)
    d["flag"] = lap_status(d, status)
    d["in_lap"], d["out_lap"] = d.pin.notna(), d.pout.notna()
    why = pd.Series("", index=d.index)
    for reason, m in (("not finished", ~d.finished), ("no lap time", d.time.isna()), ("first lap", d.lap == 1), ("pit stop", d.in_lap | d.out_lap), (None, d.flag != "clear")):
        hit = m & (why == "")
        why[hit] = d.flag[hit] if reason is None else reason
    usual = d.time.where(why == "").groupby([d.drv, d.stint]).transform("median")
    why[(why == "") & (d.time > usual * SLOW_LAP)] = "much slower than usual"
    d["why_not"], d["clean"] = why, why == ""
    return d


def stints(laps: pd.DataFrame) -> pd.DataFrame:
    """One row per set of tyres. Driving through the pit lane without a tyre change does not start a new stint."""
    d = laps.sort_values(["drv", "lap"])
    new = (d.drv != d.drv.shift()) | d.new_tyres
    g = d.assign(k=new.cumsum()).groupby("k")
    out = g.agg(drv=("drv", "first"), first_lap=("lap", "min"), last_lap=("lap", "max"), laps=("lap", "size"), clean_laps=("clean", "sum"),
                compound=("compound", lambda s: s.mode().iloc[0] if s.notna().any() else None), age_at_start=("life", "first"))
    out["stint"] = out.groupby("drv").cumcount() + 1
    return out.reset_index(drop=True)


def pit_stops(laps: pd.DataFrame, status: pd.DataFrame) -> pd.DataFrame:
    """Every visit to the pit lane, from entry to exit. `lap` is the lap that ended there. `kind` says what it was:

    stop, no tyre change, led through (the safety car took the field through the pit lane), red flag, or no exit recorded.
    """
    d = laps.sort_values(["drv", "lap"])
    nxt = d.groupby("drv").shift(-1)
    s = pd.DataFrame(dict(drv=d.drv, team=d.team, lap=d.lap, pit_in=d.pin, pit_out=nxt.pout, tyre_before=d.compound, tyre_after=nxt.compound,
                          changed=nxt.new_tyres, flag=d.flag))
    s = s[s.pit_in.notna()].copy()
    red = status[status.status == "red flag"]
    s["red_flag"] = np.array([any((a < r.end) and (b > r.start) for r in red.itertuples()) for a, b in zip(s.pit_in, s.pit_out.fillna(s.pit_in))], dtype=bool)
    s["changed"] = s.changed.eq(True)
    running = d.groupby("lap").drv.nunique()
    together = s[~s.changed].groupby("lap").drv.nunique() / running
    led = (s.flag == "safety car") & (s.lap.map(together).fillna(0) >= 0.5) & ~s.changed
    s["kind"] = np.select([s.red_flag, s.pit_out.isna(), led.astype(bool), ~s.changed], ["red flag", "no exit recorded", "led through", "no tyre change"], "stop")
    s["seconds"] = (s.pit_out - s.pit_in).where(~s.red_flag)
    s["stop"] = s.groupby("drv").cumcount() + 1
    return s.reset_index(drop=True)


def gaps(laps: pd.DataFrame) -> pd.DataFrame:
    """At the end of each lap: order, gap to the leader and to the car ahead, from the times at which the cars crossed the line."""
    d = laps[laps.sesT.notna() & laps.finished].sort_values(["lap", "sesT"], kind="stable")[["drv", "lap", "sesT", "pos"]].copy()
    d["order"] = d.groupby("lap").cumcount() + 1
    d["to_leader"] = d.sesT - d.groupby("lap").sesT.transform("first")
    d["to_ahead"] = d.groupby("lap").sesT.diff()
    d["ahead"] = d.groupby("lap").drv.shift()
    return d.rename(columns={"sesT": "crossed"}).reset_index(drop=True)


def position_changes(laps: pd.DataFrame) -> pd.DataFrame:
    """Every pair of cars whose order swapped between the end of one lap and the end of the next, and why."""
    laps = laps[laps.finished]
    pos = laps.pivot(index="lap", columns="drv", values="pos")
    pit = laps.assign(p=laps.in_lap | laps.out_lap).pivot(index="lap", columns="drv", values="p").fillna(False).astype(bool)
    flag = laps.groupby("lap").flag.agg(lambda s: s.mode().iloc[0])
    rows = []
    for lap in pos.index[1:]:
        if lap - 1 not in pos.index:
            continue
        a, b = pos.loc[lap - 1], pos.loc[lap]
        both = a.notna() & b.notna()
        names = a.index[both]
        x, y = a[both].to_numpy(), b[both].to_numpy()
        i, j = np.nonzero((x[:, None] > x[None, :]) & (y[:, None] < y[None, :]))
        for u, v in zip(i, j):
            why = "pit stop" if pit.loc[lap, [names[u], names[v]]].any() else flag[lap] if flag[lap] in ("red flag", "safety car", "virtual safety car") else "on track"
            rows.append((lap, names[u], names[v], why))
    return pd.DataFrame(rows, columns=["lap", "gained", "lost", "why"])


def weather(raw: dict, laps: pd.DataFrame) -> pd.DataFrame:
    """The latest weather reading at the end of each lap. Later readings are never used."""
    w = pd.DataFrame(dict(t=pd.to_numeric(pd.Series(raw["wT"]), errors="coerce"), air=pd.to_numeric(pd.Series(raw["wAT"]), errors="coerce"),
                          track=pd.to_numeric(pd.Series(raw["wTT"]), errors="coerce"), rain=[bool(x) for x in raw["wR"]]))
    d = laps.loc[laps.sesT.notna(), ["drv", "lap", "sesT"]].astype({"sesT": float}).sort_values("sesT")
    return pd.merge_asof(d, w.dropna().astype({"t": float}).sort_values("t"), left_on="sesT", right_on="t").drop(columns=["t", "sesT"]).reset_index(drop=True)


def results(laps: pd.DataFrame) -> pd.DataFrame:
    """Order on the road at the flag: most laps first, then who crossed the line first. Penalties given after the race are not included."""
    d = laps[laps.sesT.notna() & laps.finished].sort_values("lap").groupby("drv").agg(team=("team", "last"), laps=("lap", "max"), crossed=("sesT", "last"))
    d = d.sort_values(["laps", "crossed"], ascending=[False, True]).reset_index()
    d.insert(0, "order", np.arange(1, len(d) + 1))
    return d


def summary(values, unit_min: int = MIN_LAPS) -> dict:
    """A middle value with the number of laps it is based on. The value is hidden when there are too few."""
    v = pd.Series(values, dtype=float).dropna()
    return dict(value=float(v.median()) if len(v) >= unit_min else None, laps=int(len(v)))
