"""Does the winner still know a driver in another car? Read after the score, from its saved predictions; no training, and it changes no decision.

    python scripts/44_who_moved.py      writes results/fingerprint_movers.json
"""

import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("compare", Path(__file__).with_name("43_fingerprint.py"))
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)
F, R = compare.F, compare.g.ROOT / "results"

RENAMED = {"Alfa Romeo": "Sauber", "Kick Sauber": "Sauber", "AlphaTauri": "Racing Bulls", "RB": "Racing Bulls"}  # the same team under a new name is not a move


def one_name(teams):
    return np.array([RENAMED.get(t, t) for t in teams])


if __name__ == "__main__":
    score = json.loads((R / "fingerprint.json").read_text(encoding="utf-8"))
    name, moves, parts, weekend = score["winner"], [], [], []
    for check, learn in F.SEASONS.items():
        d = compare.load(check, learn)
        q, y, mates = d["q"], d["yq"], d["mates"]
        found = [next(iter(compare.kept((name, check, learn, 1.0, s, [score["settings"][name]], "score"))[1].values())) for s in compare.SEEDS]
        each = [F.scores(p, y, mates, d["learned_team"]) for p in found]
        right, against = (np.mean([e[k] for e in each], axis=0) for k in ("driver", "against_teammate"))
        before, now = one_name(d["learned_team"]), one_name(q.team)
        stayed = before[y] == now
        mate_stayed = (mates >= 0) & (before[mates] == now)
        parts.append(np.stack([right, against, stayed, stayed & mate_stayed, ~stayed & mate_stayed], 1))
        weekend.append((str(check) + q.event).to_numpy())
        called = [p.argmax(1) for p in found]
        for i, code in enumerate(d["drivers"]):
            w = np.flatnonzero((y == i) & ~stayed)
            for team in sorted(set(now[w])):
                k = w[now[w] == team]
                others = (before == team) & (np.arange(len(before)) != i)
                pair = k[mate_stayed[k]]
                newcomer = [dict(against=str(np.array(d["drivers"])[m]), corners=int((mates[pair] == m).sum()), preferred=round(float(against[pair[mates[pair] == m]].mean()), 4))
                            for m in np.unique(mates[pair])]
                moves.append(dict(season=check, driver=code, before=str(before[i]), now=team, windows=len(k), called_themselves=round(float(right[k].mean()), 3),
                                  called_a_driver_of_the_new_team=round(float(np.mean([others[c[k]].mean() for c in called])), 3) if others.any() else None,
                                  against_the_driver_already_there=newcomer))
    v, weekend = np.concatenate(parts), np.concatenate(weekend)

    def spanned(column, rows):
        return dict(windows=int(rows.sum())) | dict(zip(("mean", "low", "high"), (round(x, 4) for x in F.interval(v[rows, column], weekend[rows]))))

    out = dict(note="Looked at after the score; it changes no decision.", model=name, right_driver_who_stayed=spanned(0, v[:, 2] == 1), right_driver_who_moved=spanned(0, v[:, 2] == 0),
               against_teammate_when_both_stayed=spanned(1, v[:, 3] == 1),
               newcomer_against_the_driver_already_there=spanned(1, v[:, 4] == 1), moves=moves)
    (R / "fingerprint_movers.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
