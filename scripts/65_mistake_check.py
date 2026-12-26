"""The mistake finder against the 90 laps labelled by eye before it was written. Writes results/mistake_check.json."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import mistakes as M
from f1ri import slow as S

LABELS = json.loads((g.ROOT / "results" / "mistake_labels.json").read_text(encoding="utf-8"))["labels"]
HIDDEN = 32  # places of 8 metres hidden around a corner, as in the training of the network


def surprise(f, now, usual, net, N):
    """How badly the network of Milestone 4 fills in the speed around the worst corner, in km/h, beyond its error on the driver's usual lap."""
    import torch

    n, out = len(now), []
    for _, c, _ in M.zones(f):
        first = int(np.clip(c - N.W.WINDOW // 2, 0, n - N.W.WINDOW))
        cut = slice(first, first + N.W.WINDOW)
        shown = np.ones(N.W.WINDOW, bool)
        k = c - first
        shown[max(0, k - HIDDEN // 2) : k + HIDDEN // 2] = False
        errors = []
        for lap in (now, usual):
            q, known = lap[cut, : N.CAR], np.isfinite(lap[cut, 0])
            car = np.where(known[:, None], (np.nan_to_num(q) - N.MEAN) / N.SPREAD, 0).astype(np.float32).T[None]
            with torch.no_grad():
                filled = net(N.together(car, (shown & known)[None], f.turning[cut][None].astype(np.float32))).numpy()[0, 0]
            errors.append(np.sqrt(np.mean((filled - car[0, 0])[~shown & known] ** 2)) * N.SPREAD[0] if (~shown & known).any() else 0.0)
        out.append(errors[0] - errors[1])
    return float(max(out))


def one(race):
    import torch

    from f1ri import net as N

    torch.set_num_threads(1)
    net = N.Net().eval()
    net.load_state_dict(torch.load(g.DATA / "models" / "pretrain-1.pt", map_location="cpu", weights_only=False)["net"])
    f = S.Full(race)
    laps = {(r.drv, int(r.lap)): r for r in M.racing(f).itertuples()}
    usual = M.scatter(f, laps.values())
    seen = {k: x for k, r in laps.items() if (x := M.look(f, r, usual)) is not None}
    rows = []
    for q in (q for q in LABELS if q["race"] == race):
        r, x = laps[q["drv"], q["lap"]], seen[q["drv"], q["lap"]]
        _, now, u = M.lost_at(f, r.drv, r.lap, r.time, r.loss, r.good)
        rest = max(x["next"], 0.05)
        rows.append(q | dict(found=x["found"], corner=x["corner"], loss=float(r.loss), 
                             rule=min(x["lost"] / M.LOSS, x["lost"] / (M.ALONE * rest), x["times"] / M.SPREAD), network=surprise(f, now, u, net, N)))
    return race, rows, len(seen), sum(x["found"] for x in seen.values())


def auc(y, p):
    r, y = pd.Series(np.asarray(p)).rank().to_numpy(), np.asarray(y, bool)
    return float((r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())) if 0 < y.sum() < len(y) else float("nan")


def figures(d, yes):
    y = d.label.isin(yes)

    def hits(said):
        return dict(flagged=int(said.sum()), labelled=int(y.sum()), both=int((said & y).sum()))

    return dict(laps=len(d), finder=hits(d.found), lap_at_least_0_7_slow=hits(d.loss >= 0.7), same_corner=int((d.found & y & (d.corner == d.turn)).sum()))


def sorts(d, yes, a, b):
    y, rng = d.label.isin(yes).to_numpy(), np.random.default_rng(0)
    v = [auc(y[i], d[a].to_numpy()[i]) - auc(y[i], d[b].to_numpy()[i]) for i in (rng.integers(len(d), size=len(d)) for _ in range(4000))]
    return dict(value=round(auc(y, d[a]) - auc(y, d[b]), 3), low=round(float(np.nanquantile(v, 0.025)), 3), high=round(float(np.nanquantile(v, 0.975)), 3))


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as ex:
        done = list(ex.map(one, S.RACES["unseen"] + S.RACES["app"]))
    d = pd.DataFrame([r for _, rows, _, _ in done for r in rows])
    new = d[d.race.isin(S.RACES["unseen"])]
    out = dict(labelled_by="the AI assistant, not a person", unseen=figures(new, ["yes"]), unseen_with_unsure_as_yes=figures(new, ["yes", "unsure"]),
               sorting_the_unseen_laps=dict(rule=round(auc(new.label == "yes", new["rule"]), 3), network=round(auc(new.label == "yes", new.network), 3),
                                            lap_loss=round(auc(new.label == "yes", new.loss), 3),
                                            network_better_by=sorts(new, ["yes"], "network", "rule")),
               app=figures(d[d.race.isin(S.RACES["app"])], ["yes"]), app_with_unsure_as_yes=figures(d[d.race.isin(S.RACES["app"])], ["yes", "unsure"]),
               app_races={r: figures(d[d.race == r], ["yes"]) | dict(with_unsure_as_yes=figures(d[d.race == r], ["yes", "unsure"])["finder"]) for r in S.RACES["app"]},
               all_laps={r: dict(searched=n, flagged=k) for r, _, n, k in done})
    (g.ROOT / "results" / "mistake_check.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out))
    print(d[(d.label != "no") | d.found][["number", "race", "drv", "lap", "label", "turn", "found", "corner", "loss", "rule", "network"]].round(2).to_string())
