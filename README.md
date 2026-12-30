<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-dark.svg">
  <img src="https://raw.githubusercontent.com/BhaswarDeepRout/BhaswarDeepRout/main/assets/readme-f1-race-investigator-light.svg" width="100%" alt="F1 Race Investigator: Investigates past Formula 1 races, from steward decisions to race replays. Trains its own small network on telemetry.">
</picture>

An app for investigating past Formula 1 races: incidents, drivers, constructors and strategy. It is being built in the open, one
milestone at a time. Small models only, all of them running in the visitor's browser.

**Open the app: https://bhaswardeeprout.github.io/f1-race-investigator/**

**Status:** the incident table is built, and the first question is answered for now: we could not show that telemetry helps, not in the first test and not on 2026. A small network can name the driver from one corner, but only in cars it has learned from: on the new cars of 2026 it did no better than a guess. All 35 features have a first version. The season 2026 was kept back for one final test, which has now been run once. The tables below say how each feature did in both tests.

Unofficial and non-commercial. Not connected to Formula 1, the FIA or any team.

## The first question

Race control notes an incident before anyone decides on it. Can a model say whether a penalty will follow, and does telemetry help?

Official decision documents look like the obvious input, but their wording gives the answer away. So this project uses them only as labels,
and takes its input from race control messages sent **before** the decision.

## Results so far

These are development numbers from seasons up to 2025, except in the section about the locked test on 2026. Where they speak of "the three races of the app", they mean the first three: São Paulo 2024, Monaco 2025 and Abu Dhabi 2025. The races added later are only shown, and no number here uses them.

<!-- results -->
### Incidents noted by race control

| Season | Noted | No penalty | Penalty | No known outcome | Two-car, race or sprint: no penalty / penalty | Notes that state an offence |
|---|---|---|---|---|---|---|
| 2018 | 17 | 12 | 2 | 3 | 6 / 1 | 12% |
| 2019 | 75 | 48 | 16 | 11 | 18 / 5 | 16% |
| 2020 | 37 | 18 | 11 | 8 | 15 / 7 | 11% |
| 2021 | 74 | 50 | 15 | 9 | 17 / 10 | 4% |
| 2022 | 192 | 83 | 73 | 36 | 35 / 29 | 83% |
| 2023 | 220 | 89 | 86 | 45 | 33 / 22 | 91% |
| 2024 | 298 | 143 | 110 | 45 | 38 / 36 | 90% |
| 2025 | 345 | 206 | 114 | 25 | 57 / 40 | 89% |

Links between a note and its outcome were checked by reading random samples: 1 of 60, then 0 of 60 were wrong or uncertain. The second sample was drawn after the rules were tightened.

### Decision documents leak the answer

| On-track decision documents, 2018 to 2025 | Contain "alleged" or similar |
|---|---|
| No further action | 288 of 300 |
| Any penalty | 19 of 577 |

| Predicting the outcome of 179 documents from 2025 | Correct |
|---|---|
| Usual outcome for the offence | 47% |
| With those words | 74% |
| Without those words | 53% |

### What the race control note alone can tell

Each season is predicted from earlier seasons only. AUC is 0.50 for guessing and 1.00 for perfect. The range is a 95% interval from resampling race weekends.

| 2024 and 2025 together | Cases | Usual rate for the offence | Text only |
|---|---|---|---|
| All incidents | 570 | 0.69 (0.63 to 0.73) | 0.64 (0.58 to 0.69) |
| Two-car, races and sprints | 171 | 0.55 (0.47 to 0.64) | 0.57 (0.48 to 0.66) |

**The locked test:** On 2026 a learned model sorted 68% of pairs rightly, and the usual outcome for the offence, which this page uses, 69%. The model was no better.

### Does telemetry help? We could not show that it does

162 two-car incidents from races and sprints in 2024 and 2025, 71 of them penalised. The plan was committed before the only scoring run.

| Logistic regression | AUC | Brier score, lower is better |
|---|---|---|
| Usual rate for the offence | 0.58 (0.50 to 0.66) | 0.245 |
| Text only | 0.57 (0.48 to 0.66) | 0.246 |
| Telemetry only | 0.61 (0.50 to 0.70) | 0.246 |
| Text plus telemetry | 0.61 (0.52 to 0.70) | 0.248 |

Telemetry added 0.040 AUC (95% interval -0.054 to 0.131). To pass it needed at least 0.050 with an interval above zero, so this is a **fail**. LightGBM, which could not change the result, gave 0.038.

**The locked test:** On 2026 telemetry added −0.027 AUC to the words of the note (95% interval −0.208 to 0.138), so it failed again.

This is not proof that telemetry is useless. In a rough simulation made in planning, a test of about this size passes only 40% of the time if the true AUC is 0.65, and 78% if it is 0.70.

The moment of each incident was found automatically: within 1 minute of the FIA time in 126 of 157 cases (80%). Left out of every model because it could not be placed or measured: 5 of 76 penalties and 4 of 95 cases without one.

The [20 most confident mistakes](results/telemetry_mistakes.md) are explained in plain words.

### Shared tables, checked against official data

Every race and sprint from 2018 to 2025. Each mismatch is listed in [table_mismatches.csv](results/table_mismatches.csv).

| Compared | Values | Mismatches | Races with one |
|---|---|---|---|
| Laps completed | 3,441 | 62 | 7 of 173 |
| Finishing order | 3,335 | 47 (and 317 explained by a penalty or disqualification after the race) | 7 of 172 |
| Fastest lap time | 3,153 | 82 | 43 of 163 |
| Fastest lap number | 3,153 | 49 | 16 of 163 |
| Number of stops | 2,202 | 59 | 21 of 117 |
| Total pit lane time | 1,929 | 88 | 44 of 109 |
| Pit stop lap | 1,076 | 11 | 7 of 34 |
| Pit lane time | 1,059 | 6 | 6 of 34 |
| Lap time | 60,401 | 0 | 0 of 54 |
| Position each lap | 60,401 | 0 | 0 of 54 |

The replay has the published order at the end of every lap for 3,710 of 3,712 positions in the three races of the app, and for 3,510 of 3,515 in three races that were not used to build it. All 33 circuit outlines are within 2.2% of the official length.

### Can a network learn to read telemetry without labels?

A small network (338,213 parameters) filled in hidden parts of 54,652 race laps from 2018 to 2023, without seeing driver, team or season. Tested on 12 other races from those seasons:

| Typical error in speed (km/h) | Network | Straight line | Middle of all laps at that place |
|---|---|---|---|
| 64 m hidden | 3.2 | 7.4 | 7.3 |
| 128 m hidden | 4.4 | 17.3 | 7.3 |
| 256 m hidden | 6.6 | 35.2 | 7.3 |

