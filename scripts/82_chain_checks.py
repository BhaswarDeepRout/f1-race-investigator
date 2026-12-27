"""The checks of batch 5 on 2024 and 2025, and the app's races alone. Writes results/racecraft_check.json, overtake_check.json, following_check.json, safety_check.json and turning_check.json."""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import chances as C
from f1ri import following as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import racecraft as K
from f1ri import safety as Z
from f1ri import slow as S
from f1ri import text as t

APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
YEARS, ROUNDS = (2024, 2025), 4000


def table(name):
    d = pd.read_parquet(g.DATA / "shared" / f"{name}.parquet")
    assert d.year.max() <= g.LAST, "2026 is locked"
    return d


def published(y, e):
    """The position of every car on every lap, as Jolpica publishes it. Our own order comes from the times at the line, so the two have different sources."""
    return pd.DataFrame(json.loads((g.DATA / "reference" / f"laps-{y}-{e}.json").read_text()), columns=["drv", "lap", "time", "place"])


def names(d):
    return d.year.astype(str) + " " + d.event


def ranged(v, digits=4):
    """Average of one figure for each race, with a 95% range from drawing races again."""
    v = np.asarray(v, float)
    s = v[np.random.default_rng(0).integers(0, len(v), (ROUNDS, len(v)))].mean(1)
    return dict(value=round(float(v.mean()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)), digits))


def seventy(p, y, race):
    """The cases with a chance of 60% to 80%: what was said, and what happened with a range over races."""
    k = (p >= 0.6) & (p < 0.8)
    q = pd.DataFrame(dict(race=np.asarray(race)[k], y=y[k], p=p[k])).groupby("race").agg(n=("y", "size"), hit=("y", "sum"))
    rng = np.random.default_rng(0).integers(0, len(q), (ROUNDS, len(q)))
    s = q.hit.to_numpy()[rng].sum(1) / q.n.to_numpy()[rng].sum(1)
    low, high, said = float(np.quantile(s, 0.025)), float(np.quantile(s, 0.975)), float(p[k].mean())
    return dict(cases=int(k.sum()), races=len(q), said=round(said, 3), happened=round(float(y[k].mean()), 3), low=round(low, 3), high=round(high, 3), holds=bool(low <= said <= high))


