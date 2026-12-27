"""One row a team and race for the five features of batch 6, 2018 to 2025: race pace, qualifying pace, speeds from telemetry, speed trap, stops, and what each circuit asks for.

Kept outside the repo in f1data/shared/season_*.parquet. Every column says in src/f1ri/season.py where it comes from.
"""

import json
import re
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import pace as P
from f1ri import reliability as Y
from f1ri import telemetry as tel
from f1ri import text as t
from f1ri import windows as W
from f1ri.laps import with_traffic

USED = 10  # laps in true race pace before a car counts
WET = ("INTERMEDIATE", "WET")


def secs(s):
    m = re.fullmatch(r"(?:(\d+):)?(\d+(?:\.\d+)?)", str(s).strip())
    return float(m[2]) + 60 * float(m[1] or 0) if m else np.nan


def plain(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def race_pace(job):
    """True race pace of each car in percent of the usual lap, or nothing for a race that cannot be fitted."""
    (y, e), d = job
    f = P.fit(d)
    if f is None:
        return []
    team, middle, s, used = d.groupby("drv").team.last(), float(f["d"].time.median()), P.steps(f), f["d"].groupby("drv").size()
    wet = bool(d[d.clean].compound.isin(WET).mean() > 0.2)
    return [dict(year=y, event=e, drv=c, team=team[c], pace=100 * float(s.pace[c]) / middle, laps=int(used[c]), wet=wet) for c in s.index if used[c] >= USED]


def speeds(job):
    """From the telemetry of clean laps: what the circuit asks for, and each lap's speed on the straights and in slow and fast corners against the field."""
    (y, e), laps = job
    file = g.DATA / "points" / str(y) / f"{e}.npz"
    if not file.exists():
        return None, []
    z = np.load(file)
    v = W.unpack(z["points"])
    rows = pd.DataFrame(dict(drv=z["driver"], lap=z["lap"], i=range(len(v)))).merge(laps[["drv", "lap", "team", "time", "ahead_s", "compound"]], on=["drv", "lap"])
    speed, throttle = np.nanmedian(v[..., 0], axis=0), np.nanmedian(v[..., 1], axis=0)
    speed = pd.Series(speed).interpolate(limit_direction="both").to_numpy()
    took = 1 / np.maximum(speed, 20)
    took /= took.sum()
    full = np.nan_to_num(throttle) >= 98
    circuit = dict(year=y, event=e, laps=len(rows), speed=float(np.average(speed)), full=float(took[full].sum()), slow=float(took[~full & (speed < 130)].sum()),
                   medium=float(took[~full & (speed >= 130) & (speed < 200)].sum()), fast=float(took[~full & (speed >= 200)].sum()), top=float(np.nanmax(speed)))
    # How much of each official sector is driven at full throttle. The sectors end where the usual official sector times are reached.
    m = laps[laps.clean & (laps.s1 > 0) & (laps.s2 > 0)]
    ends = np.cumsum([m.s1.median(), m.s2.median(), m.s3.median()]) / m.time.median()
    part = np.searchsorted(ends[:2], np.cumsum(took))
    circuit |= {f"full_{k + 1}": float(took[full & (part == k)].sum() / took[part == k].sum()) for k in range(3)}
    # The straights: the fastest twentieth of the lap. Corners: around each place where the usual speed is lowest.
    low = [i for i in range(len(speed)) if speed[i] == speed[np.arange(i - 12, i + 13) % len(speed)].min() and speed[i] < 250]
    parts = dict(straight=np.flatnonzero(speed >= np.quantile(speed, 0.95)), slow=np.unique([(i + k) % len(speed) for i in low if speed[i] < 130 for k in range(-2, 3)]).astype(int),
                 fast=np.unique([(i + k) % len(speed) for i in low if speed[i] >= 160 for k in range(-2, 3)]).astype(int))
    out = []
    for r in rows.itertuples():
        lap = v[r.i, :, 0]
        q = {k: float(np.nanmean(lap[p])) if len(p) and np.isfinite(lap[p]).mean() >= 0.7 else np.nan for k, p in parts.items()}
        out.append(dict(year=y, event=e, drv=r.drv, team=r.team, lap=int(r.lap), clear=bool(r.ahead_s > 2), wet=r.compound in WET, **q))
    return circuit, out


def fia_qualifying(laps, names):
    """The FIA's own classification and speed trap of qualifying."""
    fia, times, trap = json.loads((g.DATA / "reference" / "fia.json").read_text(encoding="utf-8")), [], []
    for (y, e), here in laps.groupby(["year", "event"]):
        doc = fia.get(f"{y}/{e}", {})
        team, known = here.groupby("drv").team.last(), {n: c for n, c in names[y].items() if c in set(here.drv)}

        def code(full, known=known):
            hit = {c for n, c in known.items() if n in plain(full)}
            return hit.pop() if len(hit) == 1 else None

        tables = {re.sub(r"^QUALIFYING - ", "", k): v for k, v in doc.get("qualifying_classification", {}).items()}
        whole = next((v for k, v in doc.get("session_classifications", {}).items() if re.fullmatch(r"QUALIFYING( CLASSIFICATION \d{4} - OFFICIAL)?", k)), None)
        for r in tables.get("CLASSIFICATION") or whole or []:
            c = code(r.get("driver", ""))
            if c:
                times += [dict(year=y, event=e, drv=c, team=team[c], part=k, time=secs(r[q])) for k, q in ((1, "q1"), (2, "q2"), (3, "q3")) if secs(r.get(q)) > 40]
        for r in tables.get("SPEED TRAP", []):
            c = code(r.get("driver", ""))
            if c and secs(r.get("kmh")) > 150:
                trap.append(dict(year=y, event=e, drv=c, team=team[c], kmh=secs(r["kmh"])))
    return pd.DataFrame(times), pd.DataFrame(trap)


def compare(times, read, best):
    """The FIA's documents against the timing feed. A document that was not read well in our source is left out; the speed trap comes from the feed, which has it for every race."""
    keys = ["year", "event", "drv"]
    speed, lap = read.merge(best[[*keys, "kmh"]], on=keys, suffixes=("", "_feed")), times.groupby(keys).time.min().reset_index().merge(best[[*keys, "time"]], on=keys, suffixes=("", "_feed"))
    speed["same"], lap["same"] = (speed.kmh - speed.kmh_feed).abs() <= 1, (lap.time - lap.time_feed).abs() <= 1
    good = [d.groupby(["year", "event"]).same.mean() for d in (speed, lap)]
    bad = [sorted(f"{y}/{e}" for y, e in x[x < 0.8].index) for x in good]
    out = {}
    for name, d, races, lost in (("speed_trap", speed, good[0], bad[0]), ("lap_times", lap, good[1], bad[1])):
        ok = d[[f"{y}/{e}" not in lost for y, e in zip(d.year, d.event)]]
        out[name] = dict(races=len(races), not_readable=lost, same=int(ok.same.sum()), all=len(ok))
    (g.ROOT / "results" / "season_sources.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: {a: b for a, b in v.items() if a != "not_readable"} | dict(not_readable=len(v["not_readable"])) for k, v in out.items()})
    return times[[f"{y}/{e}" not in bad[1] for y, e in zip(times.year, times.event)]].reset_index(drop=True), best[[*keys, "team", "kmh"]].dropna().reset_index(drop=True)


def cars(laps):
    """Every car of every race with what a source says about its end. Results from Jolpica, notes of contact from the race director's messages."""
    notes = pd.read_parquet(g.DATA / "tables" / "rcm.parquet")
    notes = notes[(notes.session == "Race") & (notes.year <= 2025) & notes.msg.str.contains("INCIDENT") & notes.msg.str.contains("COLLISION|FORCING|CONTACT")]
    noted, out = {}, []
    for r in notes.itertuples():
        for car in t.cars_in(r.msg):
            noted.setdefault((r.year, t.event_key(r.year, r.event), int(car)), []).append(r.lap)
    team = {(y, e, d): x for (y, e, d), x in laps.groupby(["year", "event", "drv"]).team.last().items()}
    total = laps[laps.finished].groupby(["year", "event"]).lap.max().to_dict()
    for y in range(2018, 2026):
        file = json.loads((g.DATA / "reference" / f"results-{y}.json").read_text(encoding="utf-8"))
        same = pd.DataFrame([dict(theirs=c["team"], ours=team.get((y, e, c["code"]))) for e, r in file.items() for c in r["cars"]]).dropna()
        ours = same.groupby("theirs").ours.agg(lambda s: s.mode().iloc[0]).to_dict()
        for e, r in file.items():
            for c in r["cars"]:
                done = int(c["laps"])
                near = any(done - 1 <= n <= done + 2 for n in noted.get((y, e, int(c["number"])), []) if n == n)
                out.append(dict(year=y, event=e, date=r["date"], drv=c["code"], team=team.get((y, e, c["code"])) or ours.get(c["team"], c["team"]), laps=done, race_laps=total.get((y, e)),
                                status=c["status"],
                                end=Y.kind(c["status"], c["place"], near), noted=near))
    return pd.DataFrame(out)


def family_names():
    """Season -> plain family name -> driver code."""
    out = {}
    for y in range(2018, 2026):
        tree = g.tree(str(y))
        for _, body in g.read_many(str(y), {p: b for p, b in tree.items() if p.endswith("Race/drivers.json")}):
            for d in json.loads(body)["drivers"]:
                if d.get("ln"):
                    out.setdefault(y, {})[plain(d["ln"])] = d["driver"]
        out[y] |= {k: c for k, c in (("zhou", "ZHO"), ("hulkenberg", "HUL"), ("perez", "PER"), ("sainz", "SAI")) if c in out[y].values()}
    return out


def sectors(y):
    """From the timing feed of qualifying: official sector times of each car's best lap, and its best lap time and highest speed at the speed trap."""
    tree, out = g.tree(str(y)), []
    where = {t.event_key(y, p.split("/")[0]): p for p in tree if p.endswith("/Qualifying/session_laptimes.json")}
    raw = tel.read_json(str(y), tree, list(where.values()))
    for e, p in where.items():
        d = pd.DataFrame({k: raw[p][k] for k in ("drv", "team", "time", "s1", "s2", "s3", "vst")})
        d[["time", "s1", "s2", "s3", "vst"]] = d[["time", "s1", "s2", "s3", "vst"]].apply(pd.to_numeric, errors="coerce")
        top = d.groupby("drv").vst.max()
        d = d.dropna(subset=["time", "s1", "s2", "s3"])
        d["kmh"] = d.drv.map(top)
        out.append(d.loc[d.groupby("drv").time.idxmin()].assign(year=y, event=e))
    return pd.concat(out)


if __name__ == "__main__":
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[laps.session == "Race"]
    assert laps.year.max() <= 2025, "2026 is locked"
    s = pd.read_parquet(g.DATA / "tables" / "sessions.parquet")
    s = s[(s.session == "Race") & (s.year <= 2025)]
    date = {(y, t.event_key(y, e)): d[:10] for y, e, d in zip(s.year, s.event, s.start_local)}
    jobs = [(k, with_traffic(d).reset_index(drop=True)) for k, d in laps.groupby(["year", "event"])]
    with ProcessPoolExecutor(6) as ex:
        a, b = ex.map(race_pace, jobs), ex.map(speeds, jobs)
        pace, seen = pd.DataFrame([r for x in a for r in x]), list(b)
        best = pd.concat(ex.map(sectors, range(2018, 2026)), ignore_index=True)
    circuits, telemetry = pd.DataFrame([c for c, _ in seen if c]), pd.DataFrame([r for _, x in seen for r in x])
    best = best[[k in date for k in zip(best.year, best.event)]].reset_index(drop=True)
    times, read = fia_qualifying(laps, family_names())
    times, trap = compare(times, read, best)
    for name, d in dict(pace=pace, circuits=circuits, telemetry=telemetry, qualifying=times, trap=trap, sectors=best, cars=cars(laps)).items():
        d["date"] = [date.get(k) or own for k, own in zip(zip(d.year, d.event), d.get("date", [None] * len(d)))]
        assert d.date.notna().all(), name
        d.to_parquet(g.DATA / "shared" / f"season_{name}.parquet")
        print(name, len(d), "rows,", d.groupby("year").event.nunique().to_dict())