### Can one corner tell who is driving?

**The locked test: failed.** On 2026 it named the right driver in 4.7% of the corners. A blind guess among 22 drivers gets 4.5%. The numbers below are from the older seasons.

49,828 corners from 48 race weekends in 2024 and 2025, each season learned from the two before it. Guessing gives 5% to 6%. The mean of three runs, with a 95% interval from resampling race weekends.

| Model | Right driver, 25% of the labels | 50% | 100% |
|---|---|---|---|
| LightGBM on hand-made features | 21.1% (20.2 to 21.9) | 23.6% (22.7 to 24.5) | 25.8% (24.6 to 26.9) |
| Network from scratch | 37.7% (36.1 to 39.2) | 43.7% (41.8 to 45.5) | 48.8% (46.8 to 50.9) |
| Pre-trained, new last layer only | 27.5% (26.3 to 28.7) | 29.9% (28.6 to 31.3) | 31.6% (30.1 to 33.1) |
| Pre-trained, fully fine-tuned | 35.9% (34.2 to 37.5) | 42.9% (40.9 to 44.9) | 48.2% (46.2 to 50.3) |

**Winner by the rule fixed beforehand:** network from scratch. Pre-training never beat the same network from scratch.

| Is it the driver or the car? | LightGBM on hand-made features | Network from scratch | Pre-trained, new last layer only | Pre-trained, fully fine-tuned |
|---|---|---|---|---|
| Right driver | 25.8% (24.6 to 26.9) | 48.8% (46.8 to 50.9) | 31.6% (30.1 to 33.1) | 48.2% (46.2 to 50.3) |
| Guess the team, then toss a coin | 20.1% (19.2 to 21.0) | 32.2% (31.1 to 33.2) | 22.7% (21.7 to 23.6) | 32.1% (31.1 to 33.2) |
| Prefers the driver to the teammate (50% is chance) | 60.8% (59.8 to 61.7) | 72.8% (71.2 to 74.4) | 65.2% (63.9 to 66.6) | 71.6% (69.8 to 73.3) |

The winner tells teammates apart better than chance: 72.8% (71.2 to 74.4).

Without gear and engine speed, which give the car away, the winner is right in 26.3% (24.9 to 27.8) of corners and prefers the driver to the teammate in 63.6% (62.6 to 64.5).

**It knows a driver in a familiar car, not a driving style.** When a driver joins a new team, the network usually picks the teammate who was already there. These numbers were worked out after the score and changed no decision.

| Drivers | Corners | Network prefers the right driver to the teammate (50% is chance) |
|---|---|---|
| Both teammates stayed | 33,564 | 74.8% (73.0 to 76.5) |
| A newcomer, against the driver already there | 4,410 | 35.7% (31.6 to 39.8) |

The newcomers of 2025: HAM against LEC 24%, SAI against ALB 48%, TSU against VER 40%, COL against GAS 34%, LAW against VER 11%. Among all drivers, it names 53.4% (50.7 to 56.4) of corners right for those still in the team they were learned in, and 21.0% (19.3 to 22.7) for those who moved:

| Season | Driver | Learned at | Now at | Corners | Recognised | Taken for a driver who was at the new team before |
|---|---|---|---|---|---|---|
| 2025 | COL | Williams | Alpine | 883 | 0% | 31% |
| 2025 | HAM | Mercedes | Ferrari | 1,281 | 6% | 77% |
| 2025 | HUL | Haas F1 Team | Sauber | 1,276 | 69% | nobody to choose |
| 2025 | LAW | Racing Bulls | Red Bull Racing | 113 | 6% | 70% |
| 2025 | OCO | Alpine | Haas F1 Team | 1,280 | 6% | 31% |
| 2025 | SAI | Ferrari | Williams | 1,152 | 7% | 21% |
| 2025 | TSU | Racing Bulls | Red Bull Racing | 1,075 | 34% | 49% |

### The locked test: 2026, opened once

The season 2026 was used for nothing but the race replay until every rule, setting and model was frozen. Then the test ran once. A pass needs at least 10 cases, and a gain over every baseline whose 95% range stays above zero. The rules were published before the results.

**Of the eight features that had passed before and were in the test, two held, five failed and one had too few cases.** The other eight with "passed" were not in it. One of them, Perfect lap, lost it afterwards in a check against facts of 2026. On 2026, 566 of 567 best laps were right. But in Las Vegas nine of ten best sectors were within 0.201 s of the official ones, and the limit written before was 0.2 s.

