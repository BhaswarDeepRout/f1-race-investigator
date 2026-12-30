"""Write the results in docs/results.md from the saved results files, so no number is typed by hand."""

import importlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
from f1ri.gitstore import ROOT

R = ROOT / "results"
b, check = (json.loads((R / f"{n}.json").read_text(encoding="utf-8")) for n in ("baselines", "link_check"))
c = pd.read_csv(R / "incident_counts.csv", index_col="year")
s = pd.read_csv(R / "season_check.csv", index_col="year")
k, acc = b["leak"], b["leak"]["accuracy_2025"]


def pct(x):
    return f"{100 * x:.0f}%"


def auc(r):
    return f"{r['auc']:.2f} ({r['interval'][0]:.2f} to {r['interval'][1]:.2f})"


def share(v):
    return f"{100 * v['mean']:.1f}% ({100 * v['low']:.1f} to {100 * v['high']:.1f})"


W = importlib.import_module("145_locked_words")


def fingerprint(f, pre):
    """The comparison of the four models, and what the rules in DECISIONS.md make of it."""
    names, scratch, gain = list(f["scores"]), "network from scratch", f["differences_in_driver_right"]
    tuned = [n for n in names if n.startswith("pre-trained")]
    helped = {s: [n for n in tuned if gain[f"{n} minus {scratch}"][s]["low"] > 0] for s in ("25%", "50%", "100%")}
    parts = [s for s, n in helped.items() if n]
    best = f["scores"][f["winner"]]["100%"]
    verdict = f"Pre-training beat the same network from scratch at {' and '.join(parts)} of the labels." if parts else "Pre-training never beat the same network from scratch."
    apart = "tells teammates apart better than chance" if f["tells_teammates_apart"] else (
        "cannot tell teammates apart better than chance, so this is a **car fingerprint**, not a driver fingerprint")
    out = ["", "### Can one corner tell who is driving?", "",
           *([f"**The locked test: failed.** {W.short('fingerprint', W.results()[0])} The numbers below are from the older seasons.", ""] if W.results() else []),
           f"{f['windows']:,} corners from {f['weekends']} race weekends in 2024 and 2025, each season learned from the two before it. "
           f"Guessing gives {pct(min(f['chance'].values()))} to {pct(max(f['chance'].values()))}. "
           "The mean of three runs, with a 95% interval from resampling race weekends.", "",
           "| Model | Right driver, 25% of the labels | 50% | 100% |", "|---|---|---|---|"]
    out += [f"| {n[0].upper() + n[1:]} | " + " | ".join(share(f["scores"][n][s]["driver"]) for s in ("25%", "50%", "100%")) + " |" for n in names]
    out += ["", f"**Winner by the rule fixed beforehand:** {f['winner']}. {verdict}", "",
            "| Is it the driver or the car? | " + " | ".join(n[0].upper() + n[1:] for n in names) + " |", "|---|" + "---|" * len(names),
            "| Right driver | " + " | ".join(share(f["scores"][n]["100%"]["driver"]) for n in names) + " |",
            "| Guess the team, then toss a coin | " + " | ".join(share(f["scores"][n]["100%"]["team_then_coin"]) for n in names) + " |",
            "| Prefers the driver to the teammate (50% is chance) | " + " | ".join(share(f["scores"][n]["100%"]["against_teammate"]) for n in names) + " |", ""]
    out += [f"The winner {apart}: {share(best['against_teammate'])}."]
    if "without_gear_and_engine_speed" in f:
        w = f["without_gear_and_engine_speed"]
        out += ["", f"Without gear and engine speed, which give the car away, the winner is right in {share(w['driver'])} of corners "
                f"and prefers the driver to the teammate in {share(w['against_teammate'])}."]
    m = json.loads((R / "fingerprint_movers.json").read_text(encoding="utf-8"))
    pairs = [(v["driver"], o) for v in m["moves"] for o in v["against_the_driver_already_there"]]
    listed = ", ".join(f"{d} against {o['against']} {pct(o['preferred'])}" for d, o in sorted(pairs, key=lambda x: -x[1]["corners"]))
    new = m["newcomer_against_the_driver_already_there"]
    out += ["", "**It knows a driver in a familiar car, not a driving style.** When a driver joins a new team, the network usually picks the teammate who was already there. "
            "These numbers were worked out after the score and changed no decision.", "",
            "| Drivers | Corners | Network prefers the right driver to the teammate (50% is chance) |", "|---|---|---|",
            f"| Both teammates stayed | {m['against_teammate_when_both_stayed']['windows']:,} | {share(m['against_teammate_when_both_stayed'])} |",
            f"| A newcomer, against the driver already there | {new['windows']:,} | {share(new)} |", "",
            f"The newcomers of 2025: {listed}. Among all drivers, it names {share(m['right_driver_who_stayed'])} of corners right for those still in the team they were learned in, "
            f"and {share(m['right_driver_who_moved'])} for those who moved:", "",
            "| Season | Driver | Learned at | Now at | Corners | Recognised | Taken for a driver who was at the new team before |", "|---|---|---|---|---|---|---|"]
    out += [f"| {v['season']} | {v['driver']} | {v['before']} | {v['now']} | {v['windows']:,} | {pct(v['called_themselves'])} | "
            + ("nobody to choose" if v["called_a_driver_of_the_new_team"] is None else pct(v["called_a_driver_of_the_new_team"])) + " |" for v in m["moves"]]
    return out


