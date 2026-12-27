"""Two harder questions, asked after 2024 and 2025 had been read once. Writes results/round2_part2_doubts.json.

1. Set-up guess: does the lean beat the straights over all seasons, and not only in the last two?
2. Driver or car: do old gaps to teammates do as well when they are believed only in part, or taken from qualifying?
"""

import importlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv[1:] = ["check", "none"]
B = importlib.import_module("120_round2_part2")
D, g = B.D, B.g


def setup():
    s = B.settled("setup")
    d, _ = B.leans(s["spread"])
    lean = pd.DataFrame({w: B.agreement(d, w * d.straight - (1 - w) * d.corner, "official") for w in (0, *B.WEIGHTS, 1)})
    q = B.unseen(lean)
    old = q[q.index.get_level_values(0) <= 2023]
    own = pd.concat([B.best_without(old[list(B.WEIGHTS)], old.index.get_level_values(0), smallest=False)[1], q[q.index.get_level_values(0) > 2023][s["setting"]["straights"]]])
    year = own.index.get_level_values(0)
    gain = own - q[1].reindex(own.index)
    return dict(
        races=len(own),
        better_than_straights=B.ranged(gain, 3),
        better_than_corners=B.ranged(own - q[0].reindex(own.index), 3),
        by_season={int(y): B.rounded(gain[year == y].mean(), 3) for y in sorted(set(year))},
        seasons_ahead=int((gain.groupby(year).mean() > 0).sum()),
    )


def drivercar():
    z = B.pairs(range(2019, 2026))
    G, race = D.gaps(D.quali_table(B.read("season_qualifying"))), D.gaps(D.table(B.read("season_pace")))
    first = [race[(race.a == r.a) & (race.b == r.b)].date.min() for r in z.itertuples()]
    z["old_quali"] = [D.last_gap(G, r.a, d) - D.last_gap(G, r.b, d) for r, d in zip(z.itertuples(), first)]
    s = B.settled("drivercar")
    then = {(r["a"], r["b"], r["year"]): r["miss"] for r in s["each"]}
    z["new"] = [then.get((r.a, r.b, r.year), abs(r.real - B.mixed(z, s["setting"]["qualifying"], s["setting"]["believed"])[r.Index])) for r in z.itertuples()]
    miss = pd.DataFrame({f"{k} {w}": (z.real - w * z[k]).abs() for k in ("old", "old_quali") for w in (0.1, 0.2, 0.3, 0.5, 1.0)})
    early = z.year <= 2023
    best, own = B.best_without(miss[early], z.year[early].to_numpy())
    own = pd.concat([own, miss.loc[~early, best]]).sort_index()
    cases = z.groupby(["a", "b"]).ngroups
    drivers = z.assign(who=z.a + " " + z.b)
    without = {c: B.rounded((z.real.abs() - z.new)[~drivers.who.str.contains(c)].mean(), 3) for c in sorted({*z.a, *z.b})}
    return dict(
        pairs=cases,
        believed=best,
        miss=dict(new=B.rounded(z.new.mean(), 3), old_gaps_in_part=B.rounded(own.mean(), 3), equal=B.rounded(z.real.abs().mean(), 3)),
        gain_on_old_gaps_in_part=B.ranged(own - z.new, 3),
        gain_on_equal=B.ranged(z.real.abs() - z.new, 3),
        smallest_gain_on_equal_without_one_driver=min(without.values()),
    )


if __name__ == "__main__":
    out = dict(setup=setup(), drivercar=drivercar())
    print(json.dumps(out, indent=1))
    (g.ROOT / "results" / "round2_part2_doubts.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