| Feature | Before the test, from 2024 and 2025 together | Cases in 2026 | Verdict in 2026 | Ours and the baselines that count, 2026 | The same in 2025 alone | Verdict in 2025 alone |
|---|---|---|---|---|---|---|
| Steward agent | did not beat its baseline | 23 weekends | failed | the learned model: 0.678; the usual outcome for the offence, which the page shows: 0.687 | the learned model: 0.730; the usual outcome for the offence, which the page shows: 0.712 | failed |
| Why is this car slow? agent | checked on artificial faults only | 2 races | holds, on artificial faults only | the page: 0.832; the hand-written rule: 0.692 | the page: 0.781; the hand-written rule: 0.660 | holds, on artificial faults only |
| Driver fingerprint | passed | 20 weekends | failed | the network: 0.953; LightGBM: 0.957; the right team and a coin toss: 0.974 | the network: 0.499; LightGBM: 0.729; the right team and a coin toss: 0.651 | passed |
| Tyre management | did not beat its baseline | 18 races | passed | each driver's own wear: 0.184; one line for every driver: 0.190 | each driver's own wear: 0.155; one line for every driver: 0.150 | failed |
| Track fit | did not beat a simpler baseline | 19 races | passed | the forecast that counts the circuit: 0.375; the one without it, which the page uses: 0.379 | the forecast that counts the circuit: 0.269; the one without it, which the page uses: 0.267 | failed |
| Pit crew and strategy | passed | 21 races | passed | a team's stops of the season so far: 0.546; calling every team average: 0.604 | a team's stops of the season so far: 0.502; calling every team average: 0.536 | passed |
| Reliability | did not beat a simpler baseline | 23 races | passed | a team's own record: 0.374; the same chance for every car, which the page gives: 0.401 | a team's own record: 0.129; the same chance for every car, which the page gives: 0.132 | passed |
| Driver or car | passed | 3 pairs of teammates | too few cases to tell | half the difference of the drivers' parts: 0.546; "teammates are equal": 0.603; the gaps to old teammates: 0.850; a tenth of those gaps: 0.549 | half the difference of the drivers' parts: 0.230; "teammates are equal": 0.394; the gaps to old teammates: 0.151; a tenth of those gaps: 0.351 | too few cases to tell |
| Tyre-wear forecast | did not beat the same forecast without tyres | 20 races | failed | the forecast without tyres, which the page uses: 0.483; no change: 0.536; the straight line: 0.894 | the forecast without tyres, which the page uses: 0.406; no change: 0.446; the straight line: 0.802 | failed |
| What if they'd pitted earlier? | passed | 20 races | failed | the simulation: 1.073; "nothing changes": 2.054; the simulation without tyre wear: 1.070 | the simulation: 0.943; "nothing changes": 2.348; the simulation without tyre wear: 1.109 | failed |
| Mistake finder | too few cases to tell | 0 noted laps | too few cases to tell | none | none | too few cases to tell |
| Find similar laps | passed | 22 races | passed | the laps that the page finds: 0.180; laps with the same lap time: 0.227; random laps: 0.280 | the laps that the page finds: 0.152; laps with the same lap time: 0.185; random laps: 0.234 | passed |
| Driver progress | did not beat a simpler baseline | 10 pairs of teammates | failed | levels that move from season to season: 0.273; a model in which no driver ever changes, which the page uses: 0.228; the seasons in shuffled order: 0.256; the plain average: 0.244 | levels that move from season to season: 0.129; a model in which no driver ever changes, which the page uses: 0.147; the seasons in shuffled order: 0.167; the plain average: 0.148 | too few cases to tell |
| Following another car | passed | 23 races | failed | the average loss of earlier seasons: 0.285; "no loss": 0.376; "it is all the pace of the car ahead": 0.519 | the average loss of earlier seasons: 0.177; "no loss": 0.375; "it is all the pace of the car ahead": 0.320 | passed |
| Development race | passed | 19 races | failed | recent form: 0.379; a form in which nothing develops: 0.383; the season's average: 0.383; the last race: 0.478 | recent form: 0.267; a form in which nothing develops: 0.273; the season's average: 0.277; the last race: 0.386 | failed |
| Turning points | beat its baseline, but its chances are too low | 23 races | passed | the chances of the page: 0.787; the place alone: 1.113 | the chances of the page: 0.627; the place alone: 0.746 | passed |
| Overtake chance | passed | 23 races | failed | the chances of the page: 0.330; the usual rate: 0.367; the pace alone: 0.389; the gap alone: 0.366; the tyres alone: 0.420; the queue alone: 0.442 | the chances of the page: 0.234; the usual rate: 0.298; the pace alone: 0.290; the gap alone: 0.293; the tyres alone: 0.303; the queue alone: 0.333 | passed |
| Milestone 2: does telemetry help? | failed | 22 weekends | failed | text plus telemetry: 0.612; text only: 0.639 | text plus telemetry: 0.605; text only: 0.516 | passed |

Of the 17 features that foretell or name something, 6 passed on 2026, 8 failed, 2 had too few cases to tell, and one can only be tried on artificial faults. A feature that failed lost "passed". One that had not passed on 2024 and 2025 does not get it from 2026 alone.

Beat the strategist had no verdict of its own in the rules, so it keeps its state. On 2026 it was 0.22 places better than the same simulation without tyre wear (95% range −0.002 to 0.41), so that part could be chance.

Monaco 2026 could not be used where a car's position is needed, because the source has it on only 106 of 1,452 laps. Track fit and Development race ran without qualifying pace, which our source does not have for 2026. All races that were left out, and why, are in [DECISIONS.md](DECISIONS.md).

### The 35 features

All are built to the same standard, in rounds. Round 1 is a simple version that is right, checked on races it was not built on, and says what its main weakness is.

