"""Write the README below its header, with every number taken from a saved result file. The header belongs to another program and is never touched.

    python scripts/155_readme.py
"""

# ruff: noqa: E501
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
W, CHART = importlib.import_module("145_locked_words"), importlib.import_module("154_locked_chart")
APP = "https://bhaswardeeprout.github.io/f1-race-investigator/"
END_OF_HEADER = "</picture>\n"
COUNT = W.COUNT


def read(name, folder="results"):
    return json.loads((ROOT / folder / f"{name}.json").read_text(encoding="utf-8"))


def pct(v, digits=0):
    return f"{100 * v:.{digits}f}%"


def signed(v):
    return f"{W.MINUS if v < 0 else ''}{abs(v):.3f}"


def body():
    leak, tel, finger, pre, slow = read("baselines")["leak"], read("telemetry_test"), read("fingerprint"), read("pretrain"), read("slow_looks")["unseen"]
    new, features = W.results()[0], read("features", "web/src/lib")
    lib = "web/src/lib"
    races, left, tree = read("races", lib), read("left-out", lib), read("slow-reader", "web/public/data")
    same = len(read("slow_browser_cases"))
    rows = CHART.rows()
    had = [r["verdict"] for r in rows if r["before"]]
    judged, held = [v for v in had if v != W.FEW], had.count("passed")
    assert had.count(W.FEW) == 1
    others = [r["name"] for r in rows if not r["before"] and r["verdict"] == "passed"]
    count = {k: sum(f["result"] == k for f in features.values()) for k in ("passed", "failed", "few", "artificial")}
    d, t = tel["deciding_difference"], new["telemetry"]["better_than"]["text only"]
    best = finger["scores"][finger["winner"]]["100%"]["driver"]["mean"]
    trees = next(v for k, v in finger["scores"].items() if k.startswith("LightGBM"))["100%"]["driver"]["mean"]
    print_ = new["fingerprint"]
    acc = leak["accuracy_2025"]
    years = sorted({r["year"] for r in races})
    names = [f"{r['place']} {r['year']}" for r in left]
    assert features["fingerprint"]["result"] == "failed" and finger["winner"] == "network from scratch" and not tel["passed"]
    assert max(finger["differences_in_driver_right"][k]["100%"]["low"] for k in finger["differences_in_driver_right"] if k.startswith("pre-trained") and k.endswith("from scratch")) <= 0
    out = f"""
**A web app that investigates past Formula 1 races with {len(features)} features, and says for each of them whether it passed its test.**

**[Open the app]({APP})** · {len(races)} races of {years[0]} to {years[-1]} · no server, no account · unofficial, not connected to Formula 1, the FIA or any team

<a href="{APP}#/replay/2026-miami"><img src="docs/img/app-replay.png" alt="The race replay of Miami 2026: the order of the cars on the left, all cars on the circuit in the middle, the messages of race control on the right" width="100%"></a>

<p>
  <a href="{APP}#/drivers/pace/2025-british"><img src="docs/img/app-pace.png" alt="True race pace on a phone: who was really fastest at Britain 2025, without tyres, fuel and traffic" width="38%"></a>
  <a href="{APP}#/drivers/fingerprint/2025-british"><img src="docs/img/app-fingerprint.png" alt="Driver fingerprint on a phone, with a red box that says it failed on 2026" width="38%"></a>
</p>

## What makes it different

- **One season was locked away.** The rules, models and settings were frozen and published first. Then the test on 2026 ran once, and every result was kept. One crash in the test script was [repaired before any score existed](DECISIONS.md#2026-12-29-the-locked-test-on-2026).
- **Failures stay on the page.** {count['passed']} features passed, {count['failed']} failed, {count['few']} had too few cases to tell, and {count['artificial']} can only be tested on artificial faults.
- **Every feature is held against something simple,** such as the average, the last race or a coin toss. Where the simple answer did as well, the page says so.
- **No language model runs in the app.** Sentences are fixed templates, filled in from saved numbers or from a simulation.

## Main findings

1. **The official documents give the answer away.** Decision documents say "alleged" or something similar in {leak['no_action_with_hedge']} of {leak['no_action']} cases that ended without action, and in {leak['others_with_hedge']} of {leak['others']} that ended with a penalty. A simple text model gets {pct(acc['with those words'])} of {leak['n_2025']} documents of 2025 right with those words and {pct(acc['without those words'])} without them. So this project predicts only from messages that race control sent *before* the decision.
2. **Most of what had passed did not hold.** Of the {COUNT[len(judged)]} earlier passes that could be judged on 2026, {COUNT[held]} held: {' and '.join(f'"{r["name"]}"' for r in rows if r['before'] and r['verdict'] == 'passed')}. An eighth had too few cases. {COUNT[len(others)].capitalize()} features that had *not* passed before did better than their baseline on 2026. They do not get "passed" from one season.
3. **The network that names a driver knew the car as much as the driver.** From one corner of telemetry, a network with {pre['parameters']:,} parameters named the right driver in {pct(best, 1)} of {finger['windows']:,} corners of 2024 and 2025 (LightGBM {pct(trees, 1)}, guessing {pct(min(finger['chance'].values()))} to {pct(max(finger['chance'].values()))}). On the new cars of 2026 it fell to {pct(1 - print_['ours'], 1)}, where a guess gets {pct(1 - print_['chance'], 1)}.
4. **Telemetry did not help to predict penalties.** It added {signed(d['auc'])} AUC on {tel['cases']} incidents of 2024 and 2025 (95% range {signed(d['interval'][0])} to {signed(d['interval'][1])}), and {signed(t['value'])} on {new['telemetry']['incidents']} of 2026 ({signed(t['low'])} to {signed(t['high'])}). That is no proof that it is useless: the samples are small.
5. **The simpler model often won.** On {slow['tree']['cases']:,} artificial car faults a small decision tree was right in {pct(slow['tree']['right'])}, a neural network with an agent in {pct(slow['network']['right'])} and a hand-written rule in {pct(slow['rule']['right'])}, so the app uses the tree. Teaching the network on {pre['laps']:,} unlabelled laps first did not help.

## The locked test in one chart

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/locked-test-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/locked-test-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/locked-test-wide-dark.svg">
  <img src="docs/img/locked-test-wide-light.svg" width="100%" alt="{CHART.describe(rows).replace('"', '')}">
</picture>

"Failed another rule" means that it beat its baseline but missed a second condition written before: {two(rows, new)}
All numbers, with the rules and what each season gave, are in [docs/results.md](docs/results.md).

## All {len(features)} features

| Feature | The question | Result |
|---|---|---|
""".split("\n")
    out.pop()
    for f in sorted(features.values(), key=lambda f: (["Incidents", "Drivers", "Constructors", "Races"].index(f["group"]), f["n"])):
        path = "replay/2026-miami" if f["path"] == "races/replay" or "replay" in f["path"] else f["path"]
        out.append(f"| [{f['name']}]({APP}#/{path}) | {f['question']} | {('**' + f['state'].capitalize() + '**') if f['result'] == 'passed' else f['state'][0].upper() + f['state'][1:]} |")
    out += f"""
## Limits

- **2024 and 2025 were looked at many times.** Only 2026 was a clean test, and it is used up. A failed feature can win "passed" back only on a season that nobody has seen.
- **The app says what a model expects.** It never says that a steward, driver or team was wrong. A reprimand or a warning counts as a penalty here.
- **The data has gaps.** Car positions lie on one line, so running wide cannot be seen. {COUNT[len(left)].capitalize()} races are left out because their data failed the checks: {', '.join(names[:-1])} and {names[-1]}.
- **Some labels were made by an AI assistant, not by independent people:** the samples of the penalty links, 90 laps and 59 events. All test questions for "Ask about a race" came from AI assistants as well.
- **"Why is this car slow?" names no cause.** It was checked on faults that we made ourselves.

More in [docs/results.md](docs/results.md#limits-in-detail).

## How it is built

- **Python** (pandas, scikit-learn, LightGBM, PyTorch on a laptop's processor) turns public timing data into tables, trains and checks the models, and writes small JSON files.
- **React, TypeScript and canvas** show them. The site is static, on GitHub Pages.
- **In the browser** run a race simulation and a decision tree with {len(tree['nodes'])} nodes, which gives the same answers as Python on {same} test cases. The neural network does not run there: its answers were worked out beforehand.
- **Tests** run on every push, for [Python](.github/workflows/tests.yml) and for [the website](.github/workflows/pages.yml). One of them fails if any published score changes.
- Built with an AI assistant (Claude): it helped to plan the project and its rules, wrote most of the code and the texts, and checked the results. The owner chose the project, its direction, its look and its limits, and approved each step.

Every rule and every choice, with its date: [DECISIONS.md](DECISIONS.md). Calculations: [docs/how-it-is-worked-out.md](docs/how-it-is-worked-out.md).

## Run it

The website needs [Node](https://nodejs.org) 22.12 or later. Its data is in this repository.

```
git clone https://github.com/BhaswarDeepRout/f1-race-investigator.git
cd f1-race-investigator/web
npm ci
npm test
npm run build
npm run preview
```

Then open the address that the last command prints. The Python tests need [Python](https://www.python.org/downloads/) 3.12: `python --version` must say so. From the main folder, on Windows:

```
python -m venv .venv
.venv\\Scripts\\python -m pip install -r requirements.txt
.venv\\Scripts\\python -m pytest
```

On Linux or macOS, use `python3.12` for `python` and `.venv/bin/python` for `.venv\\Scripts\\python`. Tests that need the raw data are skipped, with the reason. Making all data and models again: [docs/reproduce.md](docs/reproduce.md).

## Credits and licences

**Data:** [TracingInsights](https://github.com/TracingInsights) (timing, telemetry, race control; MIT and Apache-2.0), [F1DB](https://github.com/f1db/f1db) (results; CC BY 4.0), [Jolpica](https://github.com/jolpica/jolpica-f1) (checks only; CC BY-NC-SA 4.0) and the [FIA's decision documents](https://www.fia.com/documents), which are linked and not republished. Their text came from [DDocs](https://github.com/TracingInsights/DDocs) (no licence found; used only to read outcomes and to measure the wording). Details in [DATA.md](DATA.md).

**Similar projects:**

- [steward-precedents](https://github.com/Vanshlikestocode/steward-precedents) finds similar older decisions and predicts the penalty from the text of the FIA's documents. This project starts from the messages before a decision, so the scores cannot be compared.
- [RAG_FOR_F1](https://github.com/Coachbet/RAG_FOR_F1) answers questions about the rules and predicts outcomes. It had already noticed the "allegedly" problem and removes those words. This project measures how much they give away, and does not use the documents as input.
- [F1-StratLab](https://github.com/VforVitorio/F1-StratLab) advises on race strategy with six agents. This project looks back at finished races and tests each feature against a simple baseline.

**Licence:** the code is under the [MIT licence](LICENSE). The data belongs to its sources. The typeface is Archivo (SIL Open Font License).""".split("\n")
    return "\n".join(out) + "\n"


def two(rows, new):
    """What the features that beat their baseline and still failed had missed."""
    which = {r["id"] for r in rows if CHART.short(r) == "failed another rule"}
    s = new["overtake"]["seventy"]
    assert which == {"overtake", "forecast"} and not new["forecast"]["also"]["knowing_the_tyres_helps"]
    return (f"where Overtake chance said about {pct(s['said'])}, a pass followed in only {pct(s['happened'])}, and knowing the tyres did not help the tyre-wear forecast.")


def written(text):
    """The whole README: the header as it is, and everything below it new."""
    head, found, _ = text.partition(END_OF_HEADER)
    assert found and head.startswith("<picture>")
    return head + found + body()


if __name__ == "__main__":
    p = ROOT / "README.md"
    p.write_text(written(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
