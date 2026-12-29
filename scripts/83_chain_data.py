"""The files behind the five pages of batch 5: web/public/data/races/<race>-racecraft.json, -overtake.json, -following.json, -safety.json and -turning.json."""

import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import chances as C
from f1ri import following as F
from f1ri import gitstore as g
from f1ri import passing as R
from f1ri import racecraft as K
from f1ri import safety as Z
from f1ri import slow as S

X = importlib.import_module("82_chain_checks")
write = importlib.import_module("66_incident_data").write
WEB = g.ROOT / "web" / "public" / "data"
AROUND, LEAST = 10, 3  # laps in which a clear lap may be compared, and how many of each kind a driver needs


def kind(tyre):
    """The first letter of a tyre, or "?" where the source has none."""
    return tyre[0] if isinstance(tyre, str) and tyre else "?"


def of(name, y, e):
    d = X.table(name)
    return d[(d.year == y) & (d.event == e)].reset_index(drop=True)


def where(f, r):
    """The part of the lap where one car got past the other for good, from the full telemetry of both. None when it is missing."""
    when = []
    for c in (r.on, r.by):
        q, p = f.table[(f.table.drv == c) & (f.table.lap == r.lap)], f.lap(c, r.lap)
        if q.empty or p is None or np.isnan(p[:, 0]).mean() > 0.3:
            return None
        q = q.iloc[0]
        when.append(q.lST + np.cumsum(S.seconds(p[:, 0], float(q.sesT - q.lST), f.step)))
    ahead = np.flatnonzero(when[1] - when[0] >= 0)
    return float((ahead[-1] + 1) / len(when[0])) if len(ahead) else 0.0


def racecraft(race, y, e, f, laps):
    swaps, chances = of("chain_swaps", y, e), of("chain_pass", y, e)
    grid, after = X.grids()[y, e], K.order_after(laps, 1)
    codes = sorted(set(laps.drv))
    passes = [dict(lap=int(r.lap), by=r.by, on=r.on, gap=r.gap, after=r.after, at=where(f, r)) for r in K.counted_as_overtakes(swaps).itertuples()]
    write(race, "racecraft", dict(starts=K.starts(grid, after), not_on_grid=[c for c in codes if c not in grid], passes=passes,
                                  not_counted=swaps[~swaps.why.isin(K.COUNTED)].why.value_counts().to_dict(),
                                  drivers={c: dict(made=sum(p["by"] == c for p in passes), lost=sum(p["on"] == c for p in passes),
                                                    defending=K.defending(chances, c), attacking=K.attacking(chances, c)) for c in codes}))
    return len(passes)


def overtake(race, y, e, f, laps):
    rows, d = X.table("chain_pass"), C.counted(of("chain_pass", y, e))
    m = C.Passing(rows, y)
    p, usual = m.chance(d), m.usual(d)
    x = (C.pass_inputs(d, usual) - m.middle) / m.scale * m.model.coef_[0]
    push = dict(usual=[0], pace=[1, 2], gap=[3], tyres=[4, 5], queue=[6])
    out = [dict(lap=int(r.lap), front=r.front, back=r.back, gap=r.gap, edge=r.edge if r.edge == r.edge else None, front_age=r.front_age, back_age=r.back_age,
                front_kind=kind(r.front_kind), back_kind=kind(r.back_kind),
                queue=bool(r.front_gap < 1),
                chance=float(p[i]), usual=float(usual[i]), passed=bool(r.passed),
                push={k: float(x[i, v].sum()) for k, v in push.items()}) for i, r in enumerate(d.itertuples())]
    write(race, "overtake", dict(learned=[int(rows.year.min()), y - 1], close=R.CLOSE, laps=out))
    return len(out)