| Feature | Group | State | The locked test on 2026 | Checked on 2024 and 2025, or on older seasons | Main weakness |
|---|---|---|---|---|---|
| Steward agent | Incidents | Round 2 tried, its check failed | On 2026 a learned model sorted 68% of pairs rightly, and the usual outcome for the offence, which this page uses, 69%. The model was no better. | In 2024 and 2025, 570 incidents were predicted from earlier seasons only. The usual outcome for the offence puts a case with a penalty above one without in 68% of pairs, where 50% is a coin toss. Two learned models with more details were tried. The first reached 71% (95% range of the gain −0.1 to +5.7 points), the second, built after that, 68% (−5.2 to +3.1). Neither is reliably better, so the usual outcome is used. The agent answered 66% of the cases and was right in 74% of those; always saying "no penalty" would be right in 68% of them. | It knows how often an offence is punished, not what happened on track. Two very different crashes get the same chance, and it never sees the videos, radio or hearings that the stewards have. |
| Penalty consistency | Incidents | Round 2 tried, its check failed | Not in the test. | In 2024 and 2025, the 5 most similar older cases of 519 incidents ended the same way in 63% of comparisons, against 62% for any older case with the same offence. The difference could be chance (95% range −0.7 to +3.3 points). A second way to say what is similar was built after that, and did no better: 62.6% against 62.7%. So being similar in this data says little more than having the same offence. | Similar here means similar in the note and, for some pairs of cars, in the telemetry. What decides a case, such as who was ahead at the apex, is mostly not in this data. So a different ending does not show that decisions are inconsistent. |
| Why is this car slow? agent | Incidents | Round 2 tried, checked on artificial faults only | On 2 races of 2026 it named 83% of our artificial faults, against 69% for a hand-written rule. No real cause can be checked. | On unseen races, checked on artificial faults only. The page was tested exactly as it runs, on 1,008 artificial faults in 3 races: the four timing checks are open, and nothing is said that the timing data can show or rules out. Above 50% certainty it says what a lap looks most like. It does so for 77% of these faults and is right in 86% of those. Over all of them, the small decision tree is right in 80%, against 66% for a hand-written rule and 70% for the neural network with its agent. One kind could be tried on real laps, all from 2018 to 2023: of 30 on which race control noted a spin or a car off the track, the tree calls 21 most like a driver mistake, the rule 10. Of 56 other laps it is 5 and 1. The facts of the timing data are not counted as a success. | Only the driver mistake could be tried on real laps, and not in unseen seasons, because race control stopped sending such messages early in 2024. For the other kinds no real lap has a known cause. The tree only knows faults that we made ourselves. In the three races of the app, it finds 202 of 656 unexplained laps alike to one of them, and for the rest the page only lists what was measured differently. |
| Mistake finder | Incidents | Round 2 tried, too few cases to tell | On 2026 race control noted no lap that could be used, so nothing could be tested. | Too few cases to tell in unseen seasons. Race control stopped writing early in 2024 that a car "spun and continued", so no such lap of 2024 or 2025 can be used. On 2018 to 2023, with each season read by limits set on the others, the finder finds 49 of 68 noted laps and picks 8 of 137 other laps. The limits of the first version found 18 and picked 9. Calling every lap at least 0.7 s slow a mistake finds 60, but picks 85 others. In three unseen races the AI assistant, not a person, labelled 60 laps from drawings: 2 looked like a mistake, and the finder picked 4 laps, 2 of them among these. At least 10 are needed to judge. | The data has every car on one line, so running wide cannot be seen, and there is no data about locked wheels. Only the speed hints at a mistake. A car held up in one corner, or letting another one by, looks the same. |
| Track limits map | Incidents | Round 2 tried, its check failed | Not in the test. | The FIA publishes its own lists of deleted lap times. For 100 sessions in 2024 and 2025, 798 of 804 lap times on these lists are on this map (99%). Another 50 were deleted in race control's messages but are not on the lists. In a second look at the same seasons, made after the first score was known, 99.2% of the listed laps of 45 weekends are on the map, and 1.2 laps a weekend are wrong, against 1.7 when the messages are taken as they are. Nothing could confirm the turn: on 94 deleted laps, the car was unusually quick at the named turn above all in 5%, and chance alone gives 7%. The lists and the messages both come from the FIA, so this is not a pass. | It shows laps that were deleted, not every car that left the track. The rules, the way they are enforced, the kerbs and the gravel changed from year to year, so seasons cannot be compared. |
| Driver fingerprint | Drivers | Round 2 tried, failed on 2026 | On 2026 it named the right driver in 4.7% of the corners. A blind guess among 22 drivers gets 4.5%. | On 49,828 corners of 2024 and 2025, each season learned from the two before it, the network names the right driver in 48.8%. LightGBM on hand-made features reaches 25.8%, guessing the team and tossing a coin 32.2%, and guessing a driver 5 to 6%. Between two teammates it prefers the right one in 73%. This is the saved score of the first and only run. The page shows the average of three such networks, which names the right driver in 52.1%. That was scored later, after the first score was known. Mixing in the hand-made features gives 52.1%, no real gain, so they are left out. | It knows a driver in a familiar car, not a driving style. When a driver joins a new team, it mostly picks the teammate who was already there. Small differences between the two cars of a team may also help it. |
| Teammate comparison | Drivers | Round 2 tried, passed | Not in the test. | On three unseen races, the gap at the end of a sector is typically 0.04 s off the official one. Spreading the lap gap evenly over the lap is 0.19 s off. In 22 of 22 sectors with a clear gap, the right teammate is ahead. In a second look at the same seasons, made after the first score was known, 24 pairs of teammates were used, over a whole season each: 0.045 s off, against 0.204 s for the even spread (95% range of the gain +0.138 to +0.188). | Tyre age, traffic and team orders are not taken out of the shared laps, so that gap is not proof of who drives better. The true race pace beside it takes out tyres, fuel and traffic, and the page says when the two disagree. |
| True race pace | Drivers | Round 2 tried, passed | Not in the test. | In 45 unseen races, the average lap of a stint that was left out is predicted to 0.33 s. The plain average lap time is 2.32 s off, and 0.46 s when it is moved by what the other drivers gained or lost. In a second look at the same seasons, made after the first score was known, every part of the method was left out in turn, over 45 races. With all of them it is 0.33 s off, without tyres 0.43, without fuel and track 1.24, and without traffic 0.35. | Fuel is not published, so it is an estimate and cannot be told apart from the track getting faster or slower. A driver who saves tyres or holds others up on purpose looks slow. |
| Tyre management | Drivers | Round 2 tried, its check failed | On 2026 each driver's own wear missed by 0.184 s over 10 laps, against 0.190 s for one line for every driver. A small gain. | It did not work. In 38 unseen races, a driver's wear so far that season predicted the next race to 0.17 s for 10 laps, no better than the 0.17 s of one line for every driver. A second try let the driver and the car each move the line a little, and learned from earlier seasons too. It was built after the first result and did no better: 0.167 s against 0.166 s. So the page shows the field's line, and a driver's own laps beside it. | We could not show that drivers differ in tyre wear. A steeper or flatter stint is what happened that day, not proof of looking after tyres better. Traffic, saving tyres on purpose and set-up all look the same here. |
| Racecraft: starts, overtakes, defending | Drivers | Round 2 tried, its check failed | Not in the test. | Before it was run, 30 changes of order and close fights from three unseen races were picked by a written rule and labelled from drawings, by the AI assistant and not by a person. It agrees with 28 of 30; at least 27 were asked for. 11 of the 13 events labelled as overtakes are counted as one. The order at the end of lap 1 agrees with the positions published by Jolpica for 930 of 930 cars in 2024 and 2025. In a second look at the same seasons, made after the first score was known, the speed that each car measured itself was compared for 264 changes of order in 45 races. It agrees with 86% of what this page said. Simply counting every change without a pit stop did as well or better (range −0.017 to +0.000). So the page now uses that count, and this is not a pass. Only laps with a yellow flag and teammates who moved over are still left out. | Passes in the first corners after a safety car are missed when a yellow flag was shown on that lap, which happens in wild races such as São Paulo 2024. Two cars that swap places twice on one lap count as no overtake. |
| Pressure and rain | Drivers | Round 2 tried, its check failed | Not in the test. | No difference between drivers could be shown that beats both simple guesses. With a car less than a second behind, the average driver lost 0.10 s a lap in 45 unseen races. A second try, built after the first had failed, takes figures of all earlier races apart into driver and car. It misses the next race by 0.216 s, against 0.225 s for the field's average, but 0.219 s for assuming no change, which could be chance (95% range of the gain −0.008 to +0.014 s). For the last 10 laps it is 0.246 s against 0.247 s, which could be chance too. Only 7 wet weekends could be checked, and nothing was found there. So the page shows what happened and foretells nothing. | A car is often followed closely because it is already slow, and the last laps are often driven to save the car. So a loss of time here has many possible reasons besides pressure. |
| Ghost lap | Drivers | Round 2 tried, passed | Not in the test. | On 3,019 unseen laps, the time at the end of sector 2 is typically 0.03 s off the official one when it is kept hidden, about 2 m on the road. The field's usual lap would be 0.15 s off. In a second look at the same seasons, made after the first score was known, 45 races were used: 0.030 s off, against 0.163 s for the field's usual lap. | Both cars are drawn on the same line, so it shows time, not two driving lines. Fuel, tyres, wind and traffic differ between the laps, most of all between seasons. |
| Perfect lap | Drivers | Round 2 tried, missed its limit in one race of 2026 | Not in the locked test. On 2026, 566 of 567 best laps were right. But in Las Vegas nine of ten best sectors were within 0.201 s of the official ones, and the limit written before was 0.2 s. | The FIA's lists of best sector times for 2018 were compared with ours: 2,082 of 2,097 values agree to the thousandth (99.3%). The first try gave 98.9%, just under the 99% asked for beforehand. The pit lane at Silverstone is shorter than the track, and sectors that end there are now left out. Most of the rest are the last laps in Canada, where the flag was shown too early and the FIA did not count them. As a second source, 162 best sectors of three unseen races were worked out from the car's own speed: they are typically 0.04 s off the official ones, and nine of ten within 0.07 s. | It is a best case, not a lap that was certainly possible. A quick sector can cost tyre grip for the next one, and a tow or a drying track helps on one lap only. |
| Find similar laps | Drivers | Round 2 tried, passed | On 2026 the laps it finds were 0.18 s apart in how they split over the sectors, against 0.23 s for laps with the same lap time. | In 45 unseen races, the five closest laps lose their time in the same sectors: they are 0.15 s apart in how the time splits over the sectors, against 0.24 s for random laps of the same race and 0.19 s for laps with the same lap time. The closest laps were nearer than random ones in 45 of 45 races. Sector times are not read by the distance. Comparing laps by time instead of speed was tried on 122 races of 2018 to 2023 and is not better (0.163 against 0.158 s), so nothing was changed. | Alike in speed does not mean driven alike. The pedals agree only a little better than on random laps: they differ on 12.9% of the lap, against 14.1%. |
| Driver progress | Drivers | Round 2 tried, its check failed | On 2026 it missed the gap to a teammate by 0.27% of a lap. A model in which no driver ever changes missed by 0.23%. | No progress could be shown. For 30 driver seasons in 2024 and 2025, the seasons before foretell the gap to the teammate, and count how strong each teammate was. With levels that move from season to season they miss by 0.117% of the lap time. The same model in which no driver ever changes misses by 0.128%. That gain of 0.011 can be chance (95% range −0.018 to 0.041, 17 pairs of teammates, each counted once). So what helps is counting how strong each teammate was. This page uses the simpler version, without change. The seasons in shuffled order miss by 0.147%, and the plain average of the earlier seasons by 0.175%. At first we compared only with those two and called it passed. That was wrong. The first version of round 1, a straight line, missed by 0.24% against 0.27% shuffled. | It cannot show that a driver got better or worse. It shows the gap to each teammate, and the teammate changes too. A car that suits one of two teammates better looks like a quicker driver. Drivers who never changed teams are hard to compare with others. |
| Car strengths | Constructors | Round 2 tried, too few cases to tell | Not in the test. | In 42 unseen races, the order of top speeds agrees with the official speed trap with a rank correlation of 0.69 (1 is the same order, 0 is chance). The first half of a race predicts the second half to 0.152 s, against 0.223 s when every car is called average. On 122 races of 2018 to 2023 the split by kind of place is 0.133 s off, against 0.182 s for the team's gap spread evenly over the lap and 0.236 s for "average". Whether that holds in 2024 and 2025 could not be shown: for most of those races we have only about six laps of each car, and with so few laps the test fails even on the older races. | It measures the car, its drivers and its set-up together. In the three races of the app together, the first half of a race predicts the second hardly better than calling every car average (0.186 against 0.201 s), and worse in slow corners. In rain the order can be wrong, as in Australia in 2025. |
| Track fit | Constructors | Round 2 tried, its check failed | On 2026 counting the circuit missed by 0.375% of a lap, against 0.379% without it. A very small gain. | The kind of circuit, which was the idea of this page, does not help. On 35 unseen dry races, a forecast that counts the circuit misses a team's race pace by 0.256% of a lap, and the same forecast without it by 0.254%. So the page uses the one without. That one clearly beats the last race's result (0.343%) and the average of the season so far (0.266%), but because it follows recent races and qualifying, not because of the circuit. In round 1 it was the same: 0.27% with the circuit and 0.26% without. | It cannot say which team a circuit suits. Ten teams and some 20 races a season are too few to learn that, and what a team gained at a circuit hardly came back a year later. The expected order is the order of the season so far. |
| Upgrade tracker | Constructors | Round 2 tried, its check failed | Not in the test. | Since 2018, 11 of 79 team seasons have a change of pace that stands out, and all 11 go the same way in qualifying, which was never used. In random orders of the races a change is reported in 4.1% of cases (limit 5%). But the race after which it changed is not found: it explains 20% of the differences in qualifying, and simply taking the middle of the season explains 15% (95% range of the gain −2 to +12 points). So the page compares the two halves of a season and names no race. Without Monaco 2025, where some cars drove slowly on purpose, it is the same with 12 changes. Round 1 had only 4 changes in 20 team seasons, too few to tell. | It says that pace changed, not when and not why. After weekends with three or more kinds of new part, pace changed by −0.04% over three races, and after weekends without any by −0.02%: no difference could be shown. The others change too, and most seasons show no clear change. |
| Pit crew and strategy | Constructors | Round 2 tried, passed | On 2026 a team's stops so far missed the next race by 0.55 s, against 0.60 s for calling every team average. | In 43 unseen races, a team's stops so far that season predict its next race to 0.43 s, against 0.47 s for calling every team average. The gain is small, but it holds over the races. The page now does the same as this check: only stops before the race, and at least five. That gives 0.44 s against 0.48 s over 42 races (95% range of the gain +0.03 to +0.05). Counting last season's stops too gives 0.43 s, no clear gain. | The source has the time in the pit lane, from entry to exit, not how long the car stood still. So driving in and out counts too, and most teams are closer together than one stop differs from the next. |
| Reliability | Constructors | Round 2 tried, its check failed | On 2026 a team's own record did better than one chance for every car (log loss 0.374 against 0.401, lower is better). | In 45 unseen races, a failure ended 30 of 894 starts. A team's own record foretells failures no better than the average of all teams (log loss 0.153 against 0.154, 95% range of the gain −0.001 to +0.004). So every car gets the same chance on this page. Failures and crashes are now apart in every season: F1DB's reasons agree with the published ones for 303 of 323 stops up to 2023. Round 1 had to count both together for 2024 and 2025, and did no better (0.308 against 0.310). Our own count of laps agrees with the published one for 947 of 952 cars. | No team can be called more reliable than another. Failures are rare, so three seasons of one team hold only a few. The reasons are short words from one source, and a team may give another reason than the real one. |
| Driver or car | Constructors | Round 2 tried, passed | On 2026 there were only 3 new pairs of teammates, too few to tell. | When two known drivers become teammates, the difference of their parts, learned from earlier qualifyings only, should predict their gap in the races of that season. For the 23 such pairs since 2019 it misses by 0.21% of a lap. "Teammates are equal" misses by 0.27% (95% range of the gain 0.02% to 0.11%), and the gaps to old teammates by 0.49%, or by 0.27% if only a tenth of them is believed. But 19 of the 23 pairs come from the seasons that the model was built on, 2019 to 2023, each with a setting that was chosen without its season. Only 4 pairs are newer. On those, the gaps to old teammates did better (0.15% against 0.23%). Round 1 had 4 pairs, too few to tell. | Most of a gap between new teammates still comes as a surprise. So the ranges are wide, and nearly no driver can be told apart from a usual one. Few drivers change teams, so most are only compared through a chain of teammates. It says nothing about who is better in the rain or in a fight. |
| Following another car | Constructors | Round 2 tried, failed on 2026 | On 2026 it missed a team's loss by 0.29 s a lap, against 0.38 s for "no loss". The gain could be chance (95% range −0.04 to 0.22 s). | In 43 unseen races, a car less than a second behind another one lost 0.34 s a lap on average (95% range 0.27 to 0.40), against its own laps on a clear road. The average loss of earlier seasons predicts a team's loss in a race to 0.27 s, against 0.38 s for assuming no loss. A team's own earlier loss does no better than the average of all teams (0.27 s), so no difference between teams could be shown. It also does better than the pace of the car ahead alone (0.37 s against 0.18 s). Taking a part of that pace, learned from earlier seasons, gives 0.23 s, which is not clearly worse. | It cannot tell why time is lost. The pace of the slower car ahead alone would explain 0.55 s a lap, more than the whole loss, so what the air behind another car costs cannot be measured this way. |
| Set-up guess | Constructors | Round 2 tried, its check failed | Not in the test. | The page no longer guesses a set-up. A lean, made from the speed on the straights and the speed in corners, should agree with official times better than either speed alone. In 42 unseen races of 2024 and 2025 it did: a rank correlation of 0.46, against 0.41 for the straights and 0.15 for the corners (1 is the same order, 0 is chance). But over all 160 races since 2018 the gain on the straights is only 0.013 (95% range −0.004 to +0.028), so it can be chance. We count the stricter answer. In round 1 the guess was worse than the straights alone (0.31 against 0.41). | The two speeds are measured, but they do not show a choice of the team. Engine, drag and grip of the car itself look the same as a set-up, and teams do not publish theirs. |
| Development race | Constructors | Round 2 tried, failed on 2026 | On 2026 it missed by 0.379% of a lap, against 0.383% if nothing develops. The gain could be chance (95% range −0.009 to 0.018). | Teams do move over a season, and counting that helps to foretell the next race. On 35 unseen races, recent form misses a team's race pace by 0.254% of a lap. The same forecast in which nothing develops misses by 0.264% (95% range of the gain 0.004 to 0.015), the plain season average by 0.266%, and the last race by 0.343%. The gain is small, about a twenty-fifth of the miss. In round 1, without qualifying, it could still be chance (0.261% against 0.266%). A clear trend over a whole season was found in 3 of 20 team seasons, where random orders would give 0.8, and is wrongly named in 3.9% of them (limit 5%). | Most teams move less over a season than from one race to the next, so the order after each race is mostly noise. Carrying a trend on into the next race did not help. Everything is against the middle team, which changes too. |
| Race replay | Races | Round 2 tried, passed | Not in the test. | On three races that were not used to build it, the order at the end of each lap agrees with the published one for 3,510 of 3,515 positions. The drawn place was also compared with the one that the car's own speed gives. In three unseen races, half of the moments are within 4 to 6 m and nine of ten within 14 m. A car that went round at one speed would be 61 to 139 m off. | Cars are drawn on one line, because the source cannot show where on the track's width they were. Positions arrive about four times a second, so a close pass can look a little early or late. The positions are published ready-made, and how they were processed is not known. |
| Tyre-wear forecast | Races | Round 2 tried, its check failed | On 2026 it was 0.48 s a lap off. A version that knows the tyres did no better (0.48 s), so what the page is about could not be shown. | On 230,938 forecasts in 40 unseen races, it is typically 0.448 s off. The straight line through the stint is 0.811 s off, and no change at all 0.482 s. The range held 80% of the real laps, and should hold 80%. The first version also knew the kind, the age and the earlier wear of the tyres. It is 0.441 s off, not clearly better (95% range of the gain −0.007 to +0.024), so the page now does without them. A tyre forecast that gains nothing from knowing the tyres is not a pass. | It is only a little better than saying that nothing changes. It cannot foresee a sudden drop in grip, a driver starting to push, or traffic. How it splits the change into tyres and fuel is an estimate, because fuel is not published. |
| What if they'd pitted earlier? | Races | Round 2 tried, failed on 2026 | On 2026 it was 1.07 places off, no better than the same simulation without tyre wear (1.07). "Nothing changes" was 2.05 off. | In 40 unseen races, 721 cars drove their real plan again, just as this page does it. The finishing place is 0.9 places off, against 2.3 for "nothing changes from the order before the stop". The real place was within the range 87% of the time; the aim was 80%. When pace is judged only from the laps before a stop, it is 1.4 places off. The race time is typically 7 s off. In a second look at the same seasons, made after the first score was known, the simulation was run with and without tyre wear, over 40 races: 0.88 places off with it, 1.07 without it (95% range of the gain +0.07 to +0.32), and 2.28 if nothing changes. | All other cars keep the times they really drove. In a real race they would have reacted, for example by stopping earlier themselves. About one car in 6 cannot be simulated at all. New tyres are assumed to be there, and in rain the simulation knows nothing about tyre wear. |
| Ask about a race | Races | Round 2 tried, passed | Not in the test. | The AI assistant wrote 60 questions with their answers before the matching was built, and the same assistant then built the matching. On the first run, 39 of the 45 questions with an answer were answered right, 1 wrong, and 5 were refused. Of the 15 questions without an answer, 15 were refused and none got a wrong answer. Picking the page whose name and question share most words finds the right page for 12 of 45, and never refuses a question that shares a word. Then another AI assistant wrote 60 questions after reading the matching, some of them to find weak spots: 19 got an answer to another question than the one asked, 11 were answered, 2 were unclear and 28 were refused. That was a fail. Since then a question is refused if a word that carries meaning is left over. A second set of 60 outside questions, written without looking at the new matching, gave 12 right, 1 wrong, 1 unclear and 46 refused. A third set of 60, again written without looking at the matching, gave 26 right, none wrong and 34 refused. 56 of its questions have an answer in our data, so less than half of those got one, and that was not a pass either. After each of these sets more kinds of answers were added. A fourth set of 60 gave 36 right, none wrong and 24 refused. That is 64% of the 56 questions with an answer, so by the rule written before it (at least half, and at most 3 wrong) it passed, and nothing was added since. But all four sets were written by another AI assistant. No real visitor has tested this page yet. | It matches words and does not understand language. Its test questions came from AI assistants, and real visitors may ask in other ways. It still refuses many questions that the pages could answer. Then it suggests the closest questions that it knows. |
| Race report | Races | Round 2 tried, too few cases to tell | Not in the test. | Checked on 172 races of 2018 to 2025. Every number, name and lap in 2,156 sentences was read again from its saved result, with no mismatches. Compared with results published elsewhere, 172 of 172 podiums are right. The order in which the cars crossed the line, without penalties, gives 158. The leader is right on 3,284 of 3,284 laps, and the laps of the winner's stops are the same in 159 races. The published results and ours go back to the same timing, so the leader was worked out again from the cars' own speed. It is the same on 197 of 197 laps in three unseen races. But the lead never changed on these laps, so this shows little, and it is not a pass. | It only tells what the data holds, in the same few sentences for every race. It does not know why something happened, and it cannot tell which moment people will remember. |
| Turning points | Races | Round 2 tried, its check failed | On 2026 its chances were better than the place alone (log loss 0.79 against 1.11, lower is better). | The chances predict the winner of 45 unseen races better than the place and the stage of the race do (log loss 0.73 against 0.83, lower is better). The favourite won on 79% of the laps and the leader on 78%, so no difference between the two could be shown. But the chances of a favourite are too low, so this part of the check failed: a chance of 60% to 80%, 71% on average, came true in 82% (95% range 71 to 92%). Round 2 tried to correct that with one number learned from earlier seasons. It did not help: log loss 0.735 against 0.734, and where 71% was said, 82% won. So the chances are shown as they were. Of 269 moves of 20 points or more, 110 were mostly undone within two laps and are not called turning points. | A favourite is safer than the page says, and simply naming the leader is right about as often. The seasons up to 2023 did not show that error clearly, so it could not be learned from them. The page also does not know about stops, rain or safety cars still to come, so a chance can jump when they arrive. |
| Beat the strategist | Races | Round 2 tried, passed | On 2026 it was 0.22 places better than the same simulation without tyre wear (95% range −0.002 to 0.41), so that part could be chance. | In 40 unseen races, 721 cars drove their real plan in this game. The real finishing place was within the range 89% of the time; the aim was 80%. The middle of the range is 1.0 places off, against 2.2 when the places at the start of the game are kept. In a second look at the same seasons, made after the first score was known, the game was run with and without tyre wear, over 40 races: 1.02 places off with it, 1.40 without it (95% range of the gain +0.23 to +0.54), and 2.22 when the places are kept. | Nobody reacts to you: the other cars keep the times they really drove. A real team also knows its fuel, its tyre sets and its driver's radio, which are not published. At Monaco the game is not better than keeping the places at its start. |
| Overtake chance | Races | Round 2 tried, failed on 2026 | On 2026, when it said 60% to 80% (70% on average), a pass followed in only 51% (95% range 42% to 65%). | In 45 unseen races, 9,470 such laps were predicted from earlier seasons only, and 1,077 ended with a pass. The chances are better than the usual rate for that gap and circuit (log loss 0.220 against 0.293, lower is better). When a chance of 60% to 80% was given, 70% on average, a pass followed in 67% (95% range 59 to 75%). It is also better than each of its measurements alone; the best of them, pace, gives 0.295. | Where nobody can pass, it still expects a few passes: at Monaco 2025 the chances add up to 5.4, and there was one. It does not know about damage, orders from the pit wall or drivers who save their tyres. |
| Safety car luck | Races | Round 2 tried, its check failed | Not in the test. | In 2024 and 2025, the order before and after 27 unseen periods agrees with the positions published by Jolpica for 979 of 979 cars. From the lap before a stop to the end of the lap out of the pits, a stop cost 2.3 places during such a period and 4.4 on a clear track, 2.2 fewer (95% range 0.9 to 3.4, 17 races). In a second look, one average for all such periods foretells what a stop costs to 1.92 places, against 2.76 for "as on a clear track", over 18 races. An own figure for a virtual safety car gives 1.83, no clear gain. As a second source, the order was worked out from the cars' own speed. The one unseen race that could be used gave 33 of 35 places the same, just under the 95% asked for beforehand, so this is not a pass. | It shows places at the end of the period, or one lap later when a car stopped on its last lap, and not at the flag. A car that stopped may win places back later, when others still have to stop, and one that gained places may lose them again. |
| Rain switch point | Races | Round 2 tried, its check failed | Not in the test. | Our own calculation should say which of two cars on different tyres was quicker, without having seen them. For 10 changes of tyres in 8 races since 2018 it was right in 76% of the pairs. "The tyre that most cars are on" was right in 64%. The gain can be chance (95% range −6.8 to +32.0 points). So the page uses the simpler sign: it shows the lap from which most cars were on the other tyre, and the lap times on both, and names no best lap. Only 2 of the changes are from 2024 and 2025. Round 1 had just those 2, too few to tell. | When the track dries, most cars change within a few laps, often behind a safety car. So there are seldom enough laps on both tyres. The field can also be late: most cars on a tyre does not prove that it was the quicker one. The three races of the app have no such change. |
| Season what-if | Races | Round 2 tried, passed | Not in the test. | With the real rules, all 253 places and totals in the official drivers' and teams' standings of 2018 to 2025 come out exactly, with none wrong. One wrong point would be a fail. Counting only 25 points down to 1 for every race gets 154 of them wrong. The official totals are from the FIA's points documents, which this calculation does not use. | Teams and drivers would have raced differently under other rules. So this shows how the same results would have been counted, not what would have happened. |

