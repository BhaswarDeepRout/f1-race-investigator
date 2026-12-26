"""The state of all 35 features against the seven points, in results/features.json, and the words and checked numbers that the app shows, in web/src/lib/features.json."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri.gitstore import ROOT

POINTS = ["question", "data", "baseline", "unseen", "explanation", "page", "tests"]
FILES = ("compare_checks", "pace_check", "replay_checks", "wear_check", "forecast_check", "pit_check", "strategy_check")
R = {n: json.loads((ROOT / "results" / f"{n}.json").read_text(encoding="utf-8")) for n in FILES}
C, P, W, F, B, S = (R[n] for n in ("compare_checks", "pace_check", "wear_check", "forecast_check", "pit_check", "strategy_check"))
unseen = [r["published_positions"] for r in R["replay_checks"]["unseen_races"].values()]
total = sum(r["positions"] for r in unseen)
STOPS, PAGE, GAME = S["unseen"], S["unseen"]["what_the_page_shows"], S["unseen"]["game"]
NUMBERS = {
    "replay": dict(right=f"{total - sum(r['wrong'] for r in unseen):,}", all=f"{total:,}"),
    "teammates": dict(mate=f"{C['teammates']['typical_miss_one_lap_s']['value']:.2f}", even=f"{C['teammates']['typical_miss_even_spread_s']['value']:.2f}", same=C["teammates"]["same_teammate_ahead"]),
    "strengths": dict(apphalf=f"{C['strengths']['halves_in_the_app']['miss_from_first_half_s']['value']:.3f}", appnone=f"{C['strengths']['halves_in_the_app']['miss_field_average_s']['value']:.3f}",
                      traps=C["strengths"]["trap_races"], trap=f"{C['strengths']['trap_agreement']['value']:.2f}", half=f"{C['strengths']['halves']['miss_from_first_half_s']['value']:.3f}",
                      none=f"{C['strengths']['halves']['miss_field_average_s']['value']:.3f}"),
    "pace": dict(races=P["races"], **{k: f"{P['typical_miss_s'][k]['value']:.2f}" for k in ("model", "plain", "moved")}),
    "ghost": dict(laps=f"{C['ghost']['laps']:,}", ghost=f"{C['ghost']['typical_miss_s']['value']:.2f}", metres=round(C["ghost"]["typical_miss_m"]),
                  field=f"{C['ghost']['typical_miss_field_lap_s']['value']:.2f}"),
    "tyres": dict(wraces=W["races"], wmiss=f"{W['miss_s_for_10_laps']['value']:.2f}", wsame=f"{W['miss_same_line']['value']:.2f}"),
    "forecast": dict(fcount=f"{F['forecasts']:,}", fraces=F["races"], ftrees=f"{F['miss_s'][F['winner']]['value']:.2f}", fline=f"{F['miss_s']['line']['value']:.2f}",
                     fsame=f"{F['miss_s']['same']['value']:.2f}",
                     fin=round(100 * F["within_range"]["value"])),
    "pits": dict(praces=B["races"], pmiss=f"{B['miss_s']['value']:.2f}", pfield=f"{B['miss_field_average_s']['value']:.2f}"),
    "what-if": dict(sraces=PAGE["races"], scars=PAGE["cases"], spage=f"{PAGE['place_miss']['value']:.1f}", snothing=f"{PAGE['nothing_changes_place_miss']['value']:.1f}",
                    spin=round(100 * PAGE["within_range"]),
                    searly=f"{STOPS['every_stop_judged_before_it']['place_miss']['value']:.1f}", stime=round(STOPS["every_stop_judged_from_the_whole_race"]["time_miss_s"]["value"]),
                    wide=S["widest_range"], soneof=round(1 / PAGE["refused"])),
    "strategist": dict(sraces=GAME["races"], gcars=GAME["cases"], gin=round(100 * GAME["within_range"]), gmiss=f"{GAME['place_miss']['value']:.1f}",
                       gstart=f"{GAME['nothing_changes_place_miss']['value']:.1f}",
                       wide=S["widest_range"]),
}
BEATS = {"tyres": W["better_by"]["low"] > 0, "forecast": F["winner_better_than_line"]["low"] > 0, "pits": B["better_by_s"]["low"] > 0,
         "what-if": min(STOPS[k]["better_than_nothing_changes"]["low"] for k in ("every_stop_judged_from_the_whole_race", "every_stop_judged_before_it", "what_the_page_shows")) > 0,
         "strategist": GAME["within_range"] >= 0.75 and GAME["better_than_nothing_changes"]["low"] > 0,
         "replay": total > 0 and sum(r["wrong"] for r in unseen) / total < 0.01, "teammates": C["teammates"]["better_by_s"]["low"] > 0, "ghost": C["ghost"]["better_by_s"]["low"] > 0,
         "strengths": C["strengths"]["halves"]["better_by_s"]["low"] > 0 and C["strengths"]["trap_agreement"]["low"] > 0,
         "pace": P["better_than_plain_s"]["low"] > 0 and P["better_than_moved_s"]["low"] > 0}



def played(r, what):
    """One race of the app: how close the simulation is there, and for how many cars it says nothing."""
    gone = len(r["outside"]) + len(r["too_wide"])
    text = f"{r['inside']} of {r['cars']} cars finish within the range of their real plan, and the middle of it is {r['place_miss']:.1f} places off, against {r['nothing_changes']:.1f} for {what}."
    text += " Here it is no better than that." if r["place_miss"] >= r["nothing_changes"] else ""
    return text + (f" No place is shown for {gone} {'car' if gone == 1 else 'cars'} that cannot be simulated." if gone else "")


def at(r, key):
    return R[r]["app_races"].get(key)


HERE = {}  # what the check gives in each race of the app, on its own
for i, r in ((k, v) for k, v in R["replay_checks"].items() if "published_positions" in v):
    p, c = r["published_positions"], C["app_races"][i]
    HERE[i] = {
        "replay": f"{p['positions'] - p['wrong']:,} of {p['positions']:,} positions agree.",
        "teammates": f"Sector gaps are {c['teammates']['miss_s']:.2f} s off on {c['teammates']['lap_pairs']:,} pairs of laps, against {c['teammates']['even_spread_s']:.2f} s for an even spread.",
        "ghost": f"Sector 2 is {c['ghost']['miss_s']:.2f} s off on {c['ghost']['laps']:,} laps, against {c['ghost']['field_lap_s']:.2f} s for the field's usual lap.",
        "strengths": f"The first half predicts the second to {c['strengths']['miss_from_first_half_s']:.2f} s, against {c['strengths']['miss_field_average_s']:.2f} s when every car is called average."
        + (" Here it is no better than that." if c["strengths"]["miss_from_first_half_s"] >= c["strengths"]["miss_field_average_s"] else ""),
        "what-if": played(S["app_races"][i]["what_if"], "\"nothing changes\""), "strategist": played(S["app_races"][i]["game"], "keeping the places at the start of the game"),
    }
    if v := at("pace_check", i):
        HERE[i]["pace"] = f"{v['stints']} stints that were left out are predicted to {v['model']:.2f} s, "\
                          f"against {v['plain']:.2f} s for the plain average and {v['moved']:.2f} s for the average moved with the others."
    if v := at("pit_check", i):
        HERE[i]["pits"] = f"The stops before this race predict it to {v['miss_s']:.2f} s, against {v['field_average_s']:.2f} s for calling every team average."
        HERE[i]["pits"] += (" Here it is no better than that." if v["miss_s"] >= v["field_average_s"] else "")
    if v := at("wear_check", i):
        HERE[i]["tyres"] = f"The season so far predicts a driver's wear here to {v['miss_s_for_10_laps']:.2f} s for 10 laps, against {v['same_line']:.2f} s for one line for everybody."
    if v := at("forecast_check", i):
        HERE[i]["forecast"] = f"On {v['forecasts']:,} forecasts it is {v['miss_s']:.2f} s off, against {v['line_s']:.2f} s for the straight line "\
                              f"and {v['no_change_s']:.2f} s for no change. The range held {100 * v['within_range']:.0f}% of the real laps."
        HERE[i]["forecast"] += (
            " It should hold 80%, so do not rely on it in this race." if v["within_range"] < 0.7 else "")

out, app = [], {}
for f in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")):
    row = {k: f[k] for k in ("n", "name", "group", "starts_with", "checked_against")}
    if "id" in f:
        check, weakness, least = (f[k].format(**NUMBERS[f["id"]]) for k in ("check", "weakness", "least"))
        here = {i: v[f["id"]] for i, v in HERE.items() if f["id"] in v}
        ok = bool(BEATS[f["id"]])
        row |= dict(state="round 1 done" if ok else "round 1 done, its check failed", passed_its_check=ok,
                    points={p: "done" for p in POINTS} | dict(page="works on a phone; its full animation comes in round 3"),
                    question=f["question"], least=least, check=check, weakness=weakness, in_the_app=here)
        app[f["id"]] = {k: f[k] for k in ("n", "name", "group", "path", "question", "related")} | dict(least=least, check=check, weakness=weakness, here=here)
    elif f["n"] == 4:
        row |= dict(state="round 1 done", passed_its_check=True, points={p: "done" for p in POINTS} | dict(explanation="comes with its page", page="comes with batch 4"),
                    check="See \"Can one corner tell who is driving?\"", weakness="It knows a driver in a familiar car, not a driving style.")
    else:
        row |= dict(state="not started", points={p: "to do" for p in POINTS})
    out.append(row)
(ROOT / "results" / "features.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "features.json").write_text(json.dumps(app, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
shown = dict(what_if={i: v["what_if"] for i, v in S["app_races"].items()}, game={i: v["game"] for i, v in S["app_races"].items()}, forecast=F["app_races"])
(ROOT / "web" / "src" / "lib" / "simulated.json").write_text(json.dumps(shown, indent=1) + "\n", encoding="utf-8", newline="\n")
for f in app.values():
    print(f["name"], "|", f["check"], *(f"\n    {i}: {v}" for i, v in f["here"].items()))
print({s: sum(r["state"] == s for r in out) for s in dict.fromkeys(r["state"] for r in out)}, {k: bool(v) for k, v in BEATS.items()})
