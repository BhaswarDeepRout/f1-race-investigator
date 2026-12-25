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
p = ROOT / "README.md"
text = p.read_text(encoding="utf-8")
p.write_text(re.sub(r"(<!-- results -->\n).*(<!-- /results -->)", lambda m: m[1] + "\n".join(out) + "\n" + m[2], text, flags=re.S), encoding="utf-8")