A lap is compared with others only if at most 10% of its speed readings are missing. Laps removed by this in each race with full telemetry: São Paulo 2024 0 of 1,115, Abu Dhabi 2025 34 of 1,136, Monaco 2025 0 of 1,403, São Paulo 2025 0 of 1,230, Abu Dhabi 2024 0 of 1,014, Monaco 2024 0 of 1,217.
<!-- /results -->

`penalty` means that the stewards imposed anything on the official list, including a reprimand, warning or fine.
Rules and choices are in [DECISIONS.md](DECISIONS.md), sources and licences in [DATA.md](DATA.md).

## Limits

- Before 2022, most notes do not say what the offence was, and many investigations were never noted first. The steward models are fitted on 2022 onwards.
- Some noted incidents have no outcome that could be matched with certainty. They are left out, not guessed.
- The link samples were read by the AI assistant that wrote the code, not by an independent person. It also labelled the 90 laps of the mistake finder and the 59 events that racecraft is checked against.
- "Why is this car slow?" never names a cause. It says what the timing data shows, or which of our artificial faults a lap looks most like. Being right about artificial faults proves nothing about real races, and no real lap has a known cause to check it against.
- The chance to win after each lap is too low for a clear favourite: that part of its check failed. It says when a chance moved, not who caused it.
- Ten teams and some 20 dry races a season are few. The kind of circuit does not help a forecast. The upgrade tracker can say that a pace changed, but not after which race and not why. The set-up guess said no more than the straight-line speed alone, so its page now shows only two measured speeds. At Monaco 2025 some cars drove slowly on purpose, and without that race Ferrari would also have a change in 2025.
- From 2024 the published results do not say why a car stopped. The reliability page takes the reasons from F1DB in every season. On 2024 and 2025 no team could be shown to fail more often than another. On 2026, with many more failures, a team's own record did help, but all of that came from two teams, Aston Martin and Cadillac, with 33 of the 58 failures. Without them nothing of the gain is left, so the page stays as it is.
- Driver or car and the rain switch point have only 4 and 2 cases in 2024 and 2025, so they are judged on all seasons since 2019 and 2018, each with settings chosen without it. Driver or car beats its baselines there, but 19 of its 23 pairs come from the seasons it was built on, and in the 4 newer pairs the gaps to old teammates did better. In none of the three races of the app did most cars change to another kind of tyre.
- "Ask about a race" was asked four sets of 60 questions from outside. The first three were no pass: 19 wrong answers in the first, and 46 and 34 refusals in the next two. In the fourth none was wrong, 36 were right and 24 were refused, so 64% of the 56 questions with an answer got one, and that is a pass by the rule written before. All four sets were written by another AI assistant. No real visitor has tested it yet.
- Driver progress does not show that any driver got better or worse. A model in which no driver ever changes foretells the next season about as well.
- An audit asked six harder questions of the 20 features that had passed or run under easier rules. 17 of the 19 that had passed lost it, and 11 of those have it back after one more look at 2024 and 2025. These two seasons have now been looked at many times, so only a season that was never used could confirm it. That season was 2026, and five of the features that had passed failed on it: driver fingerprint, what if they'd pitted earlier, following another car, development race and overtake chance. It has now been used too. Perfect lap, which was not in that test, later missed a limit in one race of 2026 and lost "passed" as well.
- The race report, the track limits map and the safety car page agree with the official data, but no second, independent source could confirm them. The published car positions lie on one line and may have been processed with the timing data, so they do not count as one.
- The tyre-wear forecast did no better with the kind and age of the tyres than without, so it runs without them. Racecraft did no better than counting every change of order without a pit stop, so it now counts that way.
- The season what-if counts the same results in another way. Under other rules, teams and drivers would have raced differently.
- A warning and a reprimand count as a penalty wherever this project speaks of one.

