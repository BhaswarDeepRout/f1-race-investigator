<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-dark.svg">
  <img src="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-light.svg" width="100%" alt="F1 Race Investigator: Investigates past Formula 1 races, from steward decisions to race replays. Trains its own small network on telemetry.">
</picture>

**A web app that investigates past Formula 1 races with 35 features, and says for each of them whether it passed its test.**

**[Open the app](https://bhaswardeeprout.github.io/f1-race-investigator/)** · 33 races of 2024 to 2026 · no server, no account · unofficial, not connected to Formula 1, the FIA or any team

<a href="https://bhaswardeeprout.github.io/f1-race-investigator/#/replay/2026-miami"><img src="docs/img/app-replay.png" alt="The race replay of Miami 2026: the order of the cars on the left, all cars on the circuit in the middle, the messages of race control on the right" width="100%"></a>

<p>
  <a href="https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/pace/2025-british"><img src="docs/img/app-pace.png" alt="True race pace on a phone: who was really fastest at Britain 2025, without tyres, fuel and traffic" width="38%"></a>
  <a href="https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/fingerprint/2025-british"><img src="docs/img/app-fingerprint.png" alt="Driver fingerprint on a phone, with a red box that says it failed on 2026" width="38%"></a>
</p>

## What makes it different

- **One season was locked away.** The rules, models and settings were frozen and published first. Then the test on 2026 ran once, and every result was kept. One crash in the test script was [repaired before any score existed](DECISIONS.md#2026-12-29-the-locked-test-on-2026).
- **Failures stay on the page.** 10 features passed, 21 failed, 3 had too few cases to tell, and 1 can only be tested on artificial faults.
- **Every feature is held against something simple,** such as the average, the last race or a coin toss. Where the simple answer did as well, the page says so.
- **No language model runs in the app.** Sentences are fixed templates, filled in from saved numbers or from a simulation.

## Main findings

1. **The official documents give the answer away.** Decision documents say "alleged" or something similar in 288 of 300 cases that ended without action, and in 19 of 577 that ended with a penalty. A simple text model gets 74% of 179 documents of 2025 right with those words and 53% without them. So this project predicts only from messages that race control sent *before* the decision.
2. **Most of what had passed did not hold.** Of the seven earlier passes that could be judged on 2026, two held: "Find similar laps" and "Pit crew and strategy". An eighth had too few cases. Four features that had *not* passed before did better than their baseline on 2026. They do not get "passed" from one season.
3. **The network that names a driver knew the car as much as the driver.** From one corner of telemetry, a network with 338,213 parameters named the right driver in 48.8% of 49,828 corners of 2024 and 2025 (LightGBM 25.8%, guessing 5% to 6%). On the new cars of 2026 it fell to 4.7%, where a guess gets 4.5%.
4. **Telemetry did not help to predict penalties.** It added 0.040 AUC on 162 incidents of 2024 and 2025 (95% range −0.054 to 0.131), and −0.027 on 63 of 2026 (−0.208 to 0.138). That is no proof that it is useless: the samples are small.
5. **The simpler model often won.** On 1,008 artificial car faults a small decision tree was right in 80%, a neural network with an agent in 70% and a hand-written rule in 66%, so the app uses the tree. Teaching the network on 54,652 unlabelled laps first did not help.

## The locked test in one chart

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/locked-test-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/locked-test-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/locked-test-wide-dark.svg">
  <img src="docs/img/locked-test-wide-light.svg" width="100%" alt="Chart of the locked test: how much smaller the error of each feature was than that of its closest baseline, in 2025 and in 2026. Of the features that had passed before, Find similar laps and Pit crew and strategy held in 2026. These failed: Following another car (+45% to +24%), Overtake chance (+19% to +10%), Development race (+2% to +1%), Driver fingerprint (+23% to 0%), What if they'd pitted earlier? (+15% to 0%).">
</picture>

"Failed another rule" means that it beat its baseline but missed a second condition written before: where Overtake chance said about 70%, a pass followed in only 51%, and knowing the tyres did not help the tyre-wear forecast.
All numbers, with the rules and what each season gave, are in [docs/results.md](docs/results.md).

## All 35 features

| Feature | The question | Result |
|---|---|---|
| [Steward agent](https://bhaswardeeprout.github.io/f1-race-investigator/#/incidents/stewards) | What usually happens to an incident like this one? | Did not beat its baseline |
| [Penalty consistency](https://bhaswardeeprout.github.io/f1-race-investigator/#/incidents/consistency) | Did incidents like this one end the same way? | Did not beat its baseline |
| [Why is this car slow? agent](https://bhaswardeeprout.github.io/f1-race-investigator/#/incidents/slow) | What does the timing data show about a slow lap, and if nothing, which artificial fault does it look like? | Checked on artificial faults only |
| [Mistake finder](https://bhaswardeeprout.github.io/f1-race-investigator/#/incidents/mistakes) | Where did a driver possibly make a mistake? | Too few cases to tell |
| [Track limits map](https://bhaswardeeprout.github.io/f1-race-investigator/#/incidents/limits) | Where did drivers lose lap times for leaving the track? | Nothing could confirm the turn |
| [Driver fingerprint](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/fingerprint) | Can one corner of telemetry tell who is driving? | Failed on 2026 |
| [Teammate comparison](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/teammates) | Which teammate was faster, and where? | **Passed** |
| [True race pace](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/pace) | Who was really fastest, without tyres, fuel and traffic? | **Passed** |
| [Tyre management](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/tyres) | Whose tyres wear faster or slower than the field's? | Did not beat its baseline |
| [Racecraft: starts, overtakes, defending](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/racecraft) | Who won places on the track, at the start, by overtaking and by defending? | No better than a simpler count |
| [Pressure and rain](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/pressure) | Does a driver gain or lose time with a car close behind, in the last laps, or in the rain? | Did not beat its baseline |
| [Ghost lap](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/ghost) | If two laps started together, who would be ahead at each point? | **Passed** |
| [Perfect lap](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/perfect) | How fast would a driver's own best sectors be together? | Missed its limit in one race of 2026 |
| [Find similar laps](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/similar) | Which laps by other drivers look most like this one? | **Passed** |
| [Driver progress](https://bhaswardeeprout.github.io/f1-race-investigator/#/drivers/progress) | Has a driver moved closer to or further ahead of the teammate over the seasons? | Did not beat a simpler baseline |
| [Car strengths](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/strengths) | Where on the track does each car win and lose time? | Too few laps to tell |
| [Track fit](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/fit) | Who should be quick at this circuit? | Did not beat a simpler baseline |
| [Upgrade tracker](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/upgrades) | Did a team's pace change during a season? | Found changes, but not the race they began |
| [Pit crew and strategy](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/pits) | Which team loses least time in the pit lane? | **Passed** |
| [Reliability](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/reliability) | How often does a team's car break down? | Did not beat a simpler baseline |
| [Driver or car](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/driver-or-car) | How much of the pace is the driver, and how much is the car? | **Passed** |
| [Following another car](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/following) | How much time does a car lose behind another one? | Failed on 2026 |
| [Set-up guess](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/setup) | Which teams were fast on the straights, and which in corners? | Did not beat a simpler baseline |
| [Development race](https://bhaswardeeprout.github.io/f1-race-investigator/#/constructors/development) | Who got quicker against the others over a season? | Failed on 2026 |
| [Race replay](https://bhaswardeeprout.github.io/f1-race-investigator/#/replay/2026-miami) | Who was where at any moment of the race? | **Passed** |
| [Tyre-wear forecast](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/forecast) | How will the lap time move over the next 10 laps on these tyres? | Did not beat the same forecast without tyres |
| [What if they'd pitted earlier?](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/what-if) | Where would a car have finished with another plan? | Failed on 2026 |
| [Ask about a race](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/ask) | What do the pages say about this? | **Passed** |
| [Race report](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/report) | What happened in this race? | Too few lead changes to check |
| [Turning points](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/turning) | When did the race tilt towards its winner? | Beat its baseline, but its chances are too low |
| [Beat the strategist](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/strategist) | Can you do better with only what was known on that lap? | **Passed** |
| [Overtake chance](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/overtake) | How likely is this car to get past on this lap? | Failed on 2026 |
| [Safety car luck](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/safety) | Who gained or lost places while the safety car was out? | A second source agreed too rarely |
| [Rain switch point](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/rain-switch) | When did the field change tyres, and which tyre was quicker then? | Did not beat a simpler baseline |
| [Season what-if](https://bhaswardeeprout.github.io/f1-race-investigator/#/races/season) | Who would have won the championship under other points rules? | **Passed** |

## Limits

- **2024 and 2025 were looked at many times.** Only 2026 was a clean test, and it is used up. A failed feature can win "passed" back only on a season that nobody has seen.
- **The app says what a model expects.** It never says that a steward, driver or team was wrong. A reprimand or a warning counts as a penalty here.
- **The data has gaps.** Car positions lie on one line, so running wide cannot be seen. Four races are left out because their data failed the checks: Bahrain 2025, Miami 2025, Netherlands 2026 and Bahrain 2026.
- **Some labels were made by an AI assistant, not by independent people:** the samples of the penalty links, 90 laps and 59 events. All test questions for "Ask about a race" came from AI assistants as well.
- **"Why is this car slow?" names no cause.** It was checked on faults that we made ourselves.

More in [docs/results.md](docs/results.md#limits-in-detail).

## How it is built

- **Python** (pandas, scikit-learn, LightGBM, PyTorch on a laptop's processor) turns public timing data into tables, trains and checks the models, and writes small JSON files.
- **React, TypeScript and canvas** show them. The site is static, on GitHub Pages.
- **In the browser** run a race simulation and a decision tree with 69 nodes, which gives the same answers as Python on 200 test cases. The neural network does not run there: its answers were worked out beforehand.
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
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

On Linux or macOS, use `python3.12` for `python` and `.venv/bin/python` for `.venv\Scripts\python`. Tests that need the raw data are skipped, with the reason. Making all data and models again: [docs/reproduce.md](docs/reproduce.md).

## Credits and licences

**Data:** [TracingInsights](https://github.com/TracingInsights) (timing, telemetry, race control; MIT and Apache-2.0), [F1DB](https://github.com/f1db/f1db) (results; CC BY 4.0), [Jolpica](https://github.com/jolpica/jolpica-f1) (checks only; CC BY-NC-SA 4.0) and the [FIA's decision documents](https://www.fia.com/documents), which are linked and not republished. Their text came from [DDocs](https://github.com/TracingInsights/DDocs) (no licence found; used only to read outcomes and to measure the wording). Details in [DATA.md](DATA.md).

**Similar projects:**

- [steward-precedents](https://github.com/Vanshlikestocode/steward-precedents) finds similar older decisions and predicts the penalty from the text of the FIA's documents. This project starts from the messages before a decision, so the scores cannot be compared.
- [RAG_FOR_F1](https://github.com/Coachbet/RAG_FOR_F1) answers questions about the rules and predicts outcomes. It had already noticed the "allegedly" problem and removes those words. This project measures how much they give away, and does not use the documents as input.
- [F1-StratLab](https://github.com/VforVitorio/F1-StratLab) advises on race strategy with six agents. This project looks back at finished races and tests each feature against a simple baseline.

**Licence:** the code is under the [MIT licence](LICENSE). The data belongs to its sources. The typeface is Archivo (SIL Open Font License).