out = ["### Incidents noted by race control", "", "| Season | Noted | No penalty | Penalty | No known outcome | Two-car, race or sprint: no penalty / penalty | Notes that state an offence |",
       "|---|---|---|---|---|---|---|"]
for y, r in c.iterrows():
    out.append(f"| {y} | {r['noted']:.0f} | {r['no penalty']:.0f} | {r['penalty']:.0f} | {r['unlinked']:.0f} | "
               f"{r['two-car: no penalty']:.0f} / {r['two-car: penalty']:.0f} | {pct(s.offence_stated[y])} |")
rounds = ", then ".join(f"{r['wrong_or_uncertain']} of {r['read']}" for r in check["rounds"])
out += ["", f"Links between a note and its outcome were checked by reading random samples: {rounds} were wrong or uncertain. The second sample was drawn after the rules were tightened.", "",
        "### Decision documents leak the answer", "", "| On-track decision documents, 2018 to 2025 | Contain \"alleged\" or similar |", "|---|---|",
        f"| No further action | {k['no_action_with_hedge']} of {k['no_action']} |", f"| Any penalty | {k['others_with_hedge']} of {k['others']} |", "",
        f"| Predicting the outcome of {k['n_2025']} documents from 2025 | Correct |", "|---|---|"]
out += [f"| {name[0].upper() + name[1:]} | {pct(v)} |" for name, v in acc.items()]
out += ["", "### What the race control note alone can tell", "",
        "Each season is predicted from earlier seasons only. AUC is 0.50 for guessing and 1.00 for perfect. The range is a 95% interval from resampling race weekends.", "",
        "| 2024 and 2025 together | Cases | Usual rate for the offence | Text only |", "|---|---|---|---|"]
for name, r in b["development"].items():
    out.append(f"| {name[0].upper() + name[1:]} | {r['text only']['cases']} | {auc(r['usual rate for the offence'])} | {auc(r['text only'])} |")
m, fc, lo = (json.loads((R / f"{n}.json").read_text(encoding="utf-8")) for n in ("telemetry_test", "finder_check", "left_out"))
diff, chance, scored = m["deciding_difference"], m["chance_of_passing_from_planning"], lo["scored_seasons_2024_2025"]
if W.results():
    out += ["", f"**The locked test:** {W.short('stewards', W.results()[0])}"]
out += ["", "### Does telemetry help? We could not show that it does", "",
        f"{m['cases']} two-car incidents from races and sprints in 2024 and 2025, {m['penalties']} of them penalised. The plan was committed before the only scoring run.", "",
        "| Logistic regression | AUC | Brier score, lower is better |", "|---|---|---|"]
out += [f"| {n[0].upper() + n[1:]} | {auc(m['scores'][n])} | {m['scores'][n]['brier']:.3f} |" for n in ("usual rate for the offence", "text only", "telemetry only", "text plus telemetry")]
out += ["", f"Telemetry added {diff['auc']:.3f} AUC (95% interval {diff['interval'][0]:.3f} to {diff['interval'][1]:.3f}). To pass it needed at least 0.050 with an interval above zero, "
        f"so this is a **{'pass' if m['passed'] else 'fail'}**. LightGBM, which could not change the result, gave {m['lightgbm_difference']['auc']:.3f}.", "",
        *([f"**The locked test:** {W.short('telemetry', W.results()[0])}", ""] if W.results() else []),
        f"This is not proof that telemetry is useless. In a rough simulation made in planning, a test of about this size passes only {pct(chance['true AUC 0.65'])} of the time "
        f"if the true AUC is 0.65, and {pct(chance['true AUC 0.70'])} if it is 0.70.", "",
        f"The moment of each incident was found automatically: within 1 minute of the FIA time in {fc['finder']['within_1_min']} of {fc['finder']['checked']} cases "
        f"({pct(fc['finder']['share_of_all'])}). Left out of every model because it could not be placed or measured: {scored['penalty']['left_out']} of {scored['penalty']['cases']} penalties and "
        f"{scored['no penalty']['left_out']} of {scored['no penalty']['cases']} cases without one.", "",
        "The [20 most confident mistakes](results/telemetry_mistakes.md) are explained in plain words."]
