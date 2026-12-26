"""Draws the events that are labelled by eye for racecraft. No name, race or verdict is on the drawings, and this script does not use the rule for an overtake.

    python scripts/81_label_events.py   writes the drawings to f1data/preview/events and the list of events to results/pass_events.json,
                                       which became results/pass_labels.json
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import slow as S

OUT, SEED = g.DATA / "preview" / "events", 23
MANY = {"unseen": (14, 4, 12), "app": (5, 1, 4)}


def pools(f):
    """Pairs whose order at the line changed without and with a pit visit, and close pairs that kept their order. Only from the times at the line."""
    changed, pit, kept = [], [], []
    d = f.table[f.table.lST.notna() & f.table.finished & f.table.sesT.notna()]
    for m, q in d[d.lap > 1].groupby("lap"):
        q = list(q.sort_values("lST", kind="stable").itertuples())
        for i, a in enumerate(q):
            for k, c in enumerate(q[i + 1 :]):
                stop = a.in_lap or a.out_lap or c.in_lap or c.out_lap
                if c.sesT < a.sesT:
                    (pit if stop else changed).append((f.id, int(m), a.drv, c.drv))
                elif k == 0 and not stop and c.lST - a.lST < 0.5:
                    kept.append((f.id, int(m), a.drv, c.drv))
    return changed, pit, kept


def track(f, drv, lap):
    """When a car was at each place of a lap, in session time."""
    r = f.table[(f.table.drv == drv) & (f.table.lap == lap)]
    p = f.lap(drv, lap)
    if r.empty or p is None or not np.isfinite(r.time.iloc[0]) or np.isnan(p[:, 0]).mean() > 0.3:
        return None
    r = r.iloc[0]
    return r.lST + np.cumsum(S.seconds(p[:, 0], float(r.sesT - r.lST), f.step))


def facts(f, drv, lap):
    r = f.table[(f.table.drv == drv) & (f.table.lap == lap)]
    if r.empty:
        return "no lap"
    r = r.iloc[0]
    out = [r.flag if r.flag != "clear" else "", "into pits" if r.in_lap else "", "out of pits" if r.out_lap else "", f"{r.loss:+.1f} s" if np.isfinite(r.loss) else "loss ?"]
    return ", ".join(x for x in out if x)


def draw(axes, f, e, number):
    _, m, a, c = e
    end = f.table.groupby("drv").lap.max()
    team = f.table.groupby("drv").team.first()
    note = ["teammates" if team[a] == team[c] else "", *(f"{n} stops after lap {end[d] - m} from now" if end[d] < min(f.table.lap.max(), m + 5) else "" for n, d in (("A", a), ("B", c)))]
    for ax, n in zip(axes, (m - 1, m, m + 1)):
        x, y = track(f, a, n), track(f, c, n)
        ra, rb = (f.table[(f.table.drv == d) & (f.table.lap == n)] for d in (a, c))
        if x is not None and y is not None:
            ax.plot(np.linspace(0, 1, len(x)), y - x, color="#c00", lw=1.3)
        if len(ra) and len(rb):
            ax.plot([0, 1], [rb.lST.iloc[0] - ra.lST.iloc[0], rb.sesT.iloc[0] - ra.sesT.iloc[0]], "ko", ms=5)
        ax.axhline(0, color="#555", lw=0.8)
        lo, hi = ax.get_ylim()
        ax.set_ylim(min(lo, -1), max(hi, 1))
        name = "before" if n < m else "after" if n > m else "OF THE EVENT"
        ax.set_title(f"{f'EVENT {number}  ' if n == m - 1 else ''}lap {name}\nA: {facts(f, a, n)}\nB: {facts(f, c, n)}", fontsize=8, loc="left")
        ax.tick_params(labelsize=7)
    axes[0].set_ylabel("s B is behind A", fontsize=8)
    axes[2].set_xlabel("; ".join(x for x in note if x), fontsize=9)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    races, events, rng = {r: S.Full(r) for k in MANY for r in S.RACES[k]}, [], np.random.default_rng(SEED)
    for group, many in MANY.items():
        for part in ([S.RACES["unseen"]] if group == "unseen" else [[r] for r in S.RACES["app"]]):
            found = [pools(races[r]) for r in part]
            for k, n in enumerate(many):
                pool = [e for p in found for e in p[k]]
                events += [(group, *pool[i]) for i in rng.choice(len(pool), min(n, len(pool)), replace=False)]
                print(group, part, ("changed", "with a stop", "kept")[k], len(pool), "in all")
    order = rng.permutation(len(events))
    events = [events[i] for i in order]
    for s in range(0, len(events), 5):
        fig, axes = plt.subplots(5, 3, figsize=(15, 17))
        for row, e in zip(axes, events[s : s + 5]):
            draw(row, races[e[1]], e[1:], s + 1 + list(events[s : s + 5]).index(e))
        plt.tight_layout()
        fig.savefig(OUT / f"events-{s // 5 + 1:02d}.png", dpi=62)
        plt.close(fig)
    rows = [dict(number=i + 1, group=e[0], race=e[1], lap=e[2], front=e[3], back=e[4]) for i, e in enumerate(events)]
    (g.ROOT / "results" / "pass_events.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(rows), "events")
