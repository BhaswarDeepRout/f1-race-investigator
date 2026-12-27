"""Build the shared tables for every race and sprint from 2018 to 2025."""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import tables as T
from f1ri import telemetry as tel
from f1ri import text as t

OUT = g.DATA / "shared"
NAMES = ("laps", "stints", "pit_stops", "gaps", "position_changes", "weather", "results")


def season(y):
    tree = g.tree(str(y))
    where = sorted({p.rsplit("/", 1)[0] for p in tree if p.endswith("/session_laptimes.json") and p.split("/")[1] in ("Race", "Sprint")})
    raw = tel.read_json(str(y), tree, [f"{w}/{k}.json" for w in where for k in ("session_laptimes", "session_info", "weather")])
    out = {n: [] for n in NAMES}
    for w in where:
        if not all(f"{w}/{k}.json" in raw for k in ("session_info", "weather")):
            print(f"left out, files missing: {y} {w}", flush=True)
            continue
        event, session = w.split("/")
        info = raw[f"{w}/session_info.json"]
        laps = T.clean_laps(raw[f"{w}/session_laptimes.json"], info)
        made = dict(laps=laps, stints=T.stints(laps), pit_stops=T.pit_stops(laps, T.track_status(info)), gaps=T.gaps(laps),
                    position_changes=T.position_changes(laps), weather=T.weather(raw[f"{w}/weather.json"], laps), results=T.results(laps))
        for n, d in made.items():
            d.insert(0, "year", y)
            d.insert(1, "event", t.event_key(y, event))
            d.insert(2, "session", session)
            out[n].append(d)
    return {n: pd.concat(v, ignore_index=True) for n, v in out.items()}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(g.WORKERS) as ex:
        made = list(ex.map(season, range(2018, g.LAST + 1)))
    for n in NAMES:
        d = pd.concat([m[n] for m in made], ignore_index=True)
        d.to_parquet(OUT / f"{n}.parquet")
        print(f"{n}: {len(d)} rows, {d.groupby(['year', 'event', 'session']).ngroups} sessions")
    laps = pd.read_parquet(OUT / "laps.parquet")
    print(laps.why_not.replace("", "clean").value_counts().to_string())
