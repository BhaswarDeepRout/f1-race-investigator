"""The files behind teammate comparison, car strengths and true race pace for each race in the app."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import compare as C
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import pace as P

OUT = g.ROOT / "web" / "public" / "data" / "races"


def tidy(x):
    """Rounded to what the page can show, with None for a number that does not exist."""
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [tidy(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 4) if np.isfinite(x) else None
    return int(x) if isinstance(x, np.integer) else x


def write(race, what, data):
    (OUT / f"{race['id']}-{what}.json").write_text(json.dumps(tidy(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")


def build(race):
    r = L.Race(race)
    table = L.of_race(pd.read_parquet(g.DATA / "shared" / "laps.parquet"), race).reset_index(drop=True)
    removed = r.table[~r.table.usable & r.table.clean]
    clean = r.table[r.table.clean].groupby("team").size()
    cars = C.strengths(r)
    for name, row in cars["teams"].items():
        row["clean"] = int(clean[name])
    write(race, "cars", cars | dict(clear=L.CLEAR, least=C.TEAM_LAPS, removed={k: int(v) for k, v in removed.groupby("team").size().items()}))
    f, again = P.fit(table), P.draws(table)
    wide = {c: P.spread(v) for c, v in again.items()}
    s, k = P.steps(f), len(f["tyres"])
    level = s.pace.mean()
    teams = C.teammates(r)
    for x in teams:  # the same pair in true race pace; plus means that the first driver was faster, as in the gap on shared laps
        a, b = x["drivers"]
        if a in s.index and b in s.index:
            low, high = P.spread(again[b] - again[a])
            x["pace"] = dict(gap=s.pace[b] - s.pace[a], low=low, high=high, laps=[int(s.laps[a]), int(s.laps[b])])
    write(race, "mates", dict(edges=C.edges(r.corners), sectors=r.sectors, teams=teams))
    drivers = [dict(code=c, laps=x.laps, raw=x.raw, tyre=x.tyre, lap=x.lap, traffic=x.traffic, pace=x.pace, low=level + wide[c][0], high=level + wide[c][1])
               for c, x in s.sort_values("pace").iterrows()]
    known = set(s.index)
    few = {c: int(n) for c, n in table[table.clean].groupby("drv").size().items() if c not in known} | {c: 0 for c in set(table.drv[table.finished]) - set(table.drv[table.clean]) - known}
    write(race, "pace", dict(drivers=drivers, too_few=few, least=P.ENOUGH, used=len(f["d"]), clean=int(table.clean.sum()), near=P.NEAR, traffic=f["b"]["traffic"],
                             wear={t[0]: f["b"]["tyre"][k + i] for i, t in enumerate(f["tyres"])}))
    return race["id"], len(removed), len(drivers), few


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(build, L.races("replay_races")):
            print(*r)
    for f in sorted(OUT.glob("*-*-*-*.json")):
        print(f.name, round(f.stat().st_size / 1024, 1), "KB")
