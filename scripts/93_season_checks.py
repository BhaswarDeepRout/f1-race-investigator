"""The checks of batch 6. Writes results/fit_check.json, upgrades_check.json, development_check.json, setup_check.json and reliability_check.json.

    python scripts/93_season_checks.py dev            the same code on 2021 to 2023, printed and not saved
    python scripts/93_season_checks.py [name ...]     on 2024 and 2025
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import reliability as Y
from f1ri import season as N
from f1ri import text as t

APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
DEV = "dev" in sys.argv
YEARS, ROUNDS, SHUFFLES = (2021, 2022, 2023) if DEV else (2024, 2025), 4000, 500
OF_APP = set(APP.values())
SPREAD = tuple(json.loads((g.ROOT / "results" / "season_settings.json").read_text(encoding="utf-8"))["spread_kmh"].values())


def table(name):
    d = pd.read_parquet(g.DATA / "shared" / f"season_{name}.parquet")
    assert d.year.max() <= g.LAST, "2026 is locked"
    return d[d.year <= max(YEARS)].reset_index(drop=True)


def ranged(v, digits=3):
    """One figure a race, with a 95% range from drawing whole races again."""
    v = np.asarray(v, float)
    s = v[np.random.default_rng(0).integers(0, len(v), (ROUNDS, len(v)))].mean(1)
    return dict(value=round(float(v.mean()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)), digits))


def write(name, data):
    print(name, json.dumps(data, ensure_ascii=False))
    if not DEV:
        (g.ROOT / "results" / f"{name}_check.json").write_text(json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def unseen(d):
    return ~pd.Series([k in OF_APP for k in zip(d.year, d.event)], index=d.index)


def per_race(d, cols):
    return d.groupby(["year", "event"])[cols].mean()


# --- Track fit ---

def forecasts(slowed=True):
    """`slowed=False` leaves Monaco 2025 out, both as a race to predict and as one to learn from."""
    level, circuits, out = N.race_level(table("pace")), N.Circuits(table("circuits")), []
    level = level if slowed else level[(level.year != N.SLOWED[0]) | (level.event != N.SLOWED[1])]
    for r in level[level.year.isin(YEARS)].drop_duplicates(["year", "event"]).itertuples():
        f = N.forecast(level, circuits, r.year, r.event, r.date)
        if len(f):
            out.append(f.merge(level[(level.year == r.year) & (level.event == r.event)][["team", "v"]], on="team").assign(year=r.year, event=r.event))
    return pd.concat(out, ignore_index=True)


def misses(d):
    for k in ("fit", "recent", "average", "last"):
        d["miss_" + k] = (d[k] - d.v).abs()
        d["order_" + k] = d.groupby(["year", "event"])[k].rank() - d.groupby(["year", "event"]).v.rank()
    return d


def fit():
    d, m = misses(forecasts()), [f"miss_{k}" for k in ("fit", "recent", "average", "last")]

    def one(q):
        return dict(miss_percent={k[5:]: round(float(v), 3) for k, v in per_race(q, m).mean().items()},
                    places_off={k: round(float(per_race(q.assign(o=q["order_" + k].abs()), "o").mean()), 2) for k in ("fit", "recent", "average", "last")})

    q = d[unseen(d)]
    r = per_race(q, m)
    helps = ranged(r.miss_recent - r.miss_fit, 4)
    page = r.miss_fit if helps["low"] > 0 else r.miss_recent  # the page uses the circuit only if it helped
    n = misses(forecasts(slowed=False))
    normal = per_race(n[unseen(n)], m)
    use = "miss_fit" if helps["low"] > 0 else "miss_recent"
    write("fit", dict(races=len(r), forecasts=len(q), **one(q), page="fit" if helps["low"] > 0 else "recent",
                      page_better_than_last=ranged(r.miss_last - page), page_better_than_average=ranged(r.miss_average - page, 4),
                      better_than_last=ranged(r.miss_last - r.miss_fit), better_than_average=ranged(r.miss_average - r.miss_fit),
                      circuit_helps=helps, without_monaco_2025=dict(races=len(normal), miss_percent={k[5:]: round(float(v), 3) for k, v in normal.mean().items()},
                                                                    page_better_than_last=ranged(normal.miss_last - normal[use]), page_better_than_average=ranged(normal.miss_average - normal[use], 4),
                                                                    circuit_helps=ranged(normal.miss_recent - normal.miss_fit, 4)),
                      app_races={k: one(x) if len(x) else None for k, (y, e) in APP.items() for x in [d[(d.year == y) & (d.event == e)]]}))


# --- Upgrade tracker and development race ---

def seasons(level):
    """Every team's season with the kind of circuit taken out."""
    c = N.Circuits(table("circuits"))
    return {y: N.without_circuit(d, c) for y, d in level[level.year.isin(YEARS)].groupby("year")}