## Run it

Python 3.12 on Windows, about 700 MB of data.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONUTF8 = "1"
.venv\Scripts\python scripts\01_fetch_small.py
```

Then run `02_build_tables.py`, `03_build_incidents.py`, `05_check_seasons.py`, `06_baselines.py`, `07_report.py` and `08_readme.py` from
`scripts` in that order. `04_link_sample.py` draws links to read by hand. For the telemetry test, run `09_fetch_pairs.py --go` and then `10` to `16`.
`14_telemetry_test.py` scores once and refuses to run again while its result file exists. Tests: `.venv\Scripts\python -m pytest`.

For the telemetry network and the driver fingerprint, run `40_lap_points.py pretrain` and `40_lap_points.py label`, then `41_pretrain.py 1`, `42_corner_windows.py`,
and `43_fingerprint.py` with `settings`, `score` and `pedals` in that order. Its score also runs only once. `44_who_moved.py` then looks at drivers who changed teams.

The website needs Node 22 or later. Its data is already in `web/public/data`. To make it again, run `20_fetch_races.py`, once more with `--unseen`,
then `21` to `24`, `33`, `25` to `32`, and `50` to `56`, with `53_features.py` last. `50` and `54` take `settings` or `check`, `54` and `56` write the website's files with `app`, `56` first needs `rows`,
and `32_missing_limit.py` runs once more with `--unseen`. The race simulation is checked with `node tools/check-strategy.mjs check` in `web`.

For the incident pages, run `60_full_points.py`, `62_slow_cases.py` with `real`, `train` and `test`, `64_slow_agent.py` with `choose`, `check`, `63_incident_checks.py`, `65_mistake_check.py`,
and `66_incident_data.py`, first with `links`. `61_label_laps.py` draws the laps that were labelled by eye. The agent trains on a laptop in about three minutes. `68_slow_looks.py` with `cases`,
`check` and `export` compares it with a decision tree, which the page uses.

For the driver pages, run `70_driver_figures.py`, `71_driver_checks.py` and `72_driver_data.py`. The fingerprint uses the answers that `43_fingerprint.py` saved.

For overtakes, safety cars and turning points, run `84_fetch_places.py`, which fetches the published positions that they are checked against, then `80_chain_rows.py`, `82_chain_checks.py` and `83_chain_data.py`. `81_label_events.py` draws the events that were labelled by eye.

For the pages about a team's season, run `90_season_tables.py`, `91_season_settings.py`, `92_declared_parts.py`, first without and then with `links`, `93_season_checks.py` and `94_season_data.py`.

```powershell
cd web
npm ci
npm run build
npm run preview
```

While the preview runs, `node tools/check-cover.mjs` opens every page at 820 and 1040 px and fails if a picture covers text. `node tools/measure.mjs behaviour` clicks through every page.

How each number is worked out: [docs/how-it-is-worked-out.md](docs/how-it-is-worked-out.md).

## Licence

The code is MIT. The data belongs to its sources. Race results of the seasons come from [F1DB](https://github.com/f1db/f1db), under CC BY 4.0.
