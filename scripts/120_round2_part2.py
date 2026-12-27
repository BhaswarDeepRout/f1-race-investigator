"""Round 2, part 2: track fit, development race, turning points, reliability, driver or car, set-up guess, upgrade tracker and rain switch point.

    python scripts/120_round2_part2.py choose [name ...]    settings from 2018 to 2023 only, saved in results/round2_part2_choices.json
    python scripts/120_round2_part2.py try [name ...]       the check on 2022 and 2023, printed and not saved
    python scripts/120_round2_part2.py check [name ...]     the check on 2024 and 2025, saved in results/<name>_check_2.json

A season's settings are chosen without it (2018 to 2023), or fixed before it was read (2024 and 2025).
"""

import importlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import ahead as A
from f1ri import chances as C
from f1ri import drivercar as D
from f1ri import f1db as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import rain as R
from f1ri import reliability as Y
from f1ri import season as N
from f1ri import text as t

MODE = sys.argv[1] if len(sys.argv) > 1 else ""
sys.path.insert(0, str(Path(__file__).resolve().parent))
by_place = importlib.import_module("82_chain_checks").by_place
LAST = 2025 if MODE == "check" else 2023
YEARS = (2024, 2025) if MODE == "check" else (2022, 2023)
CHOICES, ROUNDS, LEAST = g.ROOT / "results" / "round2_part2_choices.json", 4000, 10
APP = {r["id"]: (r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")}
OF_APP = set(APP.values())


def read(name):
    """A table without anything after the last season that this run may see."""
    d = pd.read_parquet(g.DATA / "shared" / f"{name}.parquet")
    d = d[d.year <= LAST].reset_index(drop=True)
    assert d.year.max() <= g.LAST, "2026 is locked"
    return d


def ranged(v, digits=4):
    """One figure a case, with a 95% range from drawing whole cases again."""
    v = np.asarray(v, float)
    s = v[np.random.default_rng(0).integers(0, len(v), (ROUNDS, len(v)))].mean(1)
    return dict(value=round(float(v.mean()), digits), low=round(float(np.quantile(s, 0.025)), digits), high=round(float(np.quantile(s, 0.975)), digits), cases=len(v))


def rounded(x, digits=4):
    return round(float(x), digits)


def unseen(s):
    """Races that are not in the app. `s` is indexed by season and race."""
    return s[[(k[0], k[1]) not in OF_APP for k in s.index]]


def normal(s):
    return s[[(k[0], k[1]) != N.SLOWED for k in s.index]]


def settled(name):
    return json.loads(CHOICES.read_text(encoding="utf-8"))[name]


def best_without(score, years, smallest=True):
    """The best setting (column) overall, and each case's figure with the setting chosen without its season."""
    pick = (lambda s: s.idxmin()) if smallest else (lambda s: s.idxmax())
    own = pd.concat([score.loc[years == y, pick(score[years != y].mean())] for y in sorted(set(years))])
    return pick(score.mean()), own


# --- Track fit and development race -------------------------------------------------------------------------------------------------

LEVELS = A.grid(half=[4.0, 8.0, A.ALWAYS], quali=[0, 0.25, 0.5])
TRENDS = A.grid(half=[4.0, 8.0, A.ALWAYS], quali=[0, 0.25, 0.5], carry=[0.25, 0.5, 1.0], calm=[10.0, 50.0])
CIRCUIT = [dict(pull=p, hold=h) for p in (0, 10.0, 30.0, 100.0) for h in (0, 1.0, 3.0, 10.0, 30.0) if p or h]


def paces(slowed=True):
    level, quali = N.race_level(read("season_pace")), N.qualifying_level(read("season_qualifying"))
    if not slowed:
        level, quali = (d[(d.year != N.SLOWED[0]) | (d.event != N.SLOWED[1])] for d in (level, quali))
    return level, quali, N.Circuits(read("season_circuits"))


def choose_development():
    miss = A.misses(A.all_races(*paces(), range(2019, 2024), LEVELS + TRENDS))
    years = miss.index.get_level_values(0)
    k = [i for i, x in enumerate(LEVELS) if x["half"] == A.ALWAYS]
    (still, own_still), (level, own_level), (trend, own_trend) = (best_without(miss[c], years) for c in (k, list(range(len(LEVELS))), list(miss)))
    return dict(
        setting=LEVELS[level],
        nothing_develops=LEVELS[still],
        miss=rounded(miss[level].mean()),
        miss_nothing_develops=rounded(miss[still].mean()),
        gain=ranged(own_still - own_level),
        with_a_trend=dict(setting=(LEVELS + TRENDS)[trend], miss=rounded(miss[trend].mean()), gain_on_none=ranged(own_level - own_trend)),
    )


def choose_fit():
    plain = settled("development")["setting"]
    d = A.all_races(*paces(), range(2019, 2024), [plain] + [plain | x for x in CIRCUIT])
    miss, one = A.misses(d), d[d.setting == 0]
    best, own = best_without(miss[list(range(1, len(CIRCUIT) + 1))], miss.index.get_level_values(0))
    return dict(
        setting=plain | CIRCUIT[best - 1],
        without_circuit=plain,
        miss=rounded(miss[best].mean()),
        miss_without_circuit=rounded(miss[0].mean()),
        gain=ranged(miss[0].reindex(own.index) - own),
        tried=[x | dict(miss=rounded(miss[i + 1].mean())) for i, x in enumerate(CIRCUIT)],
        average=rounded(A.misses(one, "average")[0].mean()),
        last=rounded(A.misses(one, "last")[0].mean()),
    )


def forecast_check(name, settings):
    """Misses of each race with each of the settings, and of the season average and the last race."""

    def one(slowed):
        d = A.all_races(*paces(slowed), YEARS, list(settings.values()))
        m, first = A.misses(d).rename(columns=dict(enumerate(settings))), d[d.setting == 0]
        return m.assign(average=A.misses(first, "average")[0], last=A.misses(first, "last")[0])

    m, less = one(True), one(False)

    def figures(m):
        return dict(races=len(m), miss_percent={k: rounded(v, 3) for k, v in m.mean().items()}, **{f"better_than_{k}": ranged(m[k] - m[name]) for k in m if k != name})

    return m, figures(unseen(m)) | dict(
        without_monaco_2025=figures(unseen(less)), app_races={k: {a: rounded(b, 3) for a, b in m.loc[key].items()} if key in m.index else None for k, key in APP.items()}
    )


def check_development():
    s = settled("development")
    return forecast_check("development", dict(development=s["setting"], nothing_develops=s["nothing_develops"]))[1]


def check_fit():
    s = settled("fit")
    m, out = forecast_check("fit", dict(fit=s["setting"], without_circuit=s["without_circuit"]))
    q = unseen(m)
    return out | dict(page_better_than_last=ranged(q["last"] - q.without_circuit), page_better_than_average=ranged(q.average - q.without_circuit))


# --- Turning points -----------------------------------------------------------------------------------------------------------------


def given(last):
    """The chances that the model gave in each season from 2020 on, learned from the seasons before it."""
    rows, out = read("chain_win"), []
    for y in range(2020, last + 1):
        d = rows[rows.year == y]
        d = d[d.groupby(["year", "event", "lap"]).won.transform("any") & (d.left > 0)].reset_index(drop=True)
        out.append(d.assign(p=C.Winning(rows, y).chance(d), place_only=by_place(rows[rows.year < y], d)))
    return pd.concat(out, ignore_index=True)


def corrected(d, years):
    out = []
    for y in years:
        power, q = C.power_of(d[d.year < y]), d[d.year == y]
        out.append(q.assign(power=power, new=C.sharper(q.p, [q.year, q.event, q.lap], power)))
    return pd.concat(out)


def turning_figures(d):
    won = d[d.won.astype(bool)]
    loss = pd.DataFrame({k: -np.log(won[k].clip(1e-9)) for k in ("p", "new", "place_only")}).groupby([won.year, won.event]).mean()

    def seventy(k):
        q = d[(d[k] >= 0.6) & (d[k] < 0.8)]
        r = q.groupby(["year", "event"]).won.agg(["sum", "size"]).to_numpy(float)
        i = np.random.default_rng(0).integers(0, len(r), (ROUNDS, len(r)))
        low, high = np.quantile(r[i, 0].sum(1) / r[i, 1].sum(1), [0.025, 0.975])
        said = q[k].mean()
        return dict(laps=len(q), races=len(r), said=rounded(said, 3), happened=rounded(q.won.mean(), 3), low=rounded(low, 3), high=rounded(high, 3), holds=bool(low <= said <= high))

    return loss, dict(
        races=len(loss),
        log_loss=dict(corrected=rounded(loss.new.mean()), as_it_was=rounded(loss.p.mean()), place_only=rounded(loss.place_only.mean())),
        correction_helps=ranged(loss.p - loss.new),
        better_than_the_place=ranged(loss.place_only - loss.new),
        as_it_was_better_than_the_place=ranged(loss.place_only - loss.p),
        seventy=dict(corrected=seventy("new"), as_it_was=seventy("p")),
    )


def choose_turning():
    d = corrected(given(2023), (2021, 2022, 2023))
    return dict(
        setting="one power for all chances of a lap, learned from the earlier seasons", power={int(y): rounded(v, 3) for y, v in d.groupby("year").power.first().items()}, **turning_figures(d)[1]
    )


def check_turning():
    d = corrected(given(LAST), YEARS)
    out = turning_figures(d[[k not in OF_APP for k in zip(d.year, d.event)]])[1]
    app = turning_figures(d)[0]
    return (
        dict(power={int(y): rounded(v, 3) for y, v in d.groupby("year").power.first().items()})
        | out
        | dict(app_races={k: dict(corrected=rounded(app.new[key], 3), as_it_was=rounded(app.p[key], 3)) if key in app.index else None for k, key in APP.items()})
    )


# --- Reliability --------------------------------------------------------------------------------------------------------------------

HOLDS, BACK = (10, 30, 100, 300, 1000, 1e6), (0, 1, 2)


def failures():
    """Every car that started, with how its race ended by F1DB's reason."""
    cars, why, numbers = read("season_cars"), {}, {}
    for y in range(2018, LAST + 1):
        for r in F.season(y):
            for c in r["race"]:
                why[y, r["event"], F.codes().get((y, c["driverId"]))] = numbers[y, r["event"], c.get("driverNumber")] = c.get("reasonRetired") or ""
    if not {*zip(cars.year, cars.event, cars.drv)} <= {*why}:  # a driver whose letters differ between the sources is found by the car's number
        for y in cars.year.unique():
            for e, r in json.loads((g.DATA / "reference" / f"results-{y}.json").read_text(encoding="utf-8")).items():
                why |= {(y, e, c["code"]): numbers[y, e, c["number"]] for c in r["cars"] if (y, e, c["code"]) not in why and (y, e, c["number"]) in numbers}
    cars["found"] = [k in why for k in zip(cars.year, cars.event, cars.drv)]
    cars["why"] = [why.get(k, "") for k in zip(cars.year, cars.event, cars.drv)]
    cars["reason"] = [e if e in ("did not start", "disqualified", "finished") else Y.named(w) for e, w in zip(cars.end, cars.why)]
    return cars, cars[cars.end != "did not start"].assign(line=lambda d: d.team.map(lambda x: Y.SAME.get(x, x)), stop=lambda d: d.reason == "mechanical")


def failure_losses(cars, years, settings):
    """Per race: how surprised each setting and the field's share were by who failed. The field's share uses the same seasons as the setting."""
    rows, said = {}, []
    for (y, date, e), q in cars[cars.year.isin(years)].groupby(["year", "date", "event"]):
        for back, hold in settings:
            old = cars[(cars.date < date) & (cars.year >= y - back)]
            if len(old) < 60:  # the first three races of a season say nothing on their own
                old = cars[(cars.date < date) & (cars.year >= y - 1)]
            field, n = old.stop.mean(), old.groupby("line").stop.agg(["sum", "size"])
            p = np.array([Y.share(*n.loc[x], field, hold)[0] if x in n.index else field for x in q.line])
            rows[y, e, (back, hold)] = float(-np.where(q.stop, np.log(p), np.log(1 - p)).mean())
            rows[y, e, ("field", back)] = float(-np.where(q.stop, np.log(field), np.log(1 - field)).mean())
            said.append(dict(year=y, event=e, team=float(p.sum()), field=float(field * len(q)), failed=int(q.stop.sum()), starts=len(q)))
    s = pd.Series(rows)
    s.index = pd.MultiIndex.from_tuples([(a, b, str(c)) for a, b, c in rows])
    return s.unstack(), pd.DataFrame(said)


def choose_reliability():
    _, cars = failures()
    ways = [(b, h) for b in BACK for h in HOLDS]
    m, _ = failure_losses(cars, range(2019, 2024), ways)
    names = {str(w): w for w in ways}
    best, own = best_without(m[list(names)], m.index.get_level_values(0))
    back, hold = names[best]
    known = cars[cars.end.isin(("mechanical", "crash", "other"))]
    other = known[known.end != known.reason]
    return dict(
        setting=dict(seasons_before=back, hold=hold),
        log_loss=rounded(m[best].mean(), 5),
        field=rounded(m[str(("field", back))].mean(), 5),
        gain=ranged(m[str(("field", back))].reindex(own.index) - own),
        reasons_compared=dict(
            stops=len(known), same=int((known.end == known.reason).sum()), different=[dict(year=int(r.year), event=r.event, drv=r.drv, published=r.status, f1db=r.why) for r in other.itertuples()]
        ),
    )


def check_reliability():
    s = settled("reliability")["setting"]
    every, cars = failures()
    m, said = failure_losses(cars, YEARS, [(s["seasons_before"], s["hold"])])
    team, field, now = str((s["seasons_before"], s["hold"])), str(("field", s["seasons_before"])), every[every.year.isin(YEARS)]
    q, app = unseen(m), said.set_index(["year", "event"])
    return dict(
        races=len(q),
        starts=int(unseen(app).starts.sum()),
        failures=int(unseen(app).failed.sum()),
        log_loss=dict(team=rounded(q[team].mean()), field=rounded(q[field].mean())),
        better_than_field=ranged(q[field] - q[team]),
        ends={k: int(v) for k, v in now.reason.value_counts().items()},
        not_sorted=sorted({w for w, r in zip(now.why, now.reason) if r == "unknown"}),
        app_races={
            k: dict(expected=rounded(app.team[key], 1), by_field=rounded(app.field[key], 1), failed=int(app.failed[key]), starts=int(app.starts[key])) if key in app.index else None
            for k, key in APP.items()
        },
    )


# --- Driver or car ------------------------------------------------------------------------------------------------------------------

MIX = [(q, s) for q in (0, 0.25, 0.5, 0.75, 1) for s in (0.5, 1, 1.5, 2)]  # the share of qualifying, and how much of the difference is believed


def pairs(years, less=()):
    race, quali = D.table(read("season_pace")), D.quali_table(read("season_qualifying"))
    race, quali = (d[~d.race.isin(less)].reset_index(drop=True) for d in (race, quali))
    app = tuple(f"{y} {e}" for y, e in APP.values())
    z = D.new_pairs(race, years, app)
    z = z[z.ok.astype(bool)].reset_index(drop=True)
    z["quali"], G = np.nan, D.gaps(race)
    for i, r in z.iterrows():
        f = D.parts(quali[quali.date < G[(G.a == r.a) & (G.b == r.b)].date.min()])["driver"]
        z.loc[i, "quali"] = f.get(r.a, 0) - f.get(r.b, 0)
    return z


def mixed(z, q, s):
    return s * ((1 - q) * z.says + q * z.quali)


def choose_drivercar():
    z = pairs(range(2019, 2024))
    miss = pd.DataFrame({k: (z.real - mixed(z, *k)).abs() for k in MIX})
    best, own = best_without(miss.set_axis([str(k) for k in MIX], axis=1), z.year.to_numpy())
    q, s = MIX[[str(k) for k in MIX].index(best)]
    own = own.sort_index()
    return dict(
        setting=dict(qualifying=q, believed=s),
        pairs=len(z),
        miss=dict(new=rounded(own.mean(), 3), round_1=rounded((z.real - z.says).abs().mean(), 3), old_gaps=rounded((z.real - z.old).abs().mean(), 3), equal=rounded(z.real.abs().mean(), 3)),
        gain_on_equal=ranged(z.real.abs() - own, 3),
        gain_on_old_gaps=ranged((z.real - z.old).abs() - own, 3),
        each=[
            dict(
                a=r.a, b=r.b, year=int(r.year), team=r.team, races=int(r.races), real=rounded(r.real, 3), miss=rounded(m, 3), says=rounded(r.says, 3), quali=rounded(r.quali, 3), old=rounded(r.old, 3)
            )
            for r, m in zip(z.itertuples(), own)
        ],
    )


def check_drivercar():
    """All pairs since 2019: up to 2023 with the setting chosen without the season, later ones with the setting that was fixed before."""
    s = settled("drivercar")

    def one(less=()):
        z = pairs(YEARS, less)
        now = pd.DataFrame(
            dict(a=z.a, b=z.b, year=z.year, team=z.team, races=z.races, real=z.real, new=(z.real - mixed(z, s["setting"]["qualifying"], s["setting"]["believed"])).abs(), says=z.says, old=z.old)
        )
        then = pd.DataFrame(s["each"]).rename(columns=dict(miss="new"))
        both = pd.concat([then, now], ignore_index=True) if MODE == "check" else now

        def figures(d):
            return dict(
                pairs=len(d),
                miss=dict(new=rounded(d.new.mean(), 3), round_1=rounded((d.real - d.says).abs().mean(), 3), old_gaps=rounded((d.real - d.old).abs().mean(), 3), equal=rounded(d.real.abs().mean(), 3)),
                gain_on_equal=ranged(d.real.abs() - d.new, 3),
                gain_on_old_gaps=ranged((d.real - d.old).abs() - d.new, 3),
                gain_on_round_1=ranged((d.real - d.says).abs() - d.new, 3),
            )

        return figures(both) | dict(only_these_seasons=figures(now))

    out = one()
    return out | dict(without_monaco_2025=one((f"{N.SLOWED[0]} {N.SLOWED[1]}",)))


# --- Set-up guess -------------------------------------------------------------------------------------------------------------------

WEIGHTS = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)  # how much the speed on the straights counts; the rest is the speed in corners


def leans(spread=None):
    """The three guesses and what official times of qualifying say about the lean: fast at the speed trap and slow in the sector with the least full throttle."""
    c, b = read("season_circuits").set_index(["year", "event"])[["full_1", "full_2", "full_3"]], read("season_sectors")
    u = c.reindex(pd.MultiIndex.from_frame(b[["year", "event"]])).to_numpy(float)
    ok = np.isfinite(u).all(1)
    b, u = b[ok], u[ok]
    s, i = 100 * np.log(b[["s1", "s2", "s3"]].to_numpy(float)), np.arange(len(b))
    o = N.against(read("season_trap"), "kmh", "max").merge(N.against(b.assign(v=s[i, u.argmin(1)] - s[i, u.argmax(1)]), "v"), on=["year", "date", "event", "team"], suffixes=("_trap", "_slow"))
    lean = N.leaning(read("season_telemetry"))
    spread = spread or dict(trap=float(o.v_trap.std()), slow=float(o.v_slow.std()), straight=float(lean.straight.std()), corner=float(lean.corner.std()))
    d = lean.merge(o.assign(official=o.v_trap / spread["trap"] + o.v_slow / spread["slow"]), on=["year", "date", "event", "team"])
    return d.assign(straight=d.straight / spread["straight"], corner=d.corner / spread["corner"]), {k: rounded(v) for k, v in spread.items()}


def agreement(d, guess, truth):
    """Agreement of two orders of the teams in each race: 1 is the same order, 0 is no connection."""
    q = d.assign(x=guess, y=d[truth])
    q = q[q.groupby(["year", "event"]).team.transform("size") >= 6]
    return q.groupby(["year", "event"])[["x", "y"]].apply(lambda x: x.x.corr(x.y, method="spearman")).dropna()


def choose_setup():
    d, spread = leans()
    m = pd.DataFrame({w: agreement(d, w * d.straight - (1 - w) * d.corner, "official") for w in (0, *WEIGHTS, 1)})
    best, own = best_without(m[list(WEIGHTS)], m.index.get_level_values(0), smallest=False)
    return dict(
        setting=dict(straights=best),
        spread=spread,
        races=len(m),
        agrees={str(k): rounded(v, 3) for k, v in m.mean().items()},
        gain_on_straights=ranged(own - m[1].reindex(own.index), 3),
        gain_on_corners=ranged(own - m[0].reindex(own.index), 3),
    )


def check_setup():
    s = settled("setup")
    d, _ = leans(s["spread"])
    d, w = d[d.year.isin(YEARS)], s["setting"]["straights"]
    out = {}
    for truth in ("official", "v_trap", "v_slow"):
        m = pd.DataFrame(dict(lean=agreement(d, w * d.straight - (1 - w) * d.corner, truth), straights=agreement(d, d.straight, truth), corners=agreement(d, -d.corner, truth)))
        q = unseen(m)
        out[truth] = dict(
            races=len(q),
            agrees={k: ranged(v, 2) for k, v in q.items()},
            better_than_straights=ranged(q.lean - q.straights, 3),
            better_than_corners=ranged(q.lean - q.corners, 3),
            app_races={k: {a: rounded(b, 2) for a, b in m.loc[key].items()} if key in m.index else None for k, key in APP.items()},
        )
    n = unseen(pd.DataFrame(dict(lean=agreement(d, w * d.straight - (1 - w) * d.corner, "official"), straights=agreement(d, d.straight, "official"))))
    return out | dict(without_monaco_2025=dict(better_than_straights=ranged(normal(n).lean - normal(n).straights, 3)))


# --- Upgrade tracker ----------------------------------------------------------------------------------------------------------------

WAYS = [(c, w) for c in (True, False) for w in (False, True)]  # kind of circuit taken out or not; races weighted by their laps or not


def clear_step(v, w):
    """The clearest step of every row (one order of the races), each race with its own weight."""
    n = v.shape[1]
    k = np.arange(N.LEAST, n - N.LEAST + 1)
    sw, s = np.cumsum(w, 1), np.cumsum(v * w, 1)
    before, after = sw[:, k - 1], sw[:, -1:] - sw[:, k - 1]
    size = (s[:, -1:] - s[:, k - 1]) / after - s[:, k - 1] / before
    middle = s[:, -1:] / sw[:, -1:]
    clear = np.abs(size) / (np.sqrt((w * (v - middle) ** 2).sum(1) / sw[:, -1])[:, None] * np.sqrt(1 / before + 1 / after) + 1e-12)
    i, row = clear.argmax(1), np.arange(len(v))
    return clear[row, i], k[i], size[row, i]


def explains(x, at):
    """The share of a season's differences in qualifying that a change at this race takes away."""
    a, b = x[:at], x[at:]
    return 1 - (((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()) / ((x - x.mean()) ** 2).sum() if min(len(a), len(b)) >= 2 else np.nan


def steps(years, ways, less=False):
    level, quali, circuits = paces(not less)
    laps, out = read("season_pace").groupby(["year", "event", "team"]).laps.sum(), []
    for y in years:
        clean, seen = N.without_circuit(level[level.year == y], circuits), N.without_circuit(quali[quali.year == y], circuits)
        for way in ways:
            for team, m in (clean if way[0] else level[level.year == y]).groupby("team"):
                m = m.sort_values("date")
                v = m.v.to_numpy(float)
                if not N.enough(len(v)):
                    continue
                w = np.sqrt([laps[y, e, team] for e in m.event]) if way[1] else np.ones(len(v))
                c, k, size = (z[0] for z in clear_step(v[None], w[None]))
                usual = N.orders(len(v), 2000, 0)
                usual = clear_step(v[usual], w[usual])[0]
                other = N.orders(len(v), 500, 100 + y)
                q = seen[seen.team == team].sort_values("date")
                x, at = q.v.to_numpy(float), int((q.date < m.date.iloc[int(k)]).sum())
                out.append(
                    dict(
                        year=int(y),
                        team=team,
                        way=str(way),
                        p=float((1 + (usual >= c - 1e-9).sum()) / 2001),
                        shuffled=float((clear_step(v[other], w[other])[0] > np.quantile(usual, 1 - N.SURE)).mean()),
                        event=m.event.iloc[int(k)],
                        size=float(size),
                        quali=float(x[at:].mean() - x[:at].mean()) if 0 < at < len(x) else np.nan,
                        found=explains(x, at),
                        middle=explains(x, len(x) // 2),
                    )
                )
    d = pd.DataFrame(out)
    return d.assign(reported=d.p <= N.SURE)


def step_figures(d):
    r = d[d.reported]
    return dict(
        team_seasons=len(d),
        reported=len(r),
        shuffled_share=rounded(d.shuffled.mean()),
        same_way_in_qualifying=int((np.sign(r["size"]) == np.sign(r.quali)).sum()),
        explains_qualifying=dict(found=rounded(r.found.mean(), 3), middle=rounded(r.middle.mean(), 3)),
        better_than_middle=ranged((r.found - r.middle).dropna(), 3) if len(r) else None,
    )


def listed(d):
    return [
        dict(
            year=int(r.year),
            team=r.team,
            event=r.event,
            p=rounded(r.p),
            size=rounded(r.size_, 3),
            quali=rounded(r.quali, 3),
            found=rounded(r.found, 3),
            middle=rounded(r.middle, 3),
            shuffled=rounded(r.shuffled),
            reported=bool(r.reported),
        )
        for r in d.rename(columns={"size": "size_"}).itertuples()
    ]


def choose_upgrades():
    d = steps(range(2018, 2024), WAYS)
    tried = {str(w): step_figures(d[d.way == str(w)]) for w in WAYS}

    # A way is better if qualifying confirms more of its reports. The first way is the one of round 1 and stays if none is better.
    def confirmed(q):
        r = q[q.reported]
        return int((2 * (np.sign(r["size"]) == np.sign(r.quali)) - 1).sum())

    def pick(q):
        return max(WAYS, key=lambda w: (confirmed(q[q.way == str(w)]), -WAYS.index(w)))

    own = pd.concat([d[(d.year == y) & (d.way == str(pick(d[d.year != y])))] for y in range(2018, 2024)])
    best = pick(d)
    return dict(setting=dict(circuit_out=best[0], by_laps=best[1]), tried=tried, **step_figures(own), each=listed(own))


def check_upgrades():
    """Cases of all seasons since 2018: older ones with the way chosen without their season, later ones with the way fixed before."""
    s = settled("upgrades")
    way = (s["setting"]["circuit_out"], s["setting"]["by_laps"])

    def one(less=False):
        now = steps(YEARS, [way], less)
        every = pd.concat([pd.DataFrame(s["each"]), now], ignore_index=True) if MODE == "check" else now
        return now, step_figures(every) | dict(only_these_seasons=step_figures(now))

    now, out = one()
    return dict(least=LEAST) | out | dict(enough=out["reported"] >= LEAST, found=listed(now[now.reported]), without_monaco_2025=one(True)[1])


# --- Rain switch point --------------------------------------------------------------------------------------------------------------

NEAR = [(2.0, 1.0), (1.5, 1.5), (1.0, 1.0), (1.0, 1.5), (1.0, 2.5), (0.5, 1.0), (0.5, 1.5), (0.5, 2.5)]  # seconds to the car ahead that a lap needs, and how much larger the error is below two


def wet_races(years):
    laps = read("laps")
    laps = laps[(laps.session == "Race") & laps.year.isin(years)]
    return {k: q.reset_index(drop=True) for k, q in laps.groupby(["year", "event"]) if (R.tyre(q.compound) != "S").sum() >= 20}


def measured(races, ways):
    out = []
    for (y, e), q in races.items():
        for way in ways:
            r = R.held_out(q, clear=way[0], behind=way[1])
            out.append(
                dict(
                    year=int(y),
                    event=e,
                    way=str(way),
                    changes=int(r["at"].nunique()) if len(r) else 0,
                    pairs=len(r),
                    right=float((r.says == r.real).mean()) if len(r) else np.nan,
                    most=float((r.most == r.real).mean()) if len(r) else np.nan,
                )
            )
    return pd.DataFrame(out)


def rain_figures(d):
    m = d[d.pairs > 0]
    return dict(
        races=len(d),
        races_measured=len(m),
        changes_measured=int(m.changes.sum()),
        pairs=int(m.pairs.sum()),
        right=ranged(m.right, 3) if len(m) else None,
        most=ranged(m.most, 3) if len(m) else None,
        better_than_most=ranged(m.right - m.most, 3) if len(m) else None,
    )


def choose_rain():
    """More measured changes come first, because too few cases was the problem. Between ways that measure equally many, the one that is right more often against the plain rule."""
    d = measured(wet_races(range(2018, 2024)), NEAR)
    tried = {str(w): rain_figures(d[d.way == str(w)]) for w in NEAR}

    def pick(q):
        return max(NEAR, key=lambda w: (q[q.way == str(w)].changes.sum(), (lambda m: (m.right - m.most).mean())(q[(q.way == str(w)) & (q.pairs > 0)])))

    own = pd.concat([d[(d.year == y) & (d.way == str(pick(d[d.year != y])))] for y in sorted(set(d.year))])
    best = pick(d)
    return dict(
        setting=dict(clear=best[0], behind=best[1]),
        tried=tried,
        **rain_figures(own),
        each=[{k: (rounded(v, 3) if isinstance(v, float) and v == v else None if v != v else v) for k, v in r.items()} for r in own.to_dict("records")],
    )


def check_rain():
    s = settled("rain")
    now = measured({k: q for k, q in wet_races(YEARS).items() if k not in OF_APP}, [(s["setting"]["clear"], s["setting"]["behind"])])
    then = pd.DataFrame(s["each"]).assign(right=lambda d: d.right.astype(float), most=lambda d: d.most.astype(float))
    every = pd.concat([then, now], ignore_index=True) if MODE == "check" else now
    out = rain_figures(every)
    return (
        dict(least=LEAST)
        | out
        | dict(
            enough=out["changes_measured"] >= LEAST,
            only_these_seasons=rain_figures(now),
            each=[{k: (None if v != v else rounded(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in now.to_dict("records")],
        )
    )


NAMES = ("development", "fit", "turning", "reliability", "drivercar", "setup", "upgrades", "rain")

if __name__ == "__main__":
    for name in [n for n in NAMES if len(sys.argv) < 3 or n in sys.argv[2:]]:
        out = globals()[f"{'choose' if MODE == 'choose' else 'check'}_{name}"]()
        print(name, json.dumps({k: v for k, v in out.items() if k not in ("each", "tried")}, ensure_ascii=False)[:2500], flush=True)
        if MODE == "choose":
            old = json.loads(CHOICES.read_text(encoding="utf-8")) if CHOICES.exists() else dict(chosen_on="2018 to 2023; ranges use for each season the setting chosen without it")
            CHOICES.write_text(json.dumps(old | {name: out}, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
        elif MODE == "check":
            f = g.ROOT / "results" / f"{name}_check_2.json"
            assert not f.exists(), f"{f.name} is there already: these seasons are read once"
            f.write_text(json.dumps(out, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