def reports(done, kind):
    """What the page reports for each team and season, how often random orders of the same races report something, and how many teams of a season they report together."""
    rows, alone, together = [], [], []
    for y, d in done.items():
        dates = sorted(d.date.unique())
        found = np.zeros(SHUFFLES)
        mixed = N.orders(len(dates), SHUFFLES, 100 + y)  # one new order of the season for all teams, so that what teams share stays shared
        for team, m in d.groupby("team"):
            v = m.sort_values("date").v.to_numpy(float)
            if not N.enough(len(v)):
                continue
            p = N.chance_of(v, kind)
            usual = v[N.orders(len(v), 2000, 0)]
            limit = np.quantile(N.step(usual)[0] if kind == "step" else np.abs(N.trend(usual)), 1 - N.SURE)
            have = np.flatnonzero(np.isin(dates, m.date))
            place = {n: i for i, n in enumerate(have)}
            other = v[np.array([[place[n] for n in o if n in place] for o in mixed])]
            hit = (N.step(other)[0] if kind == "step" else np.abs(N.trend(other))) > limit
            alone.append(hit.mean())
            found += hit
            clear, k, size = (float(x[0]) for x in N.step(v[None]))
            m = m.sort_values("date")
            first, last = N.starts(v)
            rows.append(dict(year=int(y), team=team, races=len(v), p=p, reported=p <= N.SURE, before=int(k), event=m.event.iloc[int(k)], date=m.date.iloc[int(k)],
                             first=m.event.iloc[first], last=m.event.iloc[last],
                             size=size if kind == "step" else float(N.trend(v[None])[0])))
        together.append(found)
    return pd.DataFrame(rows), float(np.mean(alone)), np.sum(together, axis=0)


def in_qualifying(r, kind, quali):
    """The same change in qualifying, which the feature never reads."""
    m = quali[r.year]
    m = m[m.team == r.team].sort_values("date")
    if kind == "step":
        a, b = m.v[m.date < r.date], m.v[m.date >= r.date]
        return float(b.mean() - a.mean()) if len(a) and len(b) else np.nan
    return float(N.trend(m.v.to_numpy(float)[None])[0])


def without_slowed(kind):
    """The season with Monaco 2025 again, without that race. Some cars drove slowly on purpose there. The kind of circuit is worked out again too."""
    y, event = N.SLOWED
    if y not in YEARS:
        return pd.DataFrame(columns=["reported", "size"])
    level = N.race_level(table("pace"))
    level = level[(level.year == y) & (level.event != event)]
    return reports({y: N.without_circuit(level, N.Circuits(table("circuits")))}, kind)[0]


def changes(kind):
    done, quali = seasons(N.race_level(table("pace"))), seasons(N.qualifying_level(table("qualifying")))
    rows, alone, together = reports(done, kind)
    rows["qualifying"] = [in_qualifying(r, kind, quali) for r in rows.itertuples()]
    q = rows[rows.reported]
    n, same = len(q), int((np.sign(q["size"]) == np.sign(q.qualifying)).sum())
    left = {y: d[unseen(d)] for y, d in done.items()}
    without, normal = reports(left, kind)[0], without_slowed(kind)

    def named(r, kept=None):
        out = dict(year=r.year, team=r.team, event=r.event if kind == "step" else None, percent=round(r.size_, 2), p=round(r.p, 4))
        return out | (dict(first=r.first, last=r.last) if kind == "step" else {}) | (dict(qualifying=round(r.qualifying, 2)) if kept is None else dict(reported=bool(r.reported)))

    return rows, dict(teams=len(rows), reported=n, by_chance=round(float(together.mean()), 1), shuffled_share=round(alone, 4), as_many_by_chance=round(float((together >= n).mean()), 4),
                      same_way_in_qualifying=same, without_the_app_races=int(without.reported.sum()),
                      found=[named(r) for r in q.rename(columns={"size": "size_"}).itertuples()],
                      without_monaco_2025=dict(reported=int(rows.reported[rows.year != N.SLOWED[0]].sum() + normal.reported.sum()) if len(normal) else None,
                                               teams=[named(r, True) for r in normal.rename(columns={"size": "size_"}).itertuples()]))


