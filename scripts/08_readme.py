"""Write the results in README.md from the saved results files, so no number is typed by hand."""

import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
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
out += ["", "### Does telemetry help? We could not show that it does", "",
        f"{m['cases']} two-car incidents from races and sprints in 2024 and 2025, {m['penalties']} of them penalised. The plan was committed before the only scoring run.", "",
        "| Logistic regression | AUC | Brier score, lower is better |", "|---|---|---|"]
out += [f"| {n[0].upper() + n[1:]} | {auc(m['scores'][n])} | {m['scores'][n]['brier']:.3f} |" for n in ("usual rate for the offence", "text only", "telemetry only", "text plus telemetry")]
out += ["", f"Telemetry added {diff['auc']:.3f} AUC (95% interval {diff['interval'][0]:.3f} to {diff['interval'][1]:.3f}). To pass it needed at least 0.050 with an interval above zero, "
        f"so this is a **{'pass' if m['passed'] else 'fail'}**. LightGBM, which could not change the result, gave {m['lightgbm_difference']['auc']:.3f}.", "",
        f"This is not proof that telemetry is useless. In a rough simulation made in planning, a test of about this size passes only {pct(chance['true AUC 0.65'])} of the time "
        f"if the true AUC is 0.65, and {pct(chance['true AUC 0.70'])} if it is 0.70.", "",
        f"The moment of each incident was found automatically: within 1 minute of the FIA time in {fc['finder']['within_1_min']} of {fc['finder']['checked']} cases "
        f"({pct(fc['finder']['share_of_all'])}). Left out of every model because it could not be placed or measured: {scored['penalty']['left_out']} of {scored['penalty']['cases']} penalties and "
        f"{scored['no penalty']['left_out']} of {scored['no penalty']['cases']} cases without one.", "",
        "The [20 most confident mistakes](results/telemetry_mistakes.md) are explained in plain words."]
tc, rc = (json.loads((R / f"{n}.json").read_text(encoding="utf-8")) for n in ("table_checks", "replay_checks"))
circuits = pd.read_json(R / "circuits.json")
a = tc["all"]
replay = {k: v for k, v in rc.items() if k != "corner_times"}
out += ["", "### Shared tables, checked against official data", "", "Every race and sprint from 2018 to 2025. Each mismatch is listed in [table_mismatches.csv](results/table_mismatches.csv).", "",
        "| Compared | Values | Mismatches | Races with one |", "|---|---|---|---|"]
for name, v in a.items():
    known = sum(v.get("explained", {}).values())
    note = f" (and {known} explained by a penalty or disqualification after the race)" if known else ""
    out.append(f"| {name[0].upper() + name[1:]} | {v['compared']:,} | {v['mismatches']}{note} | {v['sessions_with_mismatch']} of {v['sessions']} |")
out += ["", f"The replay has the official order at the end of every lap for {sum(v['positions_compared'] - v['positions_wrong'] for v in replay.values()):,} of "
        f"{sum(v['positions_compared'] for v in replay.values()):,} positions in {len(replay)} races. "
        f"All {len(circuits)} circuit outlines are within {circuits['difference_%'].abs().max():.1f}% of the official length."]
p = ROOT / "README.md"
text = p.read_text(encoding="utf-8")
p.write_text(re.sub(r"(<!-- results -->\n).*(<!-- /results -->)", lambda m: m[1] + "\n".join(out) + "\n" + m[2], text, flags=re.S), encoding="utf-8")
