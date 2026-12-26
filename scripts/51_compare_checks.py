"""Teammate comparison, car strengths and ghost lap, each checked on races that were not used to build it. Writes results/compare_checks.json."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import compare as C
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import telemetry as tel
from f1ri import text as t
from f1ri import windows as W


def one(race):
    """Everything that needs full telemetry, for one unseen race."""
    r = L.Race(race)
    half = r.table.lap.to_numpy() <= np.median(r.table.lap[r.table.clean & r.table.usable])
    first, second = (C.strengths(r, only=m, ranges=False)["teams"] for m in (half, ~half))
    kinds = {s["kind"] for s in C.sections(r)}
    halves = [dict(race=r.id, team=n, kind=k, first=first[n]["seconds"][i], second=second[n]["seconds"][i])
              for n in first if "seconds" in first[n] and "seconds" in second.get(n, {}) for i, k in enumerate(C.KINDS) if k in kinds]
    return C.sector_check(r), C.ghost_check(r), pd.DataFrame(halves)


def trap(y):
    """Order of the teams by top speed from telemetry, against the official speed trap, for each race of a season."""
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet")
    laps, tree, out = laps[(laps.year == y) & (laps.session == "Race") & laps.clean], g.tree(str(y)), []
    where = {t.event_key(y, p.split("/")[0]): p for p in tree if p.endswith("/Race/session_laptimes.json")}
    raw = tel.read_json(str(y), tree, list(where.values()))
    for key, p in where.items():
        file = g.DATA / "points" / str(y) / f"{key}.npz"
        if not file.exists():
            continue
        z = np.load(file)
        ours = pd.DataFrame(dict(team=z["team"], top=np.nanmax(W.unpack(z["points"])[..., 0], axis=1)))
        q = pd.DataFrame({k: raw[p][k] for k in ("drv", "lap", "vst")})
        q = q.assign(lap=pd.to_numeric(q.lap), vst=pd.to_numeric(q.vst, errors="coerce")).merge(laps[laps.event == key][["drv", "lap", "team"]], on=["drv", "lap"])
        a, b, n = ours.groupby("team").top.median(), q.groupby("team").vst.median(), q.groupby("team").vst.count()
        both = [x for x in a.index if n.get(x, 0) >= C.TEAM_LAPS]
        if len(both) >= 8:
            out.append(dict(year=y, event=key, teams=len(both), agree=float(spearmanr(a[both], b[both])[0]), gap=float(np.median(a[both] - b[both]))))
    return out


def ranged(v, name=lambda x: float(np.mean(x)), rounds=5000, size=5):
    """A figure with its 95% range: whole blocks of neighbouring rows are resampled."""
    v, rng = np.asarray(v), np.random.default_rng(0)
    s = [name(v[L.blocks(np.arange(len(v)), size, rng)]) for _ in range(rounds)]
    return dict(value=round(name(v), 3), low=round(float(np.quantile(s, 0.025)), 3), high=round(float(np.quantile(s, 0.975)), 3))


if __name__ == "__main__":
    unseen, app = L.races("check_races"), {(r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
    with ProcessPoolExecutor(5) as ex:
        far = [ex.submit(trap, y) for y in (2024, 2025)]
        parts = list(ex.map(one, unseen))
        traps = pd.DataFrame([r for f in far for r in f.result() if (r["year"], r["event"]) not in app])
    mates, ghosts, halves = (pd.concat(x, ignore_index=True) for x in zip(*parts))
    out = dict(unseen_races=[r["id"] for r in unseen])
    miss = {k: (mates[k] - mates.real).abs() for k in ("telemetry", "even")}
    middle = mates.groupby(["race", "team", "sector"])[["real", "telemetry", "even"]].median()
    middle = middle[mates.groupby(["race", "team", "sector"]).size() >= C.SHARED]
    clear = middle[middle.real.abs() >= 0.1]
    out["teammates"] = dict(
        lap_pairs=int(len(mates) / 2), teams=int(len(middle) / 2), typical_miss_one_lap_s=ranged(miss["telemetry"]), typical_miss_even_spread_s=ranged(miss["even"]),
        better_by_s=ranged(miss["even"] - miss["telemetry"]),
        typical_miss_middle_of_race_s=round(float((middle.telemetry - middle.real).abs().mean()), 3), even_spread_middle_of_race_s=round(float((middle.even - middle.real).abs().mean()), 3),
        same_teammate_ahead=f"{int((np.sign(clear.telemetry) == np.sign(clear.real)).sum())} of {len(clear)}", counted_when="the official gap is at least 0.1 seconds")
    off = {k: ghosts[k].abs() for k in ("own", "field")}
    out["ghost"] = dict(laps=len(ghosts), typical_miss_s=ranged(off["own"]), typical_miss_field_lap_s=ranged(off["field"]), better_by_s=ranged(off["field"] - off["own"]),
                        nine_of_ten_within_s=round(float(off["own"].quantile(0.9)), 3),
                        typical_miss_m=round(float((off["own"] * ghosts.speed / 3.6).mean()), 1), by_race={k: round(float(v), 3) for k, v in off["own"].groupby(ghosts.race).mean().items()})
    known, blind = (halves.second - halves["first"]).abs(), halves.second.abs()
    out["strengths"] = dict(
        trap_races=len(traps), trap_agreement=ranged(traps.agree, size=1), trap_lowest=round(float(traps.agree.min()), 2), trap_middle=round(float(traps.agree.median()), 2),
        halves=dict(values=len(halves), miss_from_first_half_s=ranged(known, size=4), miss_field_average_s=ranged(blind, size=4), better_by_s=ranged(blind - known, size=4),
                    by_kind={k: [round(float(known[halves.kind == k].mean()), 3), round(float(blind[halves.kind == k].mean()), 3)] for k in C.KINDS if (halves.kind == k).any()}))
    (g.ROOT / "results" / "compare_checks.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    print(traps.sort_values("agree").head(5).to_string())