def big_packages(done):
    """Pace after races at which a team declared at least three different parts, against races at which it declared none: the next three dry races minus the three before."""
    parts, out = json.loads((g.DATA / "shared" / "season_parts.json").read_text(encoding="utf-8")), []
    for y, d in done.items():
        for team, m in d.groupby("team"):
            m = m.sort_values("date")
            v = m.v.to_numpy(float)
            for i in range(3, len(m) - 2):
                said = parts.get(f"{y}/{m.event.iloc[i]}", {}).get("teams", {}).get({"RB": "Racing Bulls"}.get(team, team))
                if said is not None and (len(set(said)) >= 3 or not said):
                    out.append(dict(year=y, event=m.event.iloc[i], big=bool(said), change=v[i : i + 3].mean() - v[i - 3 : i].mean()))
    d = pd.DataFrame(out)
    a, b = (d[d.big == k].groupby(["year", "event"]).change.agg(["mean", "size"]) for k in (True, False))
    both = a.index.intersection(b.index)
    return dict(races=len(both), big=int(d.big.sum()), none=int((~d.big).sum()), change=ranged(a["mean"][both]), without=ranged(b["mean"][both]), difference=ranged(a["mean"][both] - b["mean"][both]))


def upgrades():
    rows, out = changes("step")
    write("upgrades", out | (dict(declared=big_packages(seasons(N.race_level(table("pace"))))) if not DEV else {}))


def development():
    rows, out = changes("trend")
    d = forecasts()
    d["miss_recent"], d["miss_average"] = (d.recent - d.v).abs(), (d.average - d.v).abs()
    r, n = per_race(d[unseen(d)], ["miss_recent", "miss_average"]), misses(forecasts(slowed=False))
    n = per_race(n[unseen(n)], ["miss_recent", "miss_average"])
    out["without_monaco_2025"]["better_than_average"] = ranged(n.miss_average - n.miss_recent, 4)
    app = per_race(d, ["miss_recent", "miss_average"])
    write("development", dict(races=len(r), miss_percent=dict(recent=round(float(r.miss_recent.mean()), 3), average=round(float(r.miss_average.mean()), 3)),
                              better_than_average=ranged(r.miss_average - r.miss_recent, 4), **out,
                              app_races={k: {n[5:]: round(float(v), 3) for n, v in app.loc[key].items()} if key in app.index else None for k, key in APP.items()}))


# --- Set-up guess ---

def official():
    """What the guess is checked against, both from qualifying and never read by the feature: the FIA's speed trap, and official sector times.
    The second is how much a team loses in the sector with the least full throttle, compared with the sector with the most."""
    full, b = table("circuits").set_index(["year", "event"])[["full_1", "full_2", "full_3"]], table("sectors")
    u = full.reindex(pd.MultiIndex.from_frame(b[["year", "event"]])).to_numpy(float)
    b, u = b[np.isfinite(u).all(1)], u[np.isfinite(u).all(1)]
    s, i = 100 * np.log(b[["s1", "s2", "s3"]].to_numpy(float)), np.arange(len(b))
    return dict(speed_trap=N.against(table("trap"), "kmh", "max"), slow_corners=N.against(b.assign(v=s[i, u.argmin(1)] - s[i, u.argmax(1)]), "v"))