def following(race, y, e, f, laps):
    rows = X.table("chain_follow")
    rows = rows[~rows.wet]
    b = F.by_race(rows)
    now, teams = b[(b.year == y) & (b.event == e)], {}
    for r in now.itertuples():
        teams.setdefault(r.team, {})[r.kind] = dict(lost=r.lost, held=r.held, laps=int(r.laps), cars=int(r.cars))
    field = {k: F.expected(b[(b.kind == k) & (b.year < y)], "")[0] for k in ("close", "near")}
    sections = json.loads((WEB / "races" / f"{race}-cars.json").read_text(encoding="utf-8"))["sections"]
    kinds = sorted({s["kind"] for s in sections})
    n = f.points.shape[1]
    part = {k: np.concatenate([np.arange(int(s["start"] * n), max(int(s["end"] * n), int(s["start"] * n) + 1)) for s in sections if s["kind"] == k]) for k in kinds}
    q, speeds = f.table[f.table.clean & ~f.table.compound.isin(["INTERMEDIATE", "WET"])], {}
    for _, d in q.groupby("drv"):
        clear = d[R.clear_road(d.ahead_s)]
        for r in d[d.ahead_s < R.CLOSE].itertuples():
            near = clear[(clear.compound == r.compound) & ((clear.lap - r.lap).abs() <= AROUND)].lap
            laps_ = [x for x in (f.lap(r.drv, k) for k in near) if x is not None]
            mine = f.lap(r.drv, r.lap)
            if len(laps_) >= LEAST and mine is not None:
                with np.errstate(all="ignore"):
                    usual = np.nanmedian([v[:, 0] for v in laps_], axis=0)
                    speeds.setdefault(r.team, []).append([float(np.nanmean(mine[part[k], 0] - usual[part[k]])) for k in kinds])
    every = [v for t in speeds.values() for v in t]
    write(race, "following", dict(least=dict(such=F.SUCH, clear=F.CLEAR_LAPS), earlier=field, teams=teams, kinds=kinds, sections=sections, around=AROUND,
                                  speeds={t: dict(laps=len(v), change=np.nanmean(v, axis=0).tolist()) for t, v in speeds.items() if len(v) >= F.SUCH},
                                  all=dict(laps=len(every), change=np.nanmean(every, axis=0).tolist()) if len(every) >= F.SUCH else None))
    return len(teams)


def safety(race, y, e, f, laps):
    tyres, periods = of("pit_stops", y, e), Z.periods(laps)
    tyres = tyres[tyres.session == "Race"]
    found = [dict(first=p["first"], last=p["last"], end=Z.end_of(laps, p, tyres), kinds=p["kinds"], stops=len(Z.during(tyres, p)), cars=Z.luck(laps, p, tyres)) for p in periods]
    _, usual = Z.costs(laps, tyres, periods)
    write(race, "safety", dict(just=Z.JUST, periods=found, lap_time=float(laps.time[laps.clean].median()), usual_stop=dict(stops=len(usual), places=float(np.mean(usual)) if usual else None)))
    return len(found)


def turning(race, y, e, f, laps):
    rows = X.table("chain_win")
    d = rows[(rows.year == y) & (rows.event == e)].reset_index(drop=True)
    d = d.assign(p=C.Winning(rows, y).chance(d))
    shown = C.story(d, laps, C.SWING)
    kept, undone = C.turning_points(d.pivot(index="lap", columns="drv", values="p"), C.SWING)
    write(race, "turning", dict(learned=[int(rows.year.min()), y - 1], swing=C.SWING, back=C.BACK, turns=kept, undone=undone, total=int(d.lap.max()), winner=d[d.won].drv.iloc[0]) | shown)
    return len(shown["points"])


def one(race):
    y, e = X.APP[race]
    f = S.Full(race)
    laps = X.table("laps")
    laps = laps[(laps.year == y) & (laps.event == e) & (laps.session == "Race")].reset_index(drop=True)
    return race, {k.__name__: k(race, y, e, f, laps) for k in (racecraft, overtake, following, safety, turning)}


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(one, X.APP):
            print(*r)