def write(name, data):
    (g.ROOT / "results" / name).write_text(json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(name, json.dumps(data, ensure_ascii=False))


def unseen(d):
    return ~names(d).isin([f"{y} {e}" for y, e in APP.values()])


def grids():
    """Final starting grids of the FIA by race, with the grid number of each driver. A place that stayed empty is missing."""
    laps = table("laps")
    laps = laps[(laps.session == "Race") & laps.year.between(2020, 2025)]
    number = {k: {int(a): b for a, b in zip(q.dNum, q.drv)} for k, q in laps.drop_duplicates(["year", "event", "drv"]).groupby(["year", "event"])}
    tree, out = g.tree("DDocs"), {}
    docs = {p: b for p, b in tree.items() if re.fullmatch(r"extracted/202[0-5]/[^/]+/(final|provisional)-starting-grid\.md", p)}
    g.fetch("DDocs", list(docs.values()))
    for p, b in sorted(g.read_many("DDocs", docs), key=lambda x: "/final" in x[0]):  # the final one replaces the provisional one
        y = int(p.split("/")[1])
        k = (y, t.event_key(y, p.split("/")[2]))
        if k in number:
            order = K.grid(b.decode("utf-8", "ignore"), number[k])
            if len(order) >= 15:
                out[k] = {number[k][order[i]]: i for i in sorted(order)}
    return out


def racecraft():
    labels, swaps, laps = json.loads((g.ROOT / "results" / "pass_labels.json").read_text(encoding="utf-8")), table("chain_swaps"), table("laps")
    of = {r: swaps[(swaps.year == S.key_of(r)[0]) & (swaps.event == S.key_of(r)[1])] for r in S.RACES["unseen"] + S.RACES["app"]}
    done = K.agree(labels["events"], of)

    def one(q):
        return dict(events=len(q), agree=sum(e["same"] for e in q), overtakes_labelled=sum(e["label"] == "overtake" for e in q), overtakes_found=sum(e["feature"] == "overtake" for e in q))

    laps = laps[(laps.session == "Race") & laps.year.isin(YEARS)]
    same = every = 0
    for (y, e), d in laps.groupby(["year", "event"]):
        a, b = Z.published(d, 1, published(y, e))
        same, every = same + a, every + b
    write("racecraft_check.json", dict(labelled_by=labels["labelled_by"], unseen=one([e for e in done if e["group"] == "unseen"]), needed=27,
                                       differ=[{k: e[k] for k in ("number", "race", "lap", "back", "front", "label", "reason", "why")} for e in done if not e["same"]],
                                       lap_1_places=dict(source="Jolpica", races=laps.groupby(["year", "event"]).ngroups, same=same, all=every),
                                       grids=len(grids()), app_races={r: one([e for e in done if e["race"] == r]) for r in APP}))


def overtake():
    rows, parts = table("chain_pass"), []
    for y in YEARS:
        m, d = C.Passing(rows, y), C.counted(rows[rows.year == y])
        parts.append(d.assign(p=m.chance(d), usual=m.usual(d)))
    d = pd.concat(parts, ignore_index=True)
    d["race"], v = names(d), d.passed.to_numpy(bool)
    d["gain"] = C.log_loss(d.usual.to_numpy(), v) - C.log_loss(d.p.to_numpy(), v)
    d["loss"], d["usual_loss"] = C.log_loss(d.p.to_numpy(), v), C.log_loss(d.usual.to_numpy(), v)
    k = unseen(d).to_numpy()

    def one(q):
        return dict(laps=len(q), passes=int(q.passed.sum()), expected=round(float(q.p.sum()), 1),
                    log_loss=round(float(q.loss.mean()), 4), usual_log_loss=round(float(q.usual_loss.mean()), 4))

    q = d[k]
    write("overtake_check.json", dict(races=int(q.race.nunique()), **one(q), better_than_usual_rate=ranged(q.groupby("race").gain.mean()),
                                      seventy=seventy(q.p.to_numpy(), q.passed.to_numpy(bool), q.race),
                                      said_and_happened=C.bands(q.p.to_numpy(), q.passed.to_numpy(bool)), app_races={r: one(d[d.race == f"{y} {e}"]) for r, (y, e) in APP.items()}))


def following():
    rows = table("chain_follow")
    b = F.by_race(rows[~rows.wet])
    out = {}
    for kind in ("close", "near"):
        q, made = b[b.kind == kind], []
        for y in YEARS:
            old = q[q.year < y]
            for r in q[q.year == y].itertuples():
                field, team = F.expected(old, r.team)
                made.append(dict(year=y, event=r.event, lost=r.lost, held=r.held, none=abs(r.lost), field=abs(r.lost - field), team=abs(r.lost - team)))
        d = pd.DataFrame(made)
        d["race"] = names(d)
        g_ = d[unseen(d)].groupby("race")[["lost", "held", "none", "field", "team"]].mean()
        own = d.groupby("race")[["lost", "held", "none", "field", "team"]].mean()
        out[kind] = dict(races=len(g_), teams_in_races=int(unseen(d).sum()), lost_s=ranged(g_.lost), car_ahead_explains_s=ranged(g_.held),
                         miss_s={k: round(float(g_[k].mean()), 4) for k in ("none", "field", "team")},
                         better_than_no_loss=ranged(g_.none - g_.field), team_better_than_field=ranged(g_.field - g_.team),
                         app_races={r: {k: round(float(v), 3) for k, v in own.loc[f"{y} {e}"].items()} if f"{y} {e}" in own.index else None for r, (y, e) in APP.items()})
    write("following_check.json", out)


def safety():
    laps, tyres, out, stops, app = table("laps"), table("pit_stops"), [], [], {}
    laps = laps[(laps.session == "Race") & laps.year.isin(YEARS)]
    for (y, e), d in laps.groupby(["year", "event"]):
        name = next((r for r, k in APP.items() if k == (y, e)), None)
        found, changes, theirs = Z.periods(d), tyres[(tyres.year == y) & (tyres.event == e) & (tyres.session == "Race")], published(y, e)
        both = [[Z.published(d, n, theirs) for n in (p["before"], Z.end_of(d, p, changes))] for p in found]
        rows = [dict(same=a[0] + b[0], all=a[1] + b[1]) for a, b in both]
        under, usual = Z.costs(d, changes, found)
        if name:
            app[name] = dict(periods=len(rows),
                             places=sum(r["all"] for r in rows), official=sum(r["same"] for r in rows), stops_under=len(under), under=round(float(np.mean(under)), 2) if under else None,
                             stops_clear=len(usual), clear=round(float(np.mean(usual)), 2) if usual else None)
            continue
        out += rows
        if under and usual:
            stops.append(dict(made=len(under), under=np.mean(under), clear=np.mean(usual)))
    s = pd.DataFrame(stops)
    same, every = sum(r["same"] for r in out), sum(r["all"] for r in out)
    write("safety_check.json", dict(periods=len(out), places=every, source="Jolpica", official=same, share=round(same / every, 5),
                                    stops=dict(races=len(s), made_under=int(s.made.sum()), under=ranged(s.under, 2), clear=ranged(s.clear, 2), cheaper_by=ranged(s.under - s.clear, 2)),
                                    app_races=app))


def by_place(old, now):
    """The baseline: how often a car in that place at that stage of the race won in earlier seasons. Shared so that each lap adds up to 100%."""
    def group(d):
        return pd.Series(np.minimum(d.place, 11), index=d.index), pd.Series(np.minimum((10 * (1 - d.left / d.total)).astype(int), 9), index=d.index)

    old = old[old.groupby(["year", "event", "lap"]).won.transform("any")]
    a, s = group(old)
    seen = old.won.astype(float).groupby([a, s]).agg(["sum", "size"])
    share = ((seen["sum"] + 0.05) / (seen["size"] + 1)).to_dict()
    a, s = group(now)
    p = pd.Series([share.get(k, 0.001) for k in zip(a, s)], index=now.index)
    return (p / p.groupby([now.year, now.event, now.lap]).transform("sum")).to_numpy()


def turning():
    rows, parts = table("chain_win"), []
    for y in YEARS:
        d = rows[rows.year == y]
        d = d[d.groupby(["year", "event", "lap"]).won.transform("any") & (d.left > 0)].reset_index(drop=True)
        parts.append(d.assign(p=C.Winning(rows, y).chance(d), usual=by_place(rows[rows.year < y], d)))
    d = pd.concat(parts, ignore_index=True)
    d["race"] = names(d)
    won = d[d.won].assign(gain=lambda x: np.log(x.p.clip(1e-9)) - np.log(x.usual.clip(1e-9)), loss=lambda x: -np.log(x.p.clip(1e-9)), 
                             usual_loss=lambda x: -np.log(x.usual.clip(1e-9)))
    top = d.loc[d.groupby(["race", "lap"]).p.idxmax()].groupby("race").won.mean()
    lead = d[d.place == 1].groupby("race").won.mean()
    q, w = d[unseen(d)], won[unseen(won)].groupby("race")[["gain", "loss", "usual_loss"]].mean()
    keep = w.index
    swings = {k: [len(v) for v in C.turning_points(x.pivot(index="lap", columns="drv", values="p"), C.SWING)] for k, x in d.groupby("race")}

    def of_swings(races):
        return dict(swings=sum(sum(swings[r]) for r in races), left_out=sum(swings[r][1] for r in races), turning_points=sum(swings[r][0] for r in races))

    write("turning_check.json", dict(races=len(w), log_loss=round(float(w.loss.mean()), 4), usual_log_loss=round(float(w.usual_loss.mean()), 4), better_than_the_place=ranged(w.gain),
                                     favourite_won=ranged(top[keep], 3), leader_won=ranged(lead[keep], 3), favourite_better_than_leader=ranged(top[keep] - lead[keep], 3),
                                     seventy=seventy(q.p.to_numpy(), q.won.to_numpy(bool), q.race), said_and_happened=C.bands(q.p.to_numpy(), q.won.to_numpy(bool)),
                                     swings=of_swings(keep),
                                     app_races={r: dict(laps=int(d[d.race == f"{y} {e}"].lap.nunique()), favourite_won=round(float(top[f"{y} {e}"]), 3), leader_won=round(float(lead[f"{y} {e}"]), 3),
                                                        swings=of_swings([f"{y} {e}"]),
                                                        log_loss=round(float(won[won.race == f"{y} {e}"].loss.mean()), 3),
                                                        usual_log_loss=round(float(won[won.race == f"{y} {e}"].usual_loss.mean()), 3))
                                                for r, (y, e) in APP.items()}))


if __name__ == "__main__":
    for f in (racecraft, overtake, following, safety, turning):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]:
            f()