def setup():
    """The guess, and each of the two speeds it is made of on its own. The guess is worth something only if it beats both and the team's usual guess."""
    lean = N.leaning(table("telemetry"))
    lean["guess"] = N.guess(lean, SPREAD)
    lean["usual"] = N.usual_before(lean, "guess")
    lean["straights_only"], lean["corners_only"] = lean.straight, -lean.corner  # slow in corners leans to straight-line speed, as in the guess
    out = {}
    for name, source in official().items():
        q = source.assign(usually=N.usual_before(source, "v"))
        d = lean.merge(q, on=["year", "date", "event", "team"])
        d = d[d.year.isin(YEARS)].assign(moved=lambda x: x.guess - x.usual, other=lambda x: x.v - x.usually)

        def order(a, b, d=d):
            """Agreement of two orders of the teams in each race: 1 is the same order, 0 is no connection."""
            x = d.dropna(subset=[a, b])
            x = x[x.groupby(["year", "event"]).team.transform("size") >= 6]
            return x.groupby(["year", "event"])[[a, b]].apply(lambda t: t[a].corr(t[b], method="spearman")).dropna()

        def keep(s):
            return s[[k not in OF_APP for k in s.index]]

        same, usual, change, alone = order("guess", "v"), order("usual", "v"), order("moved", "other"), {k: order(k, "v") for k in ("straights_only", "corners_only")}
        both = keep(same).index.intersection(keep(usual).index)
        out[name] = dict(races=len(keep(same)), order_agrees=ranged(keep(same), 2), races_with_usual=len(both), usual_order_agrees=ranged(usual[both], 2),
                         better_than_usual=ranged(same[both] - usual[both], 2), **{k: ranged(keep(v), 2) for k, v in alone.items()},
                         **{f"{k}_better_by": ranged(keep(v - same), 2) for k, v in alone.items()},
                         change_races=len(keep(change)), change_agrees=ranged(keep(change), 2),
                         app_races={k: dict(order=round(float(same[key]), 2), **{n: round(float(v[key]), 2) for n, v in alone.items()},
                                           change=round(float(change[key]), 2) if key in change.index else None)
                                   if key in same.index else None for k, key in APP.items()})
    write("setup", out)
    if DEV:  # kept beside the settings, because the page quotes it
        f = g.ROOT / "results" / "season_settings.json"
        kept = json.loads(f.read_text(encoding="utf-8")) | dict(setup_guess_on_2021_to_2023=out["speed_trap"] | dict(app_races=None))
        f.write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8", newline="\n")


# --- Reliability ---

def before(cars, year, date):
    """What is known when a race begins: this season and the one before."""
    return cars[(cars.date < date) & (cars.year >= year - 1) & (cars.end != "did not start")]


def reliability():
    cars, out = table("cars"), []
    cars["team"] = cars.team.map(lambda x: Y.SAME.get(x, x))
    cars["stop"] = [Y.unexplained(e, n) for e, n in zip(cars.end, cars.noted)]
    for (y, e, date), q in cars[cars.year.isin(YEARS) & (cars.end != "did not start")].groupby(["year", "event", "date"]):
        old = before(cars, y, date)
        field, n = old.stop.mean(), old.groupby("team").stop.agg(["sum", "size"])
        for r in q.itertuples():
            k, m = n.loc[r.team] if r.team in n.index else (0, 0)
            out.append(dict(year=y, event=e, stop=r.stop, field=field, team=Y.share(int(k), int(m), field)[0]))
    d = pd.DataFrame(out)
    for k in ("field", "team"):
        d["loss_" + k] = -np.where(d.stop, np.log(d[k]), np.log(1 - d[k]))
    r = per_race(d[unseen(d)], ["loss_field", "loss_team"])
    now = cars[cars.year.isin(YEARS)]
    laps = pd.read_parquet(g.DATA / "shared" / "results.parquet")  # our own count of laps, from the timing data
    laps = laps[laps.session == "Race"].set_index(["year", "event", "drv"]).laps
    both = [(int(laps.get(k, 0)), n) for k, n, e in zip(zip(now.year, now.event, now.drv), now.laps, now.end) if e != "did not start"]
    past = cars[(cars.year <= 2023) & cars.end.isin(("mechanical", "crash"))]
    write("reliability", dict(races=len(r), starts=int(unseen(d).sum()), stops=int(d[unseen(d)].stop.sum()), log_loss={k: round(float(r["loss_" + k].mean()), 4) for k in ("team", "field")},
                              better_than_field=ranged(r.loss_field - r.loss_team, 4), ends={k: int(v) for k, v in now.end.value_counts().items()},
                              laps_agree=dict(same=sum(a == b for a, b in both), all=len(both)),
                              notes_and_causes=dict(noted=int(past.noted.sum()), of_them_crash=int((past.noted & (past.end == "crash")).sum()), crashes=int((past.end == "crash").sum())),
                              app_races={k: dict(expected=round(float(q.team.sum()), 1), by_field=round(float(q.field.sum()), 1), stopped=int(q.stop.sum()), starts=len(q))
                                         for k, (y, e) in APP.items() for q in [d[(d.year == y) & (d.event == e)]] if len(q)}))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a != "dev"]
    for f in (fit, upgrades, development, setup, reliability):
        if not names or f.__name__ in names:
            f()