tc, rc = (json.loads((R / f"{n}.json").read_text(encoding="utf-8")) for n in ("table_checks", "replay_checks"))
circuits = pd.read_json(R / "circuits.json")
a = tc["all"]
replay = [[r["published_positions"] for r in group] for group in ([v for k, v in rc.items() if k not in ("corner_times", "unseen_races")], rc["unseen_races"].values())]
out += ["", "### Shared tables, checked against official data", "", "Every race and sprint from 2018 to 2025. Each mismatch is listed in [table_mismatches.csv](results/table_mismatches.csv).", "",
        "| Compared | Values | Mismatches | Races with one |", "|---|---|---|---|"]
for name, v in a.items():
    known = sum(v.get("explained", {}).values())
    note = f" (and {known} explained by a penalty or disqualification after the race)" if known else ""
    out.append(f"| {name[0].upper() + name[1:]} | {v['compared']:,} | {v['mismatches']}{note} | {v['sessions_with_mismatch']} of {v['sessions']} |")
right = [f"{sum(r['positions'] - r['wrong'] for r in g):,} of {sum(r['positions'] for r in g):,}" for g in replay]
out += ["", f"The replay has the published order at the end of every lap for {right[0]} positions in the three races of the app, and for {right[1]} in three races that were not used to build it. "
        f"All {len(circuits)} circuit outlines are within {circuits['difference_%'].abs().max():.1f}% of the official length."]
pre = json.loads((R / "pretrain.json").read_text(encoding="utf-8"))
out += ["", "### Can a network learn to read telemetry without labels?", "",
        f"A small network ({pre['parameters']:,} parameters) filled in hidden parts of {pre['laps']:,} race laps from 2018 to 2023, without seeing driver, team or season. "
        f"Tested on {len(pre['held_out_races'])} other races from those seasons:", "",
        "| Typical error in speed (km/h) | Network | Straight line | Middle of all laps at that place |", "|---|---|---|---|"]
out += [f"| {n[0].upper() + n[1:]} | " + " | ".join(f"{v['speed'][k]:.1f}" for k in ("network", "straight_line", "middle_of_all_laps")) + " |" for n, v in pre["typical_error"].items()]
if (R / "fingerprint.json").exists():
    out += fingerprint(json.loads((R / "fingerprint.json").read_text(encoding="utf-8")), pre)
features, limit = (json.loads((R / f"{n}.json").read_text(encoding="utf-8")) for n in ("features", "missing_limit"))
races = [json.loads((ROOT / "configs" / f"{n}.json").read_text(encoding="utf-8")) for n in ("replay_races", "check_races")]
names = {r["id"]: f"{r['event'].replace(' Grand Prix', '')} {r['year']}" for r in races[0] + races[1]["races"]}
removed = {r: v["every timed lap after lap 1"] for k in ("races it was chosen on", "unseen races") for r, v in limit[k]["races"].items()}
if W.results():
    out += W.readme()
out += ["", "### The 35 features", "", "All are built to the same standard, in rounds. "
        "Round 1 is a simple version that is right, checked on races it was not built on, and says what its main weakness is.", "",
        "| Feature | Group | State | The locked test on 2026 | Checked on 2024 and 2025, or on older seasons | Main weakness |", "|---|---|---|---|---|---|"]
order = ["Incidents", "Drivers", "Constructors", "Races"]
for f in sorted(features, key=lambda f: (f["state"] == "not started", order.index(f["group"]), f["n"])):
    out.append(f"| {f['name']} | {f['group']} | {f['state'][0].upper() + f['state'][1:]} | {f.get('line_2026', 'Not in the test.')} | {f.get('check', '')} | {f.get('weakness', '')} |")
out += ["", f"A lap is compared with others only if at most {pct(limit['limit'])} of its speed readings are missing. "
        "Laps removed by this in each race with full telemetry: "
        + ", ".join(f"{names[r]} {v['removed']} of {v['laps']:,}" for r, v in removed.items()) + "."]
p = ROOT / "docs" / "results.md"
text = p.read_text(encoding="utf-8")
p.write_text(re.sub(r"(<!-- results -->\n).*(<!-- /results -->)", lambda m: m[1] + "\n".join(out) + "\n" + m[2], text, flags=re.S), encoding="utf-8", newline="\n")
