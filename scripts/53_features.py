"""The state of all 35 features against the seven points, in results/features.json, and the words and checked numbers that the app shows, in web/src/lib/features.json."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri.gitstore import ROOT

POINTS = ["question", "data", "baseline", "unseen", "explanation", "page", "tests"]
R = {n: json.loads((ROOT / "results" / f"{n}.json").read_text(encoding="utf-8")) for n in ("compare_checks", "pace_check", "replay_checks")}
C, P = R["compare_checks"], R["pace_check"]
unseen = [r["published_positions"] for r in R["replay_checks"]["unseen_races"].values()]
total = sum(r["positions"] for r in unseen)
NUMBERS = {
    "replay": dict(right=f"{total - sum(r['wrong'] for r in unseen):,}", all=f"{total:,}"),
    "teammates": dict(mate=f"{C['teammates']['typical_miss_one_lap_s']['value']:.2f}", even=f"{C['teammates']['typical_miss_even_spread_s']['value']:.2f}", same=C["teammates"]["same_teammate_ahead"]),
    "strengths": dict(apphalf=f"{C['strengths']['halves_in_the_app']['miss_from_first_half_s']['value']:.3f}", appnone=f"{C['strengths']['halves_in_the_app']['miss_field_average_s']['value']:.3f}",
                      traps=C["strengths"]["trap_races"], trap=f"{C['strengths']['trap_agreement']['value']:.2f}", half=f"{C['strengths']['halves']['miss_from_first_half_s']['value']:.3f}",
                      none=f"{C['strengths']['halves']['miss_field_average_s']['value']:.3f}"),
    "pace": dict(races=P["races"], **{k: f"{P['typical_miss_s'][k]['value']:.2f}" for k in ("model", "plain", "moved")}),
    "ghost": dict(laps=f"{C['ghost']['laps']:,}", ghost=f"{C['ghost']['typical_miss_s']['value']:.2f}", metres=round(C["ghost"]["typical_miss_m"]),
                  field=f"{C['ghost']['typical_miss_field_lap_s']['value']:.2f}"),
}
BEATS = {"replay": total > 0 and sum(r["wrong"] for r in unseen) / total < 0.01, "teammates": C["teammates"]["better_by_s"]["low"] > 0, "ghost": C["ghost"]["better_by_s"]["low"] > 0,
         "strengths": C["strengths"]["halves"]["better_by_s"]["low"] > 0 and C["strengths"]["trap_agreement"]["low"] > 0,
         "pace": P["better_than_plain_s"]["low"] > 0 and P["better_than_moved_s"]["low"] > 0}

out, app = [], {}
for f in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")):
    row = {k: f[k] for k in ("n", "name", "group", "starts_with", "checked_against")}
    if "id" in f:
        check, weakness = (f[k].format(**NUMBERS[f["id"]]) for k in ("check", "weakness"))
        row |= dict(state="round 1 done", passed_its_check=bool(BEATS[f["id"]]), points={p: "done" for p in POINTS} | dict(page="works on a phone; its full animation comes in round 3"),
                    question=f["question"], least=f["least"], check=check, weakness=weakness)
        app[f["id"]] = {k: f[k] for k in ("n", "name", "group", "path", "question", "least", "related")} | dict(check=check, weakness=weakness)
    elif f["n"] == 4:
        row |= dict(state="round 1 done", passed_its_check=True, points={p: "done" for p in POINTS} | dict(explanation="comes with its page", page="comes with batch 4"),
                    check="See \"Can one corner tell who is driving?\"", weakness="It knows a driver in a familiar car, not a driving style.")
    else:
        row |= dict(state="not started", points={p: "to do" for p in POINTS})
    out.append(row)
(ROOT / "results" / "features.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "features.json").write_text(json.dumps(app, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
for f in app.values():
    print(f["name"], "|", f["check"])
print({s: sum(r["state"] == s for r in out) for s in dict.fromkeys(r["state"] for r in out)}, {k: bool(v) for k, v in BEATS.items()})
