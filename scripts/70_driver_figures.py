"""One figure a race for driver progress, pressure and rain, 2018 to 2025. Kept outside the repo, in f1data/shared/form_pace.parquet and form_change.parquet."""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import form as F
from f1ri import gitstore as g
from f1ri import text as t


def one(job):
    (y, e), race = job
    pace, change = F.race_rows(race)
    wet = bool(race[race.clean].compound.isin(F.WET).mean() > 0.2)
    return [r | dict(year=y, event=e, wet=wet) for r in pace], [r | dict(year=y, event=e) for r in change]


if __name__ == "__main__":
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps = laps[laps.session == "Race"]
    assert laps.year.max() <= g.LAST, "2026 is locked"
    with ProcessPoolExecutor(g.WORKERS) as ex:
        done = list(ex.map(one, laps.groupby(["year", "event"])))
    pace, change = (pd.DataFrame([r for d in done for r in d[k]]) for k in (0, 1))
    change = F.rain_against_dry(change, pace)
    s = pd.read_parquet(g.DATA / "tables" / "sessions.parquet")
    s = s[(s.session == "Race") & (s.year <= g.LAST)]
    date = {(y, t.event_key(y, e)): d[:10] for y, e, d in zip(s.year, s.event, s.start_local)}
    pace["date"], change["date"] = ([date.get(k) for k in zip(d.year, d.event)] for d in (pace, change))
    assert pace.date.notna().all() and change.date.notna().all()
    pace.to_parquet(g.DATA / "shared" / "form_pace.parquet")
    change.to_parquet(g.DATA / "shared" / "form_change.parquet")
    print(len(done), "races,", len(pace), "comparisons with a teammate,", change.groupby("kind").size().to_dict())
