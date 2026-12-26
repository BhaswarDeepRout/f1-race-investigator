"""Draws the laps that are labelled by eye for the mistake finder. No driver, race or verdict is on the drawings, and this script knows nothing about the finder.

    python scripts/61_label_laps.py   writes the drawings to f1data/preview/labels and the list of laps to results/mistake_laps.json, which became results/mistake_labels.json

60 laps from the three unseen races and 30 from the three races of the app: in each race, half are drawn from laps at least 0.7 seconds slower than the driver's own good laps, and half from all laps.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import slow as S

OUT, SEED, EACH, SHEET = g.DATA / "preview" / "labels", 11, {"unseen": 20, "app": 10}, 6


def eligible(f):
    """Racing laps with telemetry and good laps to compare with: no pit stop, no flag, not the first lap, at most 10% missing."""
    d = f.table[f.table.finished & (f.table.lap > 1) & ~f.table.in_lap & ~f.table.out_lap & (f.table.flag == "clear") & f.table.loss.notna()]
    ok = []
    for r in d.itertuples():
        p = f.lap(r.drv, r.lap)
        ok.append(p is not None and np.isnan(p[:, 0]).mean() <= 0.10 and f.usual(r.drv, r.good) is not None)
    return d[ok]


def draw(job):
    race, many = job
    f, rng = S.Full(race), np.random.default_rng([SEED, sum(map(ord, race))])
    d = eligible(f)
    slow = d[d.loss >= 0.7]
    first = slow.sample(many // 2, random_state=int(rng.integers(1e9)))
    second = d.drop(first.index).sample(many - many // 2, random_state=int(rng.integers(1e9)))
    out = []
    for r in [*first.itertuples(), *second.itertuples()]:
        now, usual = f.lap(r.drv, r.lap), f.usual(r.drv, r.good)
        a, b = S.seconds(now[:, 0], r.time, f.step), S.seconds(usual[:, 0], r.time - r.loss, f.step)
        out.append(dict(race=race, drv=r.drv, lap=int(r.lap), speed=now[:, 0], usual=usual[:, 0], side=now[:, 5] - usual[:, 5], lost=np.cumsum(a - b), corners=f.corners))
    return out, len(d), len(slow)


def sheet(job):
    n, rows = job
    fig, axes = plt.subplots(3, 2, figsize=(19, 14.5))
    for ax, (k, r) in zip(axes.flat, rows):
        ax.axis("off")
        x = np.linspace(0, 1, len(r["speed"]))
        for i, (y0, h) in enumerate([(0.42, 0.52), (0.23, 0.16), (0.03, 0.17)]):
            s = ax.inset_axes([0.05, y0, 0.94, h])
            for c in r["corners"]:
                s.axvline(c["at"], color="#ddd", lw=0.6)
            if i == 0:
                s.plot(x, r["usual"], color="#888", lw=1)
                s.plot(x, r["speed"], color="#d00", lw=1.1)
                s.set_ylabel("km/h")
                for c in r["corners"]:
                    s.text(c["at"], s.get_ylim()[1], c["name"], ha="center", va="bottom", fontsize=7)
                s.set_title(f"lap {k}", loc="left", fontsize=13, weight="bold")
            elif i == 1:
                s.plot(x, np.clip(r["side"], -9, 9), color="#06c", lw=0.9)
                s.set_ylim(-9, 9)
                s.axhline(0, color="#999", lw=0.5)
                s.set_ylabel("m off")
            else:
                s.plot(x, r["lost"], color="#080", lw=1.2)
                s.axhline(0, color="#999", lw=0.5)
                s.set_ylabel("s lost")
            s.set_xlim(0, 1)
            s.tick_params(labelsize=7)
            if i < 2:
                s.set_xticklabels([])
    fig.subplots_adjust(left=0.01, right=0.995, top=0.985, bottom=0.01, wspace=0.03, hspace=0.05)
    fig.savefig(OUT / f"sheet-{n:02}.png", dpi=72)
    plt.close(fig)


if __name__ == "__main__":
    if any((g.ROOT / "results" / f"{n}.json").exists() for n in ("mistake_laps", "mistake_labels")):
        sys.exit("The laps were drawn before. They are drawn once.")
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(r, EACH[k]) for k in EACH for r in S.RACES[k]]
    with ProcessPoolExecutor(6) as ex:
        got = list(ex.map(draw, jobs))
        for (race, _), (_, a, b) in zip(jobs, got):
            print(race, a, "laps to draw from,", b, "of them slow")
        laps = [r for rows, _, _ in got for r in rows]
        order = np.random.default_rng(SEED).permutation(len(laps))
        laps = [laps[i] for i in order]
        list(ex.map(sheet, [(i // SHEET + 1, [(k + 1, laps[k]) for k in range(i, min(i + SHEET, len(laps)))]) for i in range(0, len(laps), SHEET)]))
    rows = [dict(number=k + 1, race=r["race"], drv=r["drv"], lap=r["lap"]) for k, r in enumerate(laps)]
    (g.ROOT / "results" / "mistake_laps.json").write_text(json.dumps(rows, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(len(laps), "laps drawn")
