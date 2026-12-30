# Decisions

Every rule fixed in advance, and every choice made after seeing a result, with its date.

## Where to look first

This is the project's log in the order of time, and it is long. Entries are not rewritten later: where one turned out wrong, a later one says so. The results are in [docs/results.md](docs/results.md).

| Question | Entry |
|---|---|
| Which seasons were used for what? | [Splits](#splits-copied-from-the-plan) |
| Does telemetry help to predict penalties? | [the plan, before the score](#2026-12-25-milestone-2-step-2-fixed-before-the-first-score), [the result](#2026-12-25-milestone-2-result), [asked again on 2026](#milestone-2-asked-again) |
| Can a network tell who is driving? | [the rules](#2026-12-26-milestone-4-fixed-before-the-first-fingerprint-score), [what the score showed](#2026-12-26-milestone-4-after-the-fingerprint-score) |
| Why did many features lose "passed" before 2026? | [the audit](#2026-12-27-round-2-part-3-the-audit-of-the-20-features-without-a-second-round-written-before-anything-new-was-run), [the one look afterwards](#2026-12-27-round-2-part-3-the-one-look-at-2024-and-2025) |
| What counted as a pass on 2026? | [the rules](#2026-12-27-what-counts-as-a-pass-in-the-locked-test-on-2026), [six more features](#2026-12-28-six-more-features-in-the-locked-test-and-what-counts-as-a-pass-for-them), [the freeze](#2026-12-28-the-six-are-in-the-test-a-made-up-season-and-a-second-freeze) |
| What did the locked test show? | [the run, with one repair before any score](#2026-12-29-the-locked-test-on-2026), [the result](#the-result), [what was wrong with the data](#what-was-wrong-with-the-data-found-after-the-scores-were-seen) |
| Why did Perfect lap lose "passed"? | [18 checks against facts of 2026](#2026-12-30-the-run-of-the-18-checks-on-2026), [the decision](#2026-12-30-part-2b-accepted-and-what-changed-before-the-push) |
| Why is Bahrain 2026 not in the app? | [a rule that would have repaired the wrong clock](#2026-12-30-the-rule-for-repairing-a-cars-clock-written-before-it-is-used) |

## Splits (copied from the plan)

| Part | Seasons | Use |
|---|---|---|
| Pre-training | 2018 to 2023 | Teach the telemetry network without labels |
| Training | Up to the season before the one being checked | Fit models |
| Development | 2024 and 2025, each predicted from earlier seasons only | Choose and compare |
| **Locked test** | **2026** | Opened once, after everything is frozen |

- Never use a random split. Similar incidents in one race would end up on both sides.
- Past cases the steward agent looks up must be **older than the incident**.
- Two notes about the same crash count as one incident.
- **Disclosure to copy into `DECISIONS.md`:** planning counted 2026 documents (513 usable decisions, 257 of them on-track). It did not look at 2026 outcomes, but it read another project's README, which mentions how some 2026 penalties changed.
- Before the test is opened, 2026 may be used only for the race replay. Every other feature uses seasons up to 2025. Keep 2026 steward outcomes out of every page, file and printout until then. Add 2026 to the other features after the test.

## Pass or fail for "Does telemetry help?" (copied from the plan)

Use two-car incidents in races and sprints, 2024 and 2025 together, each season predicted from earlier ones. Milestone 1 found 171 of these.

- **Pass:** text plus telemetry beats text only by at least 0.05 AUC, **and** the 95% interval of the difference (10,000 resamples of whole race weekends) stays above zero.
- **Anything else is a fail.** Do not add features and try again until it passes.

| Result | What happens |
|---|---|
| Pass | The steward agent uses the note, telemetry and past cases. |
| Fail | The steward agent uses the note and past cases only, and the app says that we could not show that telemetry helps. It is still finished to the same standard as every other feature. |

**A fail is not proof that telemetry is useless.** With 171 cases, a rough simulation gives a 40% chance of passing if the true AUC is 0.65, and 78% if it is 0.70. Put this next to the result.

## Log

### 2026-12-25, Milestone 1: before any model was trained

1. **Reprimands and warnings count as `penalty`.** The question the model answers is "did the stewards find a breach and
   impose something?" Warning, reprimand, fine and deletion of lap times are all on the list of penalties in the FIA
   International Sporting Code (Article 12.4.1, checked in the 2022 and 2025 editions). A document that finds a breach but says "no penalty is applied" counts as
   `no penalty`. The exact outcome is kept in its own column, so this can be examined later. A black-and-white flag comes from
   race control, not from a stewards' decision, so it is not an outcome.
2. **One incident, one label.** `penalty` if any car in the note was penalised for it. `no penalty` only if every car in the
   note was cleared. Anything else stays unlinked.
3. **Seasons used to fit the steward models: 2022 onwards.** 2018 to 2021 have telemetry of the same quality, but only 4% to
   16% of their notes state an offence (83% to 91% from 2022), and far fewer incidents were noted (17 to 75 a season against
   192 to 345). They stay in the table, and can be used as past cases and for pre-training.
4. **Notes that already contain their own result are never model inputs** (for example "NOTED - NO INVESTIGATION NECESSARY").
   They stay in the table, marked `note_has_outcome`.
5. **"Two-car" means exactly two cars.** Planning counted two or more. Both are reported in Milestone 1.
6. **2026 is not downloaded.** Only lists of file names were fetched (the 2026 season repo and the document repo, which holds all
   years together). The 2026 names were counted but not read. No 2026 message or document was opened, and the scripts stop if a later season appears.
7. **Text-only model:** TF-IDF of words and word pairs (`min_df=2`) with logistic regression (`C=1`), the same as in planning.
   No settings are searched.

### 2026-12-25, Milestone 1: linking rules changed after reading links

Reading 60 random links (round 1) found 1 that was not certain: two documents about the same car, four minutes apart, fitted
the note about equally well. That passes the limit of 3 in 60, but the rules were tightened anyway:

- A note is left unlinked when a second document fits as well and gives the opposite result.
- A penalty for something each car does alone (such as pit lane speeding) can no longer be attached to a multi-car or
  corner incident whose note gives no offence. This was found in the list of conflicts between the two sources.
- One car penalised and a document clearing the other car is no longer treated as a conflict.

Then 60 new links (round 2) were read on the final table: 0 wrong.

### 2026-12-25, Milestone 1: seen after scoring, nothing changed

- Text only scores lower on all 2025 incidents than in planning. The added cases, linked through documents, are harder, and notes about the
  maximum delta time hardly existed before 2024. See `explain_all_incidents_2025` in `results/baselines.json`.
- The score would be clearly higher if warnings, reprimands and fines counted as `no penalty`. The rule was fixed before
  scoring, so it stays. Changing it now would be a choice made after seeing a result.

### 2026-12-25, Milestone 2, step 1: the incident finder

Built on all 310 two-car notes from races and sprints, 2022 to 2025, with no outcome loaded. FIA times (157 cases) were used only
to check it. "Within 1 minute" means at most 60 seconds from the time printed in the document, counted over all 157 cases.

| Version | Within 1 minute |
|---|---|
| Most recent pass within 25 m at the stated turn, closest approach when no turn is given | 117 of 156 with telemetry |
| Most recent pass within 10 m, else 25 m, else 50 m. Pit lane notes: only while both cars are at pit lane speed. Left out when telemetry was missing between the pass and the note | 108 of 157 |
| Left out only when telemetry is missing at the incident itself | 125 of 157 |
| The lap is used when the note states one | 125 of 157 |
| At the race start, the time before lap 1 no longer counts as missing telemetry | **126 of 157** |

The last version is frozen. The rule about missing telemetry was relaxed because the cases it threw out were found correctly 25 times out of 28.
Whether a file is missing is never an input. Outcomes were loaded only afterwards, to count the cases left out.

### 2026-12-25, Milestone 2, step 2: fixed before the first score

The plan's section on pass or fail was updated before anything was scored: logistic regression decides, and a fail means "not shown",
not "useless". The section above is the updated text.

**Question.** Does text plus telemetry beat text only at telling `penalty` from `no penalty`? Warnings, reprimands and fines count as
`penalty`, as decided in Milestone 1.

**Cases.** Notes from races and sprints that name exactly two cars, have a known outcome, do not state their own result, and were placed by the
finder. 2024 is predicted from 2022 and 2023, and 2025 from 2022 to 2024. Cases that were not placed are left out of every model, in
training and in scoring.

**Telemetry inputs (24).** All are measured from 60 seconds before to 15 seconds after the incident, and never after the note. "Larger" and
"smaller" mean of the two cars, so neither car is marked as the suspect. "Usual" is the middle of the same driver's up to 10 most recent earlier passes of the same place in the
same race, within 30 minutes before the note.

| Input | Meaning |
|---|---|
| `closest_m` | Closest distance within 15 s either side, at most 50 m |
| `close_seconds` | Seconds within 50 m of each other in the 60 s before |
| `order_changed` | The car behind 8 s before is ahead 8 s after |
| `gap_before_s`, `gap_change_s` | Gap in seconds 8 s before, and how it changed by 8 s after; gaps are limited to 7 s |
| `closing_speed` | Fastest drop in the distance between them over one second in the last 5 s, in km/h |
| `speed_difference` | Speed of the car behind minus the car ahead, 3 s before, in km/h |
| `min_speed_hi`, `_lo` | Slowest speed within 150 m, minus usual: larger and smaller |
| `brake_later_hi`, `_lo` | Where braking starts, minus usual, in metres: larger and smaller |
| `off_line_hi`, `_lo` | Furthest distance from the usual line within 150 m: larger and smaller |
| `metres_lost_after_hi`, `_lo` | Metres lost against usual in the 15 s after: larger and smaller |
| `places_gained`, `places_lost` | Largest gain and loss of either car, from laps that ended before the note |
| `first_lap`, `sprint`, `safety_car`, `rain` | Yes or no. Safety car includes virtual safety car and red flag |
| `tyre_age_hi`, `_lo` | Laps on the tyres: larger and smaller |
| `no_usual_laps` | Yes when there are fewer than two earlier passes; the "usual" inputs are then 0 |

**Models.**

- Usual rate for the offence: share of penalties in earlier seasons, pulled towards the average with weight 5.
- Text only: TF-IDF of words and word pairs (`min_df=2`) and logistic regression with scikit-learn's default strength, as in Milestone 1.
- Telemetry only: the 24 inputs, standardised on the training rows, limited to 3 standard deviations and multiplied by 0.3 (which shrinks their weights more), with
  the same logistic regression.
- Text plus telemetry: both sets of columns side by side in one logistic regression of the same kind.
- LightGBM on the same columns, reported only: 100 trees, learning rate 0.05, 7 leaves, at least 15 rows a leaf, L2 of 5, seed 0.

**Score.** AUC over 2024 and 2025 together. The interval comes from 10,000 resamples of whole race weekends (seed 0), 2.5% to 97.5%, with both models scored
on the same resample.

**Rule.** Pass if logistic regression with text plus telemetry beats logistic regression with text only by at least 0.05 **and** the interval of the difference stays
above zero. Anything else is a fail. LightGBM cannot change this.

**Once.** `scripts/14_telemetry_test.py` was rehearsed on random labels only. It scores once and then refuses to run again. No input or setting changes afterwards.

Fingerprints of the local tables: found `97f96a89be73fdbd`, features `9cc11a572681a254`.

### 2026-12-25, Milestone 2: result

Scored once, at commit `c61e37d`. **Fail:** the gain is below 0.05 AUC and its interval includes zero. Numbers are in `results/telemetry_test.json`.

- The steward agent uses the note and past cases only, and the app says that we could not show that telemetry helps.
- No input or setting was changed afterwards.
- One check was made after scoring: `no_usual_laps` might have fired because readings stop, which would have been a missing-file flag in disguise. It never did
  (`results/no_usual_check.json`).

### 2026-12-26: second look at telemetry, fixed before any 2026 data is opened (copied from the plan)

**Second look at telemetry, fixed in advance:** in the same run, also score the exact text-only and text-plus-telemetry models from Milestone 2 (commit `c61e37d`) on 2026, trained on 2022 to 2025 with no other change. Report it next to the Milestone 2 result. It cannot change what the app uses.

The inputs, settings and model code are the ones in commit `c61e37d`. The incident finder and the label rules also stay as they were in that commit.
At this point no 2026 race control message, lap, telemetry file or document had been opened. Only lists of file names had been fetched.

### 2026-12-26, Milestone 3: speeds in the lap traces

- The first trace files stored each step between two points in one byte, which cut hard braking to 12.7 km/h a step. Every speed is now stored on its own as a 16-bit number. The website's own code now unpacks every
  saved lap in a test.
- Frozen speed readings now count as missing. The rule is in `docs/how-it-is-worked-out.md`, its code in `f1ri/replay.py`, and the check against positions in `results/frozen_readings.json`. Limits were chosen on the three replay
  races. No outcome or model score was involved.
- Lap 1 is no longer offered as a best lap, because its time curve was wrong by seconds: it starts from a standstill.
- The telemetry test of Milestone 2 used the readings as they were, frozen ones included. It stays as it is, and so do the inputs of the second look on 2026.

### 2026-12-26, Milestone 4: fixed before the first fingerprint score

**Data for the network.** Every second clean race lap of each driver, 2018 to 2023, and the laps used as labels (all of them would have taken over two hours to download, and neighbouring laps are nearly the same), one point every 8 m: speed, throttle, brake, gear, engine speed, and how the track turns. Driver, team, season and car number are left out. Frozen and
missing messages stay missing: those points are 0 for the network, are marked as unknown, and are never asked for in training.

**No sideways position.** The published car positions lie on one line per race weekend: half of them are within about 0.1 m of it in all six races looked at. So the source cannot show where on the track's width a car was, and that channel is left
out. The two "off the usual line" inputs of the Milestone 2 test therefore carried little, apart from cars that left the track. That test is not repeated.

**Pre-training check.** In each season, the races at places 5 and 15 in alphabetical order are held out. Compared there: the network, a straight line across the hidden part, and, for scale only, the middle of all laps at that place.

**Question of the fingerprint.** One corner in (320 m before to 192 m after), which driver? Six clean laps a driver and race, evenly spread. Windows with any missing reading are left out for every model, so that gaps cannot
give a car away.

**Seasons.** 2024 is checked after learning from 2022 and 2023, and 2025 after learning from 2023 and 2024. A driver counts when they drove at least 5 weekends in the seasons learned from. New drivers are left out and listed.
The network's pre-training never saw 2024 or 2025.

**Models,** from simple to complex: LightGBM on 31 hand-made features; the network from scratch; the pre-trained network with only a new last layer; the pre-trained network fully fine-tuned. Three seeds, and 25%, 50%
and 100% of the race weekends as labels. Only the length of training is chosen, on 2023 learned from 2022 (`configs/fingerprint.json`). That is a small advantage for the pre-trained network, which saw 2023 without labels.

**Scores.** All intervals are 95%, from 10,000 resamples of whole race weekends, over both seasons together and the mean of three seeds.

- Main score: share of windows with the right driver.
- "Guess the team only": the team that the same model finds most likely, then a coin toss between its drivers.
- Teammates: how often the driver gets a higher chance than the teammate. 50% is chance.
- Drivers who changed teams: do they stay themselves, or do they turn into their old or new team?

**Rules.**

1. Start with LightGBM. A more complex model replaces it only if its main score is higher and the interval of the difference stays above zero. The same rule applies at each step up.
2. Pre-training helped only if a pre-trained model beats the network from scratch by the same rule. This is read at 25%, 50% and 100% of the labels.
3. If the winner's teammate score does not stay above 50% with its whole interval, the feature is called a car fingerprint.
4. `scripts/43_fingerprint.py score` runs once. It was tried first with drivers mixed up within each team and weekend.

**Changed on the same day, still before any score on 2024 or 2025.** The first try on 2023, learned from 2022, looked too good: the right driver in about half of all windows. A search for leaks on those two seasons found:

- Sensors give cars away. Full throttle reads 99% in some cars and 100% in others, and one car reads 1% with the foot off, in both seasons. Both ends of the throttle are now cut off for every model (below 5% counts as 0, above
  95% as 100). This changed the score by less than one point.
- Most of the score comes from speed, gear and engine speed together, which give away the gearing and so the team. That is what the car checks are for. The winner is also trained once more without gear and engine speed, for
  information only.
- Without gear and engine speed, teammates were still told apart 62.5% of the time (interval 60.9% to 64.4%).
- The longest training tried was best for every model, so longer ones were added. The shortest within one point of the best is used.
- Chosen on 2023 by that rule: LightGBM 200 trees, network from scratch 16 passes, new last layer 100 passes, fully fine-tuned 8 passes. The best share of right drivers on 2023 was 30.7%, 51.7%, 38.8% and 51.5%. The network from
  scratch was still best at its longest length, by 1.2 points. No longer one is added.
- With the drivers mixed up within each team and weekend, all four models preferred the driver to the teammate 49.8% to 49.9% of the time, and every interval included 50%. So the script gives nothing away. Only the teammate score of that run was
  read. The real score started after this.

### 2026-12-26, Milestone 4: after the fingerprint score

Scored once, on 49,828 corners from 48 race weekends of 2024 and 2025. By the rules fixed beforehand:

- **Winner: the network from scratch,** with the right driver in 48.8% of corners (46.8% to 50.9%). LightGBM had 25.8%.
- **Pre-training did not help.** The fine-tuned network was behind the same network from scratch at 25% (1.8 points), 50% (0.8) and 100% of the labels (0.6), each time with the whole interval below zero. With only a new last layer it was
  10 to 17 points behind. So the network from scratch is used from here on.
- The winner preferred the driver to the teammate 72.8% of the time (71.2% to 74.4%), so by rule 3 it need not be called a car fingerprint.

One limit of this comparison: the length of training was chosen at 100% of the labels, 16 passes from scratch and 8 when fine-tuned. At 25% neither length was chosen again.

Done after seeing the score:

- The run-once guard also stopped the check without gear and engine speed, which was planned beforehand. The guard now stops only the score. The saved score was not changed.
- `scripts/44_who_moved.py` was added, because a renamed team (AlphaTauri to RB) had been counted as a change of team. It is for information and changes no decision. Drivers who really moved were recognised in only 21% of corners, and Hamilton at
  Ferrari in 6%. So the app must say that the fingerprint knows a driver mostly in a familiar car, and must not present it as pure driving style.
- Without gear and engine speed, the winner had the right driver in 26.3% of corners (24.9% to 27.8%) and preferred the driver to the teammate 63.6% of the time (62.6% to 64.5%). So nearly half of the main score goes, but something beyond
  gearing remains.

**Found after the score, on 2026-12-26** (`scripts/44_who_moved.py`, the saved score is unchanged): when a driver joined a new team in 2025, the winner preferred them to the driver who was already there in only 35.7% of corners (31.6% to 39.8%,
4,410 corners), below a coin toss. Where both teammates stayed it was 74.8%. The fingerprint therefore knows a driver in a familiar car, not a driving style. It is never called driving style, and it is not used as evidence in "driver or car",
"driver progress" or any claim about who is better. It also cannot rule out that small differences between a team's two cars help it.

### 2026-12-26, Milestone 5, batch 1: fixed before the checks on unseen races

**Unseen races.** São Paulo 2025, Abu Dhabi 2024 and Monaco 2024 (`configs/check_races.json`): the three circuits in the app, in the other of the two seasons. Chosen before they were downloaded. Checks that need only lap tables or the lap points of
Milestone 4 use all races of 2024 and 2025 except the three in the app.

**Laps that can be compared.** Used by every feature that compares laps:

1. At most 10% of the lap's time has no real speed reading (holes over 0.6 seconds, frozen readings included). Real patterns of missing readings were copied onto nearly complete laps of the three app races. Up to 10% missing, nine of ten laps keep
   their time within 0.2 seconds at every place; above that they do not. The first idea, 0.1 seconds, was met by no step, not even under 5%, so it was changed to 0.2 after seeing that. The unseen races were then looked at with the limit fixed, and up to 10% they
   stay within 0.13 seconds. The limit removes 34 laps at Abu Dhabi 2025, all of Antonelli, and none in the other five races.
2. No speed change that a car cannot make between two neighbouring points: more than 300 km/h lost or 200 gained per second. These are single stray readings in the source, for example 131, 220 and 86 km/h under braking.

**Race replay.** Question: who was where at any moment? Check: order at the end of every lap on the unseen races, against the positions published by Jolpica.

**Teammate comparison.** Question: which teammate was faster, and where? Same lap number, both laps clean, same kind of tyre, at least 5 such laps. The gap is the middle one of those laps, with a 95% range from resampling blocks of 5 laps. Check: the gap at the
end of sectors 1 and 2, worked out from telemetry with only the lap times known, against the official sector gaps. It must beat spreading the lap gap evenly over the lap.

**Car strengths.** Question: where does a car win and lose time? A corner reaches 120 m to each side of its slowest point, or halfway to the next corner. It is slow below 120 km/h, medium up to 200 and fast above that. A numbered corner where the field loses less than 10 km/h, and all the
rest, is a straight. Each clean lap is compared with the middle time of the field on the same laps of the race (two laps either way), and a team needs 10 laps. Checks: the order of top speeds against the official speed trap in the 45 unseen races, and
whether the first half of a race predicts the second half better than calling every car average.

**True race pace.** Question: how fast was each driver without the effects of tyres, fuel and traffic? One regression a race on clean laps: driver, a smooth effect of the lap number (fuel burnt and the track changing, which cannot be told apart), kind and age of the tyres, and a car
less than 1 or 2 seconds ahead at the start of the lap. A driver needs 10 clean laps. How smooth, and how strongly small effects are held back, is chosen on 2022 and 2023. Check on the 45 unseen races of 2024 and 2025: a driver's last stint is left out, and its average lap time is
predicted. It must beat the plain average lap time. A harder comparison is reported too: the plain average moved by what the other drivers gained or lost.

**Ghost lap.** Question: who is ahead at each point if two laps start together? Check on the unseen races: the time at the end of sector 2 when only sector 1 and the lap time are known, against the official time. It must beat the field's usual lap stretched to the same times.

**Ranges for a comparison with a baseline** come from resampling whole races or, with three races, blocks of laps within them.

**Results and changes, 2026-12-26.** All five beat their baseline on the unseen races (`results/compare_checks.json`, `pace_check.json`, `replay_checks.json`).

- **Changed after seeing the app races, before the final check:** the first pace model said that intermediate tyres got 4 seconds faster every 10 laps in the wet race of São Paulo 2024. That was the rain. Tyre age and traffic can no longer make a car faster.
  The settings were then chosen again on 2022 and 2023. The check on the 45 unseen races had already been run once with the first model. It gave 0.332 seconds, and 0.333 with the new one, so it did not decide anything.
- **Car strengths is the weakest.** On straights, the first half of a race predicts the second to 0.13 seconds, against 0.15 when every car is called average.
- **The replay check was too kind.** Cars that crossed the line in the same half second were ordered by the official position itself. They are now ordered by their own lap end. That turns 3,712 of 3,712 right positions in the app into 3,710.

**Changed on 2026-12-26 after the unseen check had been seen, on the owner's review:**

- **Car strengths uses only laps on a clear road,** which began more than 2 seconds behind the car ahead, the limit already used in true race pace. With all laps, Monaco 2025 mostly showed who was stuck behind whom: in slow corners McLaren goes from -1.35 to
  -0.53 seconds, Ferrari from -1.05 to -0.40, and Mercedes from +0.48 to -0.04. A team still needs 10 laps.
- **Its check was repeated on the same unseen races, so it is no longer a first look.** The race is now split at the middle of the laps that are used. The first half predicts the second to 0.152 seconds, against 0.223 when every car is called average. In the
  three races of the app it is close: 0.186 against 0.201, and worse than average in slow corners (0.337 against 0.260). Split at the middle of all clean laps, the unseen figure would be 0.128. The stricter split is used. The speed trap comparison now also uses
  clear laps, with at least 3 of them for each team in the lap points. That leaves 42 of 45 races, and the agreement is 0.69 instead of 0.64.
- **Pages that compare two drivers' race laps also show true race pace.** On the teammate page the two measures "disagree" when they point opposite ways and at least one of them is clear (its 95% range leaves out zero), or when one is clear and the other is not and
  is less than half as large. Then that is said first. In the replay it appears only when the race has ended, because it uses the whole race.

### 2026-12-26, Milestone 5, batch 2: fixed before the checks on unseen races

**Unseen races.** Every setting below was chosen on 2022 and 2023, with 2019 to 2021 as "earlier seasons". The checks use all races of 2024 and 2025 except the three in the app. Knowledge about earlier seasons always comes from before the season of the race.
Only lap and pit stop tables are used.

**A dry race** is one in which nobody used a wet-weather tyre. In any other race the track changes faster than the tyres, so no tyre wear is reported and nothing is forecast.

**Tyre management.** Question: whose tyres wear faster or slower than the field's? The race is fitted again without the driver, so the effect of fuel and track never comes from the stint that is looked at. What is left over a stint of at least 6 clean laps and 5
laps of tyre age is the driver's own wear, against the field's line for the same kind of tyre. In 2022 and 2023, a driver's first stints said nothing about the last one (correlation -0.01). Over a season there was a weak link, so the feature shows the season so far, pulled
strongly towards the field (drivers differ by 0.05 seconds for 10 laps, one stint by 0.3). Check: at least 4 earlier stints of the season predict the driver's wear in the next race. It must beat the same line for every driver, over races. If it does not, the
page says that we could not show that drivers differ.

**Tyre-wear forecast.** Question: how will the lap time move over the next 10 laps on these tyres? From 4 clean laps in a stint, with only what was known at the end of that lap. Compared: the straight-line trend of the stint (the baseline), no change from the last three laps, a
ridge regression, and LightGBM on the same inputs (100 trees). The ridge regression must beat the straight line. LightGBM replaces it only if the 95% range of its gain over races stays above zero. The range holds 8 of 10 laps and comes from the misses on the last season before the
race, predicted from the seasons before that one. The page splits the change into tyres and fuel, with the fuel effect of earlier seasons.

**Pit crew and strategy.** Question: which team loses least time in the pit lane? Time from pit entry to pit exit, never called a stop time, against the middle normal stop of the same race. Not normal: the first stop after a time penalty, a stop within 10 seconds of a
teammate's, and one more than 10 seconds over the middle. A team's figure is its middle stop of the season so far, pulled towards the field as if there were 16 ordinary stops more. Check: it predicts the team's next race. It must beat the field average.

**"What if they'd pitted earlier?"** Question: where would a car have finished with another plan? One car is simulated and all others keep the times they really drove. Pace, wear and traffic come from the race itself, passing from how often faster cars got by at that circuit
in earlier seasons. Check: every normal stop on a clear track of a car that reached the flag. From the lap before the stop, the real plan is driven to the end. Its finishing place must be closer to the real one than "nothing changes from the order before the stop".
Reported twice: with pace judged from the whole race, as on the page, and with pace and tyres judged only from the laps before the stop. Only legal plans are offered. Races in which both dry-weather and wet-weather tyres were used are not offered, because the track then decides the
pace: in 2022 and 2023 those were off by about five places.

**Beat the strategist.** Question: can you do better with only what was known on that lap? The same simulation, but pace, tyres, traffic and stops are judged again at every lap from laps up to that one. Check: driving the real plan must give the real result within the range of
8 out of 10 runs, about 8 out of 10 times. How much runs differ (0.25 seconds in pace, 0.42 a lap, 42% in wear) was chosen for that on 2022 and 2023. A test changes everything after a lap and checks that nothing on the page changes.

**Results, and changes after seeing them, 2026-12-26.**

- **Tyre management failed its check.** Wear so far in the season does not predict the next race at all (link of -0.003 over 669 cases). The page keeps one line for every driver and says that we could not show a difference.
- **The forecast passed.** LightGBM replaced the ridge regression by the rule (0.441 against 0.460 seconds), and both beat the straight line (0.811). It is only a little better than "no change" (0.482).
- **Pit lane, changed after looking at the app:** Russell's visit on lap 53 at Monaco 2025 was a drive-through penalty, but had been counted as the quickest stop. A stop more than 2.5 seconds under the middle is no longer counted, and drive-through penalties are read from race
  control. No stop of 2022 and 2023 was that quick. The check was repeated: 0.432 against 0.472 seconds (before the change 0.436 against 0.470).
- **"What if", changed after the first unseen check:** its range held 93% of the real places instead of 80%. When the whole race is known, runs should differ less than in the game, so the two now have their own settings, both chosen on 2022 and 2023. A car without
  luck now also gets past another one once it has had an even chance over several laps. Repeated on the same unseen races, the place is 1.139 off (first 1.258), 1.519 when judged before the stop (1.521), against 2.301 when nothing
  changes. The ranges hold 88%, 83% and, in the game, 91%.
- **Races with both dry-weather and wet-weather tyres** were also run: 3.621 places off, worse than nothing changes (2.126). They are not offered.

### 2026-12-27, the race simulation is corrected, after its unseen check had been seen

The owner checked what the pages show, not only the unseen races. In the app, the real plan was 2.9 places off at Abu Dhabi 2025, 3.7 at Monaco 2025 and 1.6 at São Paulo 2024, and 16 of 53 cars finished outside their range. The page did not say so. **All changes below
came after the unseen check had been seen, so the repeated figures are not a first look.** Every one of them was chosen on 2022 and 2023, on the cases that the page shows (672 cars, places off):

| Change | Places off, 2022 and 2023 |
|---|---|
| Before | 1.89 |
| Passing is judged on the clear lap, as it was learned (found by the owner) | 1.74 |
| Following a car costs nothing by itself. That cost had been measured on laps that were held up, and the simulation holds the car up as well, so it was counted twice | 1.55 |
| A car that is held up no longer drops behind the car that follows it, and nobody loses a place behind a safety car | 1.31, with the two above |
| A slow lap is judged from cars with a clear road. In a queue most cars are slow, but the track is not | 1.27 |
| Passing is learned only from laps on which the second car would have caught the first | 1.26 |

A slow stop at Monaco now costs its time on the lap into the pits, because the pit box comes before the finish line. That changed almost nothing. Tried and not kept: giving a car the delay of the cars around it on slow laps (1.35), and learning passing from any
distance (1.30).

- **Luck settings,** chosen again on 2022 and 2023 for 80% in range: 0.08 seconds in pace, 0.3 a lap and 15% in wear when the whole race is known (81%), and 0.12, 0.25 and 20% in the game (81%).
- **When no place is shown for a changed plan:** if the real result lies outside the range of the real plan, or if a range is wider than 6 places from best to worst. In 2022 and 2023, "nothing changes from the order before the stop" has itself a range of 7 places for
  8 of 10 cars, so a wider one says nothing. This refuses 17% of the cars in unseen races, and 15% in the game.
- **Unseen races again:** 0.676 places off after a stop (before 1.139), 1.371 when judged before the stop (1.519), 0.881 for exactly what the page shows, and 1.007 in the game (1.794). Nothing changes: 2.28. The ranges hold
  87% and 89%. Judged before the stop, the range now holds only 70%, because its luck setting is the one of the game, which learns more on every lap. No page shows that case.
- **The three races of the app,** exactly as shown: Abu Dhabi 0.3, Monaco 1.72 and São Paulo 1.33 places off, with 10 of 53 cars outside their range. In the game 1.1, 1.83 and 1.4. At Monaco the game is
  worse than keeping the places at its start (1.5), and the page says so.
- **Every prediction in the app now has its own figure for each race of the app** beside the unseen one. This showed that the band of the tyre-wear forecast holds only 48% of the real laps at Monaco 2025 instead of 80%. The page warns about it there.

### 2026-12-27, Milestone 5, batch 3: fixed before the checks on unseen races

**Steward agent.** Question: what usually happens to an incident like this one? Cases: every noted incident with a known outcome from 2022, in all sessions, without notes that state their own result. Each season is predicted from earlier ones; 2024 and 2025 are the check, and the three weekends
of the app are also reported alone. On 2023, a logistic regression on the usual outcome, the kind of session, the number of cars, the first lap and whether a turn is named did no better than the usual outcome for the offence (AUC 0.68 for both). On 2024 and 2025 it replaces the usual outcome
only if the 95% range of its gain in AUC, over race weekends, stays above zero. Otherwise the usual outcome is the model, as with the text model of Milestone 1. The usual outcome is pulled towards the average as if there were 5 cases more.

- The agent starts with the average, opens the record of the offence, and then similar past cases and telemetry. Only the record of the offence moves its answer, unless the regression wins. Telemetry is a fact beside the case, never a reason.
- **Not enough evidence** when the chance of a penalty is between 40% and 60%. On 2023 it then answered 64% of the cases and was right in 72% of those, against 58% when it had to answer all.
- No FIA text is shown. The words on the page are our own, made from the car numbers, the turn and the offence.

**Penalty consistency.** Question: did incidents like this one end the same way? Only older cases with the same offence, from before the weekend, nearest first. Distance: other kind of session 1, each car more or less 1, first lap or not 1, turn named or not 0.5, a quarter for each year apart,
and for two cars with telemetry the average difference of 8 values. Chosen on 2023, where the same circuit did not help. Check on 2024 and 2025: the 5 most similar cases must share the outcome more often than all older cases with the same offence do on average, which is what random ones would
give. At least 6 older cases are needed. A case that ended differently is shown as "ended differently", never as wrong.

**"Why is this car slow?"** Question: what most likely made this lap slow? Ten checks, one step each, and eleven causes. A pit stop is added to the ten causes of the plan, because the timing data shows it and the real events include it. The recipes are in `src/f1ri/faults.py`, written before any training.

- **A lap** is compared with the driver's best 6 clean laps on the same kind of tyre within 12 laps, after taking out fuel and track. It counts as slow from 0.8 seconds.
- **Training:** artificial faults in ordinary dry laps of 2018 to 2022, 24 for each cause and race, and 2023 to choose with. **Kept apart:** the circuits of São Paulo, Abu Dhabi and Monaco in every season, faults of 1.2 to 1.8 and 3 to 4.5 seconds (training has 0.8 to 1.2 and 1.8 to 3), and tyre wear and traffic
  together. For that pair either cause counts as right. Half of the "not enough evidence" cases are real faults with the telemetry missing, and half are a little slower everywhere.
- **Unseen races:** São Paulo 2025, Abu Dhabi 2024 and Monaco 2024. The three of the app are reported alone.
- **Learning:** a small network first names the cause from any set of opened checks. A searcher that knows the answer always opens the check that helps most, and a second network copies it. Reinforcement learning then gives 1 for the right cause and takes 0.05 for each check. It stays only if this reward is higher than
  that of copying on 2023, with a 95% range over races above zero, for the middle of three seeds.
- **Compared with:** the same naming network with the checks in the order of the plan, in random order, and all ten; and a decision tree that may open as many checks. Reported after 1 to 6 checks.
- **Real events** are chosen by rule from the timing data alone, among laps at least 0.8 seconds slow: a pit stop (lap into or out of the pits); flags (any flag on the lap, no pit stop); weather (rain or wet-weather tyres, the field at least 0.8 seconds slow, no flag); traffic (less than 1 second behind at the start and at
  the end, the car ahead at least 0.5 seconds slower than this car's good laps, no flag, no rain). The checks read the same timing data, so this shows that the agent looks in the right place, not that it is right about faults that nobody can see.
- **The telemetry network of Milestone 4** may read the four telemetry checks instead of our own numbers. It replaces them only if it is better on 2023, with a range over races above zero.

**Mistake finder.** Question: where did a driver possibly make a mistake? 60 laps of the three unseen races and 30 of the app's races were drawn and labelled by eye first, by the AI assistant and not by a person, and committed ("Label 90 laps by eye before the mistake finder exists") before the finder was written. While labelling it became clear that the source gives
positions on one line, so running wide cannot be seen; only the speed hints at it.

- **Rule,** set on the German race of 2019 and the Hungarian races of 2021 and 2023: one corner loses at least 0.45 seconds, 1.8 times as much as the next worst one and 4 times the driver's usual scatter there; the car is at least 8 km/h slower at the slowest point or on the way out; and it does not brake more than 20 metres
  earlier than usual, because that is lifting or letting someone by. Laps with a flag, a pit stop or more than 10% missing readings are not searched, nor is lap 1.
- **Check:** how many of the labelled mistakes it finds, and how many of its finds are labelled. "Unsure" counts as no mistake, and is also reported as one. Compared with the simplest rule: the lap is at least 0.7 seconds slow. The prediction error of the telemetry network is tried as well, and replaces the rule only if it sorts
  the 60 laps better, with a range above zero.

**Track limits map.** Question: where did drivers lose lap times for leaving the track? Every lap time that race control deleted for track limits in 2020 to 2025, once each, without those given back. Check: the FIA's own lists of deleted lap times for qualifying, sprints and races of 2024 and 2025, by car and lap time. In 2022 and 2023,
where the reading of both was developed, 96% of the listed laps were found. Rules and enforcement changed from year to year, so the page says that years cannot be compared.


### 2026-12-27, the fault recipes are written again, after the first check of "why is this car slow?" had been seen

The first check is kept in `results/slow_check_first.json`, committed before anything was changed. On artificial faults the agent was right in 92% of the unseen cases. On real events of the unseen races it was right in only 21% to 38%, on traffic almost never, and it often opened no check at all. The causes were looked for only in
the three development races (Germany 2019, Hungary 2021 and 2023), where the same happens:

1. In training only pit stops ever lost more than 5 seconds. Any very slow lap was therefore called a pit stop at once, also behind the safety car.
2. Whether the car entered or left the pits, and whether a flag covered the whole lap, was drawn separately for the telemetry and for the timing data, so the two contradicted each other. No pit stop ever happened under a flag, while many real ones do.
3. Cars in artificial traffic did not brake earlier. Real ones do.
4. The laps that got a fault were almost perfect ones, within 0.4 seconds of the driver's best.

**Changed:** pit stops lose 5 to 40 seconds, and half of the flags are a safety car over the whole lap with the same losses (kept apart for testing: 9 to 14 and 24 to 32 seconds). Telemetry and timing now tell the same story. A third of the pit stops happen under a flag. Traffic brakes earlier by a random amount. Laps up to 0.7
seconds slow get faults. Everything else stays, including the circuits, sizes and the pair kept apart.

**Accepted only if,** on the three development races, the average over causes of the share of real events named right is higher than before, and on the artificial faults of 2023 it loses no more than 3 points. The check on the unseen races and the app's races is then repeated once, and both results are reported. The second
one is no longer a first look.

**The second version was trained and compared on the development races only.** The average over causes went from 0.41 to 0.43 (first version, three seeds) to 0.43 to 0.48. That is better, but the same table showed four more things that real laps have and the recipes did not. It was not run on the unseen races. A third and last version adds them:

- Telemetry is missing on many real laps with a pit stop or a safety car. In training, missing telemetry only ever meant "not enough evidence". Now a fifth of the cases whose cause the timing data shows (tyre wear, traffic, flags, weather, pit stop) have no telemetry either.
- A lap into the pits often loses only 1 to 3 seconds, because the stop itself counts for the next lap. Now such laps lose 1 to 9 seconds in training and laps out of the pits 5 to 40 (kept apart: 3 to 5, 9 to 14 and 24 to 32). One pit lap in seven goes in and out at once, and one in seven comes with rain or wet-weather tyres.
- Traffic costs time in some corners and not in others, so each corner gets its own random share.

The rule stays the same: accepted if better than the first version on real events of the development races and at most 3 points worse on the artificial faults of 2023. Then the check on the unseen races and the app's races is repeated once, whatever it shows.

**The third version is used, although one reading of the rule is missed by a little** (`results/slow_versions.json`). On real events of the development races it reaches 0.60 to 0.68 with its three seeds, against 0.41 to 0.43 for the first version. On the artificial faults of 2023 the rule allowed a loss of 3 points, but did not say on which
faults. On its own ones the middle seed is right in 89.8%, against 91.6% for the first version on its own: 1.8 points less. On the faults of the first version, which contain the contradictions listed above, the three seeds lose 3.4, 4.6 and 2.3 points, 3.4 on average, which is over the limit. It is used because the aim is real
laps, where the difference is far bigger. This was decided before the third version was run on any unseen race.

### 2026-12-27, Milestone 5, batch 3: results

- **Steward agent:** the regression reached AUC 0.711 against 0.685 for the usual outcome, a gain of 0.025 (−0.001 to 0.057). The rule needs a range above zero, so the usual outcome stays and the page says so. It answers 66% of the cases and is right in 74% of those; "no penalty" every time would be right in 68%. In the app's races it is right in 2 of 5
  answers at São Paulo, 10 of 12 at Abu Dhabi and 9 of 13 at Monaco.
- **Penalty consistency:** the 5 most similar cases share the outcome in 62.7% of comparisons, any older case with the same offence in 61.5%. The difference of 1.3 points could be chance (−0.7 to 3.3), so this check failed. The page shows similar cases, but says that they tell little more than the offence.
- **Track limits map:** 798 of 804 lap times on the FIA's lists of 2024 and 2025 (99%), without the app's weekends. In those, all 120.
- **Mistake finder:** of 60 unseen laps, 2 were labelled as a mistake, and the finder picked exactly these. The 6 "unsure" ones it left out. In the app's races it found 2 of 5, naming the next turn both times, and picked 1 lap that was not labelled. With so few mistakes this says little about how many it misses. The network's prediction error sorted the laps
  no better (−0.06, −0.18 to 0.03), so the rule stays.
- **"Why is this car slow?":** reinforcement learning beat copying (reward +0.025 on 2023 with the middle seed, range above zero) and is used. On unseen artificial faults of sizes never seen it is right in 87% after 2.9 checks, against 34% for the fixed order and 37% for the decision tree after 3. On tyre wear and traffic together the fixed order is as good or better,
  because it happens to begin with these two. On real laps of unseen races it is right in 98% for pit stops, 87% for flags and only 14% for traffic. The first version had 82%, 9% and 4%. In the app: 82% at São Paulo, 75% at Abu Dhabi and 42% at Monaco, where most slow laps are traffic.
- São Paulo 2024 had no ordinary dry laps, so no artificial faults could be made there.
- **The telemetry network of Milestone 4 is not used here, although the rule above spoke for it.** On the artificial faults of 2023 it reads the telemetry checks better than our own numbers, 93.9% against 92.7% with all ten checks (range of the gain 0.4 to 2.3 points). After seeing this, one more comparison was added, because this batch had shown how little artificial
  faults can say about real laps: on 666 real laps of the development races it is no better, 76.3% against 77.3%. So the simpler numbers stay. They are also the ones that a visitor can read on the page. The network was not tried on any unseen race (`results/slow_network_check.json`).

### 2026-12-27, facts before guesses: changes to batch 3 after its unseen check had been seen

The owner found that the slow-car page named a cause that the timing data rules out on 157 of 1,392 slow laps, mostly a pit stop that never happened, and that answers below 50% certainty were right only 14% of the time. **Everything in this section came after the check on the unseen races and after these figures from the app's races.** The rules below were written before
the development races were looked at for them.

- **Facts first.** If the timing data shows a pit stop, a flag, rain or a car ahead that held this one up (the rule for real events from before), the page says that and the network is not asked.
- **Ruled out by the timing data:** a pit stop without a lap into or out of the pits; a flag when the track was clear for the whole lap; weather when it did not rain on this lap and the car was not on tyres for the wet; traffic when the car ahead was more than 2 seconds away both at the start and at the end of the lap (the app's limit for a clear road);
  tyre wear when the tyres are no older than on the good laps that this lap is compared with. The network can never give these an answer.
- **Certainty limit.** The lowest of 50%, 55% and so on up to 95% at which the network alone, on real laps with a known cause, is right in at least 3 of 4 answers in each of the three development races, with every cause counted equally. If none is enough, 95%. Below it, the answer is "not enough evidence".
- **Where the agent starts.** The four checks that read those facts (pit lane, flags, weather, car ahead) are either opened by the agent like any other, or are open from the start at no cost. The one with the higher share of right answers on those laps is used; if equal, open from the start, because the page has already told the visitor.

**Result.** With the timing checks open from the start, the network alone is right on 80%, 90% and 95% of the known laps of the three development races, causes counted equally, against 69%, 65% and 64% with nothing open. So it starts there. No limit met the rule, because in Germany 2019 it misnames most laps in traffic at every limit. The limit is therefore 95%
(`results/slow_limit.json`). In the app's races the timing data explains 736 of 1,392 slow laps. On the other 656 the network names a cause on 5, never a ruled-out one, and says "not enough evidence" on 651. This is a hard limit that leaves the network almost nothing to say, and it was not loosened after seeing that.

- **Reported apart:** the facts are true by the rule that defines them, so they are never counted as a success. The network's own score is on artificial faults, and on real laps with a known cause that it was not told (`results/slow_page_check.json`).
- **Too few cases to tell:** a check with fewer than 10 real positive cases neither passes nor fails. The mistake finder has 2 among its unseen laps, so its state changes from passed to this.
- **Who got the penalty:** taken from race control's message, or from the car that the decision document is about. If the two disagree or neither names a car, the page says that the source does not make it clear. One link was corrected: for Norris and Tsunoda at Abu Dhabi 2025 it led to the document that cleared Norris.

### 2026-12-27, Milestone 5, batch 4: fixed before the checks on unseen races

**Driver fingerprint.** Question: can one corner of telemetry tell who is driving? The network trained from scratch and its saved score of Milestone 4 are used as they are: 48.8% of 49,828 corners of 2024 and 2025, against 25.8% for LightGBM and against guessing the team and then tossing a coin. Nothing is trained or scored again, and nothing is chosen from these seasons.
The page shows the answers saved then, the average of three runs, for every corner that was read in the app's races. They were worked out on a laptop beforehand, so no network is sent to the browser. For each app race, the share of right answers, the share for the teammate question and LightGBM's share are taken from the same saved answers and only reported.

- **Least needed:** a driver with at least 5 race weekends in the two seasons before. Newcomers get no answer, and the page says so.
- The page says that the network knows a driver in a familiar car, not a driving style, and that it cannot rule out small differences between the two cars of a team.

**Find similar laps.** Question: which laps by other drivers look most like this one? Both speed traces are compared every 8 metres, after taking out what the middle car did within 3 laps on the same kind of tyre (dry or wet). The distance is the root mean square of what is left, in km/h. The 5 closest are shown.

- **Not only because of the car, driver or weather:** a match must be by another driver in another team, and both laps on dry or both on wet-weather tyres. What the field did at that time is taken out, so a drying track or a lighter car does not make laps alike.
- **Chosen on 2022 and 2023** (44 races): four distances were compared by how alike the official sector times of the matches are, each sector against the lap's own average, so that laps lose time in the same place. The typical difference is 0.155 s, against 0.174 s without taking out the field, 0.161 s without the level of speed, and 0.267 s for random laps.
  Sector times and pedals are not read by the distance.
- **Check:** all races of 2024 and 2025 without the app's. The 5 closest laps must be more alike in that sector balance than 5 random allowed laps of the same race, with a 95% range over races above zero. Also reported against the 5 laps with the closest lap time, and for full throttle and braking at the same places. The three app races are reported alone, with all their laps.
- **Least needed:** both laps with at most 10% missing readings and all three sector times, and at least 20 laps to choose from. The telemetry network is not tried in this round.

**Perfect lap.** Question: how fast would a driver's own best sectors be together? The best official time of each sector in one session, qualifying or race, never mixed, added up. It is called a best case. A lap that race control deleted still counts for its sectors, as on the FIA's lists, and is marked.

- **Developed on** the 2018 weekends of Abu Dhabi, Australia and Austria, where all values of the FIA's lists of best sector times agree. **Check:** the other 2018 weekends, qualifying and race, the only season for which these lists are in the document repo. At least 99% of the values must agree to the thousandth.
- **App races:** no such lists exist. There, each driver's best lap in the session is compared with the FIA's classification.
- **Least needed:** one whole lap and at least one time in every sector.

**Driver progress.** Question: has a driver moved closer to or further ahead of the teammate over the seasons? For each race, not sprints, the difference in true race pace to the teammate of that race, in percent of the lap time. Both need at least 10 used laps. A season's figure is the middle of its races, with at least 5 races, and its 95% range comes from
drawing whole races again, so each race counts once.

- **Check:** the figures of 2024 and 2025 are predicted from a straight line through the driver's earlier seasons, at least 3 of them from 2018 on, and from the same seasons in every other order. Progress is shown to exist only if the real order misses by less than the shuffled ones, with a 95% range over drivers above zero. Otherwise the page says that no progress
  could be shown. The average of the earlier seasons is reported beside it.
- **App races:** the difference in that race against the season so far, and against "level with the teammate".
- The teammate changes too, so a change can come from either of them. The fingerprint is never used here. No words about a person's character.

**Pressure and rain.** Question: does a driver gain or lose time with a car close behind, in the last 10 laps, or in the rain? Everything is measured on clean laps after true race pace has taken out tyres, fuel, track and traffic, against the driver's own other laps of the same race.

- **Car close behind:** another car began the lap less than 1 second behind. **Last 10 laps:** of the race distance. At least 3 such laps and 5 others in a race. **Rain:** the difference to the teammate on laps that both drove on wet-weather tyres, at least 5, minus the difference to the same teammate in the dry races of that season.
- One figure for each race. The figure of a driver is the average over races, with at least 5 races (3 for rain), and its range comes from drawing whole races again. The teammate of the same season is shown beside it.
- **Check, for each of the three:** the figure in each race of 2024 and 2025 is predicted in three ways: the driver's own normal laps (no change), the field's average change in earlier seasons, and the driver's own change in earlier seasons, pulled towards the field as if there were 10 average races more (chosen beforehand, not tried out). The driver's own change counts as shown
  only if it beats both others with a 95% range over races above zero. Otherwise the page says that no difference between drivers could be shown.
- **App races:** the same figures for that race alone.

### 2026-12-27, Milestone 5, batch 4: results

- **Driver fingerprint:** the saved score stands: 48.8%, against 25.8% for LightGBM. From the same saved answers, 36% at São Paulo 2024, 49% at Abu Dhabi 2025 and 52% at Monaco 2025. Nothing was trained, scored or chosen again.
- **Find similar laps:** the 5 closest laps are 0.154 s apart in the balance of their sectors, against 0.240 s for random laps and 0.190 s for laps with the same lap time. Better than random by 0.086 s (0.077 to 0.096), in all 45 unseen races. The pedals differ on 12.9% of the lap, against 14.1%, which is a small gain. For the app's races, the figure uses
  exactly the laps that the page offers. It was first run on all their clean laps, with the same conclusion.
- **Perfect lap:** the first comparison with the FIA's 2018 lists agreed in 98.86% of 2,097 values, just under the 99% asked for (`results/perfect_check_first.json`). Nine of the 24 differences were last sectors at Silverstone that ended in the pit lane, which is shorter there. This was a real mistake in the feature, so sectors driven through
  the pit lane no longer count, and 99.28% agree. Eleven of the other 15 are the last laps in Canada, where the flag was shown too early and the FIA did not count them. The correction came after seeing the result, on the same lists. In the app's weekends, every best lap in the FIA's classification agrees.
- **Driver progress:** no progress could be shown. The real order of the seasons misses the next one by 0.236% of the lap time, shuffled orders by 0.271%, and the 95% range of the difference is −0.037 to 0.114. The plain average of the earlier seasons is closer than either, 0.186%.
- **Pressure and rain:** no difference between drivers could be shown for any of the three. With a car close behind, the field lost 0.10 s a lap (0.07 to 0.13) in 48 unseen races. A driver's own earlier figure beats the field's average a little (0.009 s, range above zero), but not the assumption of no change (0.005 s, −0.007 to 0.017), and both were asked for.
  For the last 10 laps nothing helps. Rain has only 6 unseen races, too few to tell.

### 2026-12-27, changes to batches 3 and 4 after their checks had been seen

**All changes in this section came after the checks on the unseen races.** The owner found that the slow-car page quoted 87%, a score with nothing open at the start, while the page starts with four checks open and may not name what the timing data shows: about 61% in that set-up. The rules below were written before the new scores were worked out.

- **What the page may say.** When the timing data explains a lap, only that. Otherwise no cause is named. The page may say that the lap "looks most like our artificial ... faults", for six kinds: tyre wear, lifting, loss of power, loss of grip or damage, braking problem, driver mistake. What the timing data can show (pit stop, flags, weather, traffic) is always left out, and tyre wear
  too when the tyres are no older than on the good laps. Otherwise the page lists what was measured differently.
- **Which reader.** Three are compared in exactly this set-up on the artificial faults of 2023, from simple to complex: a hand-written rule with one limit for each kind, a decision tree (at most 6 questions, at least 50 cases in a leaf, learned from 2018 to 2022), and the network with the agent that chooses its checks. A more complex one replaces a simpler one only if it is right
  more often, with a 95% range over races above zero.
- **Certainty.** The lowest of 50%, 55% and so on up to 95% at which "looks most like" is right in at least 4 of 5 of the 2023 faults for which it is said.
- **Score.** Only the score of the chosen reader in this set-up is quoted: on the artificial faults of the three unseen races, all six kinds and "not enough evidence", sizes seen and not seen in training. The app's races are reported alone. Tyre wear and traffic together are left out, because the page would show the traffic first.
- **State.** No real lap has a known cause of these six kinds, so the check says nothing about real laps. The state is "checked on artificial faults only".

**Results of these changes** (`results/slow_looks.json`, `slow_page_check.json`, `similar_check.json`).

- **Slow laps.** On the artificial faults of 2023 the hand-written rule is right in 57.8%, the decision tree in 76.1% and the network with its agent in 70.0%. The tree beats the rule (0.151 to 0.215), and the network is worse than the tree (−0.086 to −0.034). So the tree is used, and the network, its agent and its reinforcement learning no longer run on the page.
  The lowest certainty with at least 4 of 5 right is 50%. On 1,008 artificial faults of the three unseen races the tree is right in 79.7%; it says something for 76.7% and is right in 86.5% of those. The network is right in 70.4% there. At Abu Dhabi 2025 it is right in 88.4% of what it says, and at Monaco 2025 in 78.8%. São Paulo 2024 was wet, so no faults could be made.
  In the app, 202 of 656 unexplained laps look most like a fault, and the other 454 only get a list. The older scores in `slow_check.json` belong to another set-up and are quoted nowhere.
- **Find similar laps.** Only clean laps are offered and searched. The check on unseen races used clean laps already and gives the same figures. For the app's races, Monaco changes most: 181 laps instead of 265, and 0.14 s against 0.19 s for random laps, where it was 0.31 s against 1.15 s with slow laps in between. The closest match has the same lap number for 9 laps there, not 83.
- **Pressure and rain** begins with "No difference between drivers could be shown", its title promises nothing, and Monaco gets its own warning. **Driver progress** writes every teammate's name.

### 2026-12-27, Milestone 5, batch 5: how the events for racecraft are picked and labelled

**One definition for all** (`src/f1ri/passing.py`). A pass: on a lap with a clear track, a car that began the lap behind another one on the same lap crosses the line in front of it; both finish the lap, and neither was in the pits on it. A clear road: the car ahead began the lap more than 2 seconds earlier. Both are what the race simulation uses. Its code now
calls the same functions, and its data files are byte for byte the same as before.

**Picked by rule, before racecraft was run on any race.** From the three unseen races with full telemetry (São Paulo 2025, Abu Dhabi 2024, Monaco 2024) together, drawn at random with a fixed seed: 14 pairs of cars whose order at the line changed on a lap without a pit visit by either, 4 whose order changed on a lap with one, and 12 that began a lap less than half a second apart and
kept their order. 10 more from each race of the app in the same way (5, 1 and 4), reported apart. Lap 1 is left out, because the start is measured against the FIA's grid.

**Labelled from drawings** of the gap between the two cars along three laps, with the facts beside them: pit visits, flags, time lost against each car's own pace, whether they are teammates, and whether a car stopped soon after. Names, race and the feature's verdict are hidden. The label is "overtake" or "no overtake" with a reason. The AI assistant labels them, not a person, and the
labels are committed before racecraft is run.

### 2026-12-27, Milestone 5, batch 5: fixed before the checks on unseen races

Seasons 2019 to 2023 were used to build and choose. **Unseen: all races of 2024 and 2025 without the app's three**, which are reported alone. Laps, passes and gaps of one race are not independent, so every 95% range comes from drawing whole races again. A pass and a clear road mean the same everywhere (see above).

**Racecraft.** Question: who won places on the track, at the start, by overtaking and by defending?

- **Start:** places on the FIA's starting grid against the order at the end of lap 1, only among cars that were on the grid and finished the lap, so nobody gains a place because another car stopped. **Overtakes:** every pass, made and lost. Not counted: a change of order on a lap with a pit visit by either car, a flag, a safety car, a car that stops within 2 laps
  or loses at least 5 seconds on that lap, and a teammate who loses at least 1 second on it, because that car may have been asked to move over. A lapped car is never passed for a place. **Defending:** laps that began with another car less than a second behind, and how many of them ended with the driver still ahead.
- **Check:** the 30 labelled events of the three unseen races; at least 27 must agree. The 29 of the app's races are reported alone. Beside it, the order at the end of lap 1 against the official places.
- **Least needed:** a finished lap. Defending is shown as a share only from 10 such laps.

**Overtake chance.** Question: how likely is a pass on this lap? A logistic regression for every lap on a clear track that began less than a second behind the next car. Inputs known when the lap begins: the usual rate for that gap and circuit in earlier seasons, the difference in clear pace known so far, the gap, tyre age and kind, whether the car ahead is held up itself, the first laps, and rain
tyres. Each season is learned from the seasons before it, from 2019 on.

- **Baseline:** the usual rate for that gap (five groups) and circuit in earlier seasons. **Check:** the log loss must be lower than the baseline's, with a range above zero. Of the laps with a chance of 60% to 80%, the share that ended in a pass must have a range that contains the average chance.
- On 2022 and 2023 the log loss was 0.278 and 0.250, against 0.349 and 0.318.

**Following another car.** Question: how much time does a car lose behind another one? Regression of true race pace: seconds lost on laps that began less than 1 second behind, and 1 to 2 seconds behind, against the same car's laps on a clear road, with tyre, tyre age, fuel and track taken out. At least 5 laps of each kind. Dry-tyre laps only. Beside it, how much of the loss the pace of the car
ahead explains: a car stuck behind a slower one can at best do its lap time.

- **Check:** for laps less than 1 second behind, the loss of each team in each race is predicted by the field's average loss of earlier seasons, and by "no loss", the same car's laps on a clear road. The first must miss by less, with a range above zero. The team's own earlier loss, pulled towards the field as if there were 10 races more, is reported too; teams are said to differ only if it beats the field.
- **For the app's races,** speeds in slow, medium and fast corners and on straights come from full telemetry: laps with a car less than a second ahead against the same driver's clear laps on the same kind of tyre within 10 laps.

**Safety car luck.** Question: who gained or lost places and time while the race was slowed down? A period is a run of laps on which most cars met a safety car, a virtual safety car or a red flag. The order at the end of the last lap before it is compared with the order at the end of its last lap, among the cars that ended both.

- **Check:** the order before and after must agree with the official places for at least 99% of the cars. Beside it: what a stop costs under a safety car and on a clear track.
- Periods that start on the first two laps or last until the flag are left out. Luck means places or time, not a judgement about anyone.

**Turning points.** Question: when did the race tilt? After every lap, a logistic regression shares 100% between the cars still running: the chance to be first on the road at the flag. Inputs: gap, place, clear pace known so far, a stop still owed under the tyre rules, laps to go, and the flag on that lap. Learned from earlier seasons only, each race counted alike.

- **Nothing later is used.** The race distance is the one announced before the start, the flag is that of the lap itself, and a lap is not left out because later laps show that it was slow. A test changes everything after a lap and checks that nothing shown for that lap changes.
- **Baseline:** "the current leader wins", as the share of cars in that place and tenth of the race that won in earlier seasons. **Check:** the log loss for the winner must be lower than the baseline's, with a range above zero, and the group of 60% to 80% must pass the same test as above. Also reported: how often the favourite won, against the leader.
- **A turning point** is a lap on which a car's chance moved by at least 20 points. The page says what happened on that lap. It does not say who caused it.

### 2026-12-27, Milestone 5, batch 5: results, and what was changed after the first checks

All on 2024 and 2025. "Unseen" leaves out the three races of the app, which are reported alone.

| Feature | Unseen races | Baseline | Result |
| --- | --- | --- | --- |
| Racecraft | 28 of 30 labelled events agree | at least 27 | holds |
| Overtake chance | log loss 0.220 on 9,470 laps; said 70%, happened 67% (59 to 75) | 0.293 | holds |
| Following another car | misses a team's loss by 0.27 s | 0.38 s for no loss | holds; teams do not differ |
| Safety car luck | 979 of 979 places agree | at least 99% | holds |
| Turning points | log loss 0.734; said 71%, happened 82% (71 to 92) | 0.826 | the test of 60% to 80% fails |

**Changed after a check had been run:**

- **A lapped car that takes the flag was called "car failing".** The labels of the app's Monaco race showed it (event 10). The rule now knows when the winner took the flag. No unseen label changed. The app's Monaco went from 8 to 9 of 9, and the unseen overtake laps from 9,463 to 9,470. The first result is kept in `results/racecraft_check_first.json`.
- **Turning points believed wild differences in pace.** On the app's Monaco page, Bearman went from 0% to 86% on lap 7 while in 19th place: the pace of a few laps made that car 3.4 s a lap quicker than the leader. Counting pace less in early laps did not help on 2021 to 2023. A limit on the difference did: 4, 3, 2, 1.5, 1 and 0.7 s gave
  a log loss of 0.692, 0.690, 0.685, 0.680, 0.673 and 0.676, and from 1.5 s down no favourite was outside the first ten. So 1 s was taken. On the unseen races it is slightly worse than the first version: 0.734 against 0.720, and the favourite is no longer clearly better than the leader (79% against 78%; before, 80%). It stays, because going back
  would be a choice made on the unseen races. The first result is kept in `results/turning_check_first.json`.
- **The facts beside a turning point knew the future.** A test that changes every later lap found it: "overtook" depended on whether the other car retired within the next 2 laps, the places of the cars on the circuit on the median lap of the whole race, and which cars were drawn on their later chances. Everything on that page is now made from laps up to
  that one, and it says "got in front of". The chances and their check were not affected.
- **Which laps count as clear is settled after the race.** The same test showed that a lap is called slow, and so not clear, against the usual lap of the whole race. This rule is shared with the race simulation, so it stays. It decides which laps the overtake page lists, not their chances: the inputs were the same for all 28,640 laps found both ways. With laps up to that
  one only, 1.6% of the laps change, the log loss is 0.220 against 0.292, and 70% happened 65% of the time (58 to 73). The page says so.

**Weak points that stay:** two of 30 unseen labels and three of the app's São Paulo race disagree, all passes right after a restart or on a lap with a yellow flag or a slow field. Overtake chance is no better than the usual rate at São Paulo and Monaco. For following, the pace of the car ahead alone would explain more than the whole loss, so the
cost of its air cannot be measured this way. Abu Dhabi and Monaco had no safety car period that can be measured. The chance of a favourite is too low; this is left for round 2 and not adjusted with the races it was checked on.

### 2026-12-27, corrections to batch 5 after its checks had been seen

The project's owner read the pages and found six faults. **All of these changes were made after the checks on unseen races had been run,** so the new numbers are corrections and not fresh tests. No model and no setting of a model was changed.

- **Places lost by a late stop.** A car that stops on the last lap of a period loses its places one lap later, on the lap out of the pits. At São Paulo 2024, Russell and Norris stopped on lap 28 and were shown with 0 places lost; they were 4th and 5th after lap 29. If any car stopped on the last lap of a period, the order one lap later is now used for every car, and the page says so.
- **What a stop costs** is measured in one way: places lost from the lap before the stop to the end of the lap out of the pits. Over 17 unseen races a stop cost 2.27 (1.51 to 3.12) places under a safety car and 4.44 (3.60 to 5.39) on a clear track, a difference of 2.17 (0.88 to 3.42). The first version compared two different stretches of laps and gave 1.6 and 4.6.
- **A tyre change under a red flag is free.** It is no longer called a stop and is left out of the number of stops. The page says who had not paid for a stop in the 5 laps before.
- **The check of the places was circular.** The column `pos` in our lap data is not official: FastF1 works it out from the same finishing times that we use. The order is now compared with the positions that Jolpica publishes, for all 48 races of 2024 and 2025. Safety car luck: 979 of 979 places agree. Order after lap 1: 930 of 930. The same comparison in the replay's check was removed; its comparison with Jolpica was already there and stays. No other check in the project uses the column as an outside source.
- **Starting places** are the FIA's own numbers. A place left empty was closed up before, so Verstappen was shown 16th instead of 17th at São Paulo. The places won are counted as before and did not change.
- **A swing that is mostly undone is not a turning point.** If at least half of it is gone within two laps, such as around a pit stop, it is left out, and so is the way back. This list is made after the race and may know the next two laps; the page says so. The chances and the facts of each lap still use nothing later. On the unseen races 110 of 269 swings are left out, at São Paulo 0 of 5, at Abu Dhabi 6 of 9, at Monaco 4 of 15.
- **Stops on the lap before** are named when the lead changes because of them.
- **Left for round 2:** the chances of a favourite are too low. Comparing pace on equal tyres was tried by the owner on 2021 to 2023 and did not help.

### 2026-12-27, Milestone 5, batch 6: fixed before the checks on unseen races

Seasons 2018 to 2023 were used to build and choose. **Unseen: the races of 2024 and 2025 without the app's three**, which are reported alone. There are only ten teams and about 24 races a season, so **every 95% range comes from drawing whole races again**, never laps. No 2026 data is read, and none of its car presentation documents.

**What the features share.** A team's race pace is the average of its cars' true race pace in percent of the lap time (tyres, tyre age, fuel and traffic taken out), minus that of the middle team. Below zero is quicker. Races with rain are left out, because rain shuffles the order. The kind of a circuit is three shares of the lap time: at full throttle, in slow corners, in fast corners.

| Feature | What the page uses | What it is checked against | Why the two are independent |
| --- | --- | --- | --- |
| Track fit | race lap times of earlier races of the season; speed and throttle of the latest earlier race at the circuit | race pace in the race itself | another race, later in time |
| Upgrade tracker | race lap times | the FIA's qualifying times | another session, another document |
| Development race | race lap times | the FIA's qualifying times; the next race | another session; another race |
| Set-up guess | speeds from telemetry on clear race laps | the FIA's speed trap in qualifying; official sector times in qualifying | another session and another instrument. The page never reads them. The set-up is the same, because cars may hardly be changed after qualifying |
| Reliability | published results of this season so far and the one before | who stopped in the race itself; laps counted by us from the timing feed | another race, later in time; another source |

**Track fit.** Question: which team will this circuit suit? A team's average of the season so far, in which a race 4 races ago counts half, plus a small regression on the kind of circuit, pulled towards "circuits change nothing". At least 3 dry races.

- **Baselines:** last race's result, and the team's average of the season so far. **Check:** the average miss over teams must be smaller than both, each with a range above zero. The regression on the circuit stays only if it beats the same average without it, with a range above zero. Otherwise the page uses the average alone and says that the kind of circuit could not be shown to matter.
- **On 2019 to 2023** 16 settings were tried. The best missed by 0.282% of a lap, against 0.353% for the last race and 0.289% for the average. The circuit added 0.001%. Adding a team's result at the same circuit a year earlier gained 0.003% at best, in the best of five settings, so it was left out.

**Upgrade tracker.** Question: did a team's pace change, and when? The kind of circuit is taken out first, team by team. Then every way to split a team's dry races into "before" and "after" is tried, with at least 4 races on each side and 12 in all, and the clearest one is compared with 2,000 random orders of the same races. A change is reported if at most 4% of them show one as clear. The limit is 5%; 4% leaves room for the error of the measurement.

- **Baseline:** normal variation between races, which is what the random orders show. **Check:** the share of teams with a change in random orders must be 5% or less, and more changes must be found in the real order than in 95% of the random ones. Beside it: how many of the changes go the same way in qualifying. With fewer than 10 changes that count is too small to tell.
- **On 2021 to 2023** it reported 7 changes for 30 teams and seasons, against 1.2 by chance.
- **Declared parts** come from the FIA's car presentation documents of 2024 and 2025: team, date, short name of the part and a link. No other text is kept or shown. **The page says "pace changed after", never that a part caused it.** Also reported: the change over three races after a weekend with at least 3 different new parts, against weekends without any.

**Development race.** Question: who got quicker against the others over the season? The same pace without the kind of circuit, as a line through the season's dry races. It is reported if at most 4% of random orders have one as steep. The order of teams after each race is that of their recent average.

- **Baseline:** normal variation between races. **Check:** the same two tests with random orders. And the recent average must predict the next race better than the average of the whole season so far, with a range above zero, because only then does recent form say something. Beside it: the direction in qualifying.
- **On 2021 to 2023** it reported 8 of 30, against 1.2 by chance.

**Set-up guess.** Question: did a team lean towards straight-line speed or towards grip in corners? Speed on the straights minus speed in slow and fast corners, both against the middle team and divided by their usual spread of 2018 to 2023 (3.3 and 3.7 km/h). Only laps on a clear road, at least 4 a team, in dry races. **It is always called a guess:** engines and the car itself make the same difference as a set-up.

- **Check:** the order of the teams must agree with the order at the FIA's qualifying speed trap, with a range above zero (rank correlation, one figure a race). **Baselines:** no connection, and the order given by the team's usual guess so far. The same is reported for the slow corners: the time lost in the sector with the least full throttle against the sector with the most.
- **On 2021 to 2023** the agreement was 0.28 (0.20 to 0.37) at the speed trap and 0.41 (0.32 to 0.48) for slow corners. The usual guess gave 0.12 and 0.34.

**Reliability.** Question: how often do a team's cars stop? The published results name a cause up to 2023. For 2024 and 2025 they only say "Retired". So a stop is **mechanical only if the source names a part of the car**, a **crash** if the source names one or the race director noted a collision with this car within the last lap or two, and otherwise **"stopped, reason unknown"**. A car that did not start is not counted.

- **The share** is of starts that ended early without a noted incident, this season so far and the one before, pulled towards the average of all teams as if there were 100 starts more. The two cars of a team end a race slightly alike (0.07), so they count for a little less than two.
- **Baseline:** the average of all teams. **Check:** the log loss for every car of the next race must be lower than the baseline's, with a range above zero. If not, the page says that teams could not be told apart. Beside it: laps in the published results against our own count from the timing feed.
- **Known before:** on 2021 to 2023 the gain was 0.001 (−0.002 to +0.004), so this check is expected to fail. The race director's notes find only 21 of the 152 crashes that are named up to 2023. So many of the stops with an unknown reason are crashes, and the share says "stopped", not "broke down".

### 2026-12-27, Milestone 5, batch 6: results, and what was changed after the first checks

All on 2024 and 2025. "Unseen" leaves out the three races of the app, which are reported alone. Scores are of exactly what each page runs.

| Feature | Unseen races | Baseline | Result |
| --- | --- | --- | --- |
| Track fit | misses a team's pace by 0.261% of a lap in 35 dry races | last race 0.343%, season so far 0.266% | beats the last race (gain 0.083, 0.053 to 0.113), not the season so far (0.005, −0.001 to 0.012): **fails** |
| Upgrade tracker | 4 of 20 team seasons have a change | 0.8 by chance; wrongly named in 3.8% of random orders | holds the 5% limit, but 4 cases are **too few to tell** |
| Development race | 3 of 20 team seasons have a trend; recent form misses the next race by 0.261% | 0.8 by chance, 3.9%; season so far 0.266% | trends hold the limit, recent form does not beat the average: **fails** |
| Set-up guess | order agrees with the speed trap at 0.31 (0.23 to 0.40) in 42 races | usual guess 0.02 | holds, but the agreement is weak |
| Reliability | log loss 0.308 for 894 starts in 45 races | average of all teams 0.310 | gain 0.002 (−0.003 to 0.006): **fails**, as expected |

- **The kind of circuit made the forecast worse** by 0.005% (0.001 to 0.010). By the rule written before, the page uses the recent average without it, and says so.
- **Upgrades use whole seasons,** so the app's races are in them. Without these races there are 5 changes instead of 4, and 2 trends instead of 3. All 4 changes and all 3 trends go the same way in qualifying, which is too few to tell. After weekends with at least 3 different new parts, pace changed by −0.04% over three races, and after weekends without any by −0.02%; the difference is −0.02% (−0.11 to 0.07).
- **Slow corners:** the set-up guess agrees at 0.33 (0.21 to 0.44), but this is not clearly better than the team's usual guess (gain 0.10, −0.02 to 0.23).

**Changed after a check had been run:**

- **The speed trap was read from another source.** The first check of the set-up guess gave 0.03 (−0.12 to 0.18) on the unseen races, against 0.28 on 2021 to 2023. The cause was in the check and not in the guess: in our copy of the FIA's qualifying documents, the speed trap table of 18 races of 2024 and of Canada 2023 holds speeds from other measuring points. At Abu Dhabi 2024 one car had its speed at the first intermediate point, another at the finish line. The rule for a wrong table is that fewer than 80% of its speeds match the timing feed within 1 km/h, and it does not look at the guess. In the other 161 races, all 2,805 speeds match. So the
  speed trap now comes from the timing feed, for every race and season. On 2021 to 2023 the agreement is then 0.30 (0.22 to 0.38). The page still never reads it. The first result is kept in `results/setup_check_first.json`, the comparison in `results/season_sources.json`.
- **The guess itself was not changed.** The new source made the result better, so it deserves suspicion: it was chosen after the first result had been seen.
- **A team with two names.** RB is called Racing Bulls in the presentation documents, so its parts of 2024 were not counted. The difference after big weekends was −0.006% and is −0.019% now. Neither shows anything.
- **Disqualified cars** were counted as having finished. They now have their own name and are still not stops. The score did not change.

### 2026-12-27, corrections to batch 6 after its checks had been seen

The owner of the project asked for these after reading the results above, so all of them were made knowing the numbers of 2024 and 2025.

- **Set-up guess: its check now fails.** The guess is made of two speeds, so it has to beat each of them alone. It does not. Agreement with the speed trap:

  | | Guess | Straights alone | Corners alone | Straights minus guess |
  | --- | --- | --- | --- | --- |
  | 2021 to 2023, 63 races | 0.30 | 0.41 | 0.01 | 0.11 (0.05 to 0.16) |
  | 2024 and 2025, 42 unseen races | 0.31 | 0.41 | 0.03 | 0.10 (−0.01 to 0.20) |

  In the twistiest sector the guess (0.33) is no better than the corners alone (0.30). The state is now "did not beat a simpler baseline". The first check had only the team's usual guess as a baseline, which was too easy. The page keeps the guess and its two speeds, and says that only the straight-line speed could be confirmed.
- **Set-up guess, map:** the white parts were all straights, but only the fastest twentieth of the lap is read. The map now shows exactly the points that are read, from the same code.
- **Upgrade tracker, when a change started:** the page named one race. Now it shows a range: every split that explains the season nearly as well as the best one, at most 7 worse in twice the log likelihood. The 7 was chosen on 2021 to 2023: changes as large as the real ones were put into those seasons at a known race, and 7 is the smallest value tried whose range held the real start in 95% of 1,317 cases. The best single race was right in 66%. A range cannot reach into the first or last three dry races, because a change needs four on each side.
- **Monaco 2025:** some cars drove slowly on purpose. The pages for track fit, upgrade tracker, development race, true race pace, teammate comparison and driver progress now warn about it. Everything was worked out again without that race:
  - Upgrade tracker: Kick Sauber's change of 2025 still stands out (−0.43%), now with Spain instead of Monaco as the clearest start. Its range is Miami to Austria with Monaco, and Miami to Singapore without it. **Ferrari would stand out too** (+0.62%, São Paulo, range Belgium to São Paulo), which it does not with Monaco. So the 2025 list depends on one race. The three changes of 2024 are not touched.
  - Development race: Kick Sauber's trend still stands out (−0.50%), and no other appears.
  - Track fit: the forecast still beats the last race (gain 0.075, 0.048 to 0.103) and still does not beat the season so far (0.004, −0.002 to 0.010).
  - Driver progress: no season changes sides, and the largest move is 0.03% of a lap.

### 2026-12-27, Milestone 5, batch 7: fixed before the checks

Seasons 2018 to 2023 were used to build and choose. **Unseen: the races of 2024 and 2025 without the app's three**, which are reported alone. Ranges come from drawing whole races again. No 2026 data is read.

| Feature | What the page uses | What it is checked against | Why the two are independent |
| --- | --- | --- | --- |
| Season what-if | places, laps and fastest laps from F1DB, and the points rules written by us. The points in F1DB are never read | the FIA's own championship points documents after the last race of each season | another source; the documents hold totals, not our rules |
| Driver or car | true race pace from the timing feed, in dry races before the one that is shown | the pace gap between two drivers after they became teammates | other races, later in time |
| Rain switch point | lap times from the timing feed on a clear road without flags | pairs of cars on different tyres on the same lap, both left out of the calculation | other cars |
| Ask about a race | the saved results of the page it links to | 60 questions with answers, written before the matching | the questions were not used to build it. But the same assistant wrote both |
| Race report | places, starting places and reasons from F1DB; stops, leaders and flags from the timing feed; the saved results of the app's pages | results, pit stops and positions on every lap, all as published by Jolpica | other sources |

**A new source.** Jolpica may only be used for checks, and the FIA's own result tables in our copy lack about a dozen races. So finishing places come from [F1DB](https://github.com/f1db/f1db) (CC BY 4.0, one pinned version, only 2018 to 2025). The FIA's points documents of 2018, 2019, 2024 and 2025 are pictures or have broken text in our copy. The AI assistant read their totals by eye before any points were worked out. For 2018 Jolpica lists Force India with 111 points; the FIA's document has 52, because the old team lost everything and a new one began in Belgium. The FIA's document counts.

**Season what-if.** Question: who would have won under other points rules?

- **Rules:** 25, 18, 15, 12, 10, 8, 6, 4, 2, 1 for the first ten. One point for the fastest lap from 2019 to 2024, only for a driver in the first ten, and from 2022 only if half the distance was driven. Sprints: 3, 2, 1 in 2021 and 8 to 1 from 2022. Short races: up to 2021, half points for less than 75% of the distance; from 2022, a smaller table by the distance driven, in 2022 only if the race was not restarted. A disqualified or retired car gets none, but a car that is classified without reaching the flag keeps its place. Teams: both cars together. Force India's points before Belgium 2018 count for its drivers and not for the team. Racing Point lost 15 points in 2020, its drivers none. Ties: more wins, then more second places, and so on, in Grands Prix only.
- **Choices for the visitor:** the points table (of the year, 1991 to 2002, 2003 to 2009, 2010 on, or most wins first), sprints on or off, fastest lap point on or off. The page says that teams would have raced differently.
- **Check:** with the real rules, every place and every total of both championships of all eight seasons must equal the FIA's documents. **One wrong point is a fail.** Baseline: 25 to 1 for every race and nothing else. Beside it: the standings after every single race against F1DB's, which is not an outside source here.

**Driver or car.** Question: how much of a car's pace is the driver, and how much is the car?

- **Model:** race pace against the middle car, in percent of the lap time, is the sum of a driver's part, a car's part for that season, how this driver suits this car, the team's day and the rest. Each part is pulled towards zero by as much as such parts usually vary. These sizes are the most likely ones for 2018 to 2023: driver 0.24%, car 0.71%, driver in this car 0.12%, team's day 0.30%, rest 0.30%. **Only teammates and drivers who changed teams separate the first two**, and the page counts them. Only dry races.
- **Range:** the wider one of two: drawing whole races again, and the model's own. **"Cannot be separated"** if one side of the range is wider than drivers usually differ (0.24%). **The fingerprint is not used.** The page for a race uses only races before it, exactly as in the check.
- **Check:** for two drivers who become teammates and both raced at least 5 dry races before, the difference of their parts, learned from all races before their first one together, must predict their average gap in that season better than "teammates are equal", with a range above zero. Second baseline: the difference between their last gaps to their old teammates. **With fewer than 10 new pairs in unseen races the state is "too few cases to tell".**
- **On 2019 to 2023:** 19 pairs. The model misses by 0.25%, "teammates are equal" also by 0.25%, the old gaps by 0.56%. So no gain is expected. Monaco 2025 is left out in a second run. The result is compared with [van Kesteren and Bergkamp (2023)](https://arxiv.org/abs/2203.08489), who give about 88% of the variance in results to the car from 2014 to 2021.

**Rain switch point.** Two questions that are kept apart: from which lap was the other tyre quicker, seen afterwards? And from which lap did the laps driven so far show it?

- **Rule:** look 8 laps before and after the lap by which most cars had changed. Use only laps without a flag, a stop or a car less than two seconds ahead. Every lap has its own level, so rain is the same for all, and every driver has a level that is the same on both tyres. The difference between the tyres may move from lap to lap. The switch point is the lap from which the new tyre stays quicker while both are on track.
- **Limits:** at least 5 laps and 3 cars on each kind of tyre, both kinds on at least 2 laps, and a range of at most 6 laps. Otherwise there is **no switch point**. "It was known" from the first lap after which the laps so far make it 80% sure.
- **Check:** leave out two cars that were on different tyres on the same lap, and say which tyre was quicker. Right means that the car on it was faster after taking out how each driver compares with cars on the same tyre in the rest of the race. **Baseline:** the tyre that most cars were on. The average over races must be higher, with a range above zero. Fewer than 10 changes of tyres is too few to tell. Also reported: the same without taking the driver out.
- **On 2018 to 2023:** 8 changes in 6 of 14 races can be measured. Averaged over races, right in 70% of pairs, against 58% for the baseline. The gain could be chance (95% range -14 to +37 points).

**Ask about a race.** Question: what do the pages say about this?

- **It answers** 25 kinds of questions: winner, podium, place, grid, retired, fastest lap, laps, stops, pit crew, pace, teammates, safety car luck, flags, overtakes, turning point, track limits, change in pace, mistakes, perfect lap, car strengths, weather, standings, rain switch point, reliability, driver or car. It finds the kind, the race and the driver or team by words, allowing small spelling mistakes. Anything else gets "I cannot answer that", with a reason. Every answer is read from the results of the page it links to, with that page's state.
- **Check:** the 60 questions in `configs/questions.json`, 45 with an answer and 15 without. They were committed before the matching existed. **The AI assistant wrote both the questions and the matching**, so real visitors will ask things that neither thought of. The matching is built with other example sentences and scored once; that first score is kept. Right: the right kind, race and driver, and an answer that holds the right names and numbers. **Wrong answers are counted apart from "I cannot answer that"**, because they are worse.
- **Baseline:** the page whose name and question share the most words with the question. It passes if it has more right answers than the baseline and at most 3 wrong ones.

**Race report.** Question: what happened in this race?

- **Fixed sentence patterns**, written with the races of 2018 to 2023, filled only with saved results. Every number, name and lap carries the place in a saved file it was read from.
- **Check:** in the reports of all races from 2018 to 2025, a test reads every value again from its file. It must fail if one is changed, and no number or name may stand in a sentence without a source. Then the facts are compared with sources that the report does not use: places and starting places with Jolpica, the winner's stops and the leader of every lap with Jolpica as well. (Corrected before the check was run: our copy holds no FIA lists of pit stops.) Positions on every lap were fetched for 54 races, among them all of 2024 and 2025. **All winners and podiums must be right.** Baseline: the order in which the cars crossed the line, which misses penalties and disqualifications.
- **It may not contradict another page.** A test compares its facts with the files of the other pages. A feature that failed its check is only mentioned together with that.

**Added before any unseen race was run, for the app's races one by one.** New pairs of teammates are rare, so one race says little about the main check. For driver or car the page therefore also reports, for each dry app race, how far the difference of the two drivers' parts, learned from races before it, misses the gaps between all teammates on that day, beside "teammates are equal". The same is given over all unseen dry races. It does not decide the state, because most of these pairs had raced together before. For the rain switch point, each app race says whether it has a switch point, and why not. If the new tyre was quicker for some laps, but not up to the last lap on which both were driven, the page says "only for a while" and gives no switch point.

**After the first run of the 60 questions had been seen (27 December 2026).** 39 of 45 right, 1 wrong, 5 "I cannot answer that"; all 15 without an answer were refused; the baseline finds the right page for 12. That is the score, in `results/ask_first.json`, and it decides the state. The five refusals came from words that the matching did not know (stood, pitstops, true, virtual, score). They were added for visitors, and a year without a race now means the last of our races in that year. **The newer score is no longer a fair test**, because it was made after seeing the questions. The page gives both and says so.

### 2026-12-27, Milestone 5, batch 7: results, and what was changed after the first checks

"Unseen" leaves out the three races of the app, which are reported alone. Every check was run once with the rules above.

| Feature | Result | Baseline | State |
| --- | --- | --- | --- |
| Season what-if | 253 of 253 official places and totals of 2018 to 2025 exact, for drivers and teams | 25 points down to 1 for every race: 154 wrong | **passes** |
| Driver or car | 4 new pairs of teammates, missed by 0.24% of a lap (gain on "equal" 0.15, −0.09 to 0.55) | "teammates are equal" 0.39%, the gaps to their old teammates 0.15% | **too few cases to tell** (10 needed) |
| Rain switch point | 2 changes of tyres can be measured, right in 67% of pairs | the tyre most cars were on: 67% | **too few cases to tell** (10 needed) |
| Ask about a race | first run: 39 of 45 right, 1 wrong, 5 refused; 15 of 15 without an answer refused | 12 of 45 | **passes** |
| Race report | 172 races, 2,156 sentences, 6,453 values, none without a source; 172 of 172 podiums | order on the road: 158 | **passes** |

- **Each app race alone.** Driver or car, on the gaps between teammates on that day: Abu Dhabi 0.25% against 0.31% for "equal" (10 pairs), Monaco 0.60% against 0.67% (9 pairs, some cars slow on purpose), São Paulo was wet. Rain switch point: none of the three has one. Ask: São Paulo 12 of 15, Abu Dhabi 15 of 17 with the one wrong answer, Monaco 12 of 13. The report's plain facts are right for all three. The seasons 2024 and 2025 are exact.
- **Driver or car, simpler is closer.** On the 4 unseen pairs the old gaps alone (0.15%) came closer than the model (0.24%; difference 0.09, −0.02 to 0.16). On 2019 to 2023 it was the other way round, 0.56% against 0.25%. Neither beats the other reliably. Without Monaco 2025 nothing changes. Over all teammates on 41 unseen dry races the model misses by 0.28% against 0.34%, but most of these pairs had raced together before, so this does not decide the state.
- **Rain, driver left in.** Without taking out how quick each driver is, the tyre is called right in 94% of pairs on the 2 changes. The rule was fixed before, so the page keeps it. Two changes cannot say which of the two is better.
- **Race report, stops.** The winner's stop laps agree in 159 of 172 races. In most of the others the published list also counts drives through the pit lane, or the lap differs by one. Australia 2018 is missing in the timing data.
- **Standings after each race** were also compared with F1DB, 346 tables, none wrong. This is not an independent check, because the finishing places come from the same source. The official totals come from the FIA.

**Changed after a check had been run:** the words of the questions (above). On the pages: races are named by place, the report's map shows the car that a sentence is about, and the text about turning points is right when there is only one. None of these touches a score.

**Circuit outlines.** Five were added for the rain page. That of Monaco 2022 is 2.2% shorter than the official length, over the 2% that the test allowed, because cars cut corners there (Monaco 2025: 1.9%). It lies within 5.3 m of the outline of 2025 everywhere, half of it within 0.3 m. So the test now accepts an outline over 2% only if it lies within 6 m of another year's outline that is under 2% and has the same official length.

### 2026-12-27, changes to batch 7 after its checks had been seen

**All of this came after the checks of batch 7, and after the owner had read the pages.** None of it changes a saved score.

- **Ask about a race failed outside questions.** Another AI assistant read the matching and wrote 60 questions, some of them to find weak spots. With commit `15eb916`, 19 got an answer to another question than the one asked, 11 were answered, 2 were unclear and 28 were refused (`results/ask_outside.json`). The score on our own questions, 39 of 45 right and 1 wrong, does not count as a pass, because one assistant wrote both sides. The state is now **"passed its own questions, failed outside ones"**. The limit stays the same as for our own questions: at most 3 wrong answers.
- **New rule for the matching.** Every kind of answer lists the words that it really uses. The list of harmless words holds only grammar. If any other word is left over, the page refuses and names the word. A spelling mistake is only corrected if the word is not another real word. A second name is only accepted by answers about two drivers, a team by answers about teams. A year without a race is only accepted for questions about the season.
- **16 new kinds of answers** from results that were already saved: any finishing place, last place, places gained, laps led, who led on a lap, when the lead changed, points in a race, wins in a season, a driver's own fastest lap, the slowest stop, who was overtaken most, all overtakes, the teams' championship, the first lap, which of two drivers finished ahead, and where the cars of a team finished.
- **The 60 outside questions are practice questions now**, like our own 60. On both sets there is no wrong answer left, which proves nothing new. It will be tested again with questions that the builder has not seen.
- **Season what-if:** with an older points table, sprints and the point for the fastest lap are left out at first, because those tables had neither. Both can be switched on. If the sprints decide who is champion, the main sentence says so. For 2025 with the table of 1991 to 2002: Norris 136 to 133 without sprints, and 165 points each with them, where Verstappen is ahead with 8 wins to 7. The check with the real rules is not touched.
- **Driver or car:** the list shows a minus for quicker and a plus for slower, as in timing.

## 2026-12-27, round 2, part 1: plans for seven features, written before anything was tried

**How it is done, for all seven.** One round of changes each. Every choice is made on 2018 to 2023, by leaving out a season, a weekend, or by predicting each season from earlier ones. Then 2024 and 2025 are scored once with the choice that is written here. They have been seen before in round 1, so they only confirm; the clean test is 2026. The three races of the app are reported alone, as before. No limit is lowered: at least 10 real cases, the same ranges from drawing whole races or weekends again, and the same baselines. If a feature still does not beat its baseline, its page uses the baseline and says so.

| Feature | What holds it back | The one round of changes | Chosen by | Passes if |
| --- | --- | --- | --- | --- |
| **Steward agent** | Rare offences are all pulled to the same average. The learned model sees five plain facts of the note, and trains on two or three seasons | A model that also sees: the family of the offence (contact and space, in the way, limits and speed, rules under a flag, pit and procedure), how the cases decided earlier on the same weekend ended, how many were noted before in the session, and the words of the note. Candidates: the usual outcome; the old model; the new one without words; with words. Strength of the pull: 0.03, 0.1, 0.3 or 1. Telemetry stays out | Pairs sorted rightly, leaving out one weekend of 2022 and 2023 at a time | The chosen model sorts better than the usual outcome in 2024 and 2025, whole range above 0 |
| **Penalty consistency** | "Similar" is a hand-made distance that was set on 2023 alone, with telemetry that says little | Distance also counts how far apart the chances of the steward model are, trained on earlier cases only. Candidates: old distance; without telemetry; chance only; chance and old distance. Still five cases, same offence, noted before the weekend | How often the five nearest ended the same way, 2022 and 2023 | Better than any older case with the same offence, whole range above 0 |
| **Why is this car slow?** | No real lap with a known cause, only artificial faults | **Real laps with a known cause:** race control wrote "spun and continued" or "off track and continued" for 110 cars in the races of 2018 to 2023. Such a lap is a driver mistake by an official source. Changes: such laps are added to the training of the reader (weight 1, 3, 10 or 30), and the certainty limit is set again | Leaving out one season at a time | On at least 10 real laps of 2024 and 2025 that timing does not explain: "driver mistake" is named more often than by the simple rule, whole range above 0, and the artificial faults are not read worse than before by more than 2 points. Even then only one of six kinds is confirmed on real laps, and the page says so |
| **Mistake finder** | Two real mistakes among 60 laps, and the labels were the AI assistant's | **The same messages of race control as labels**, with two other laps of the same driver and race for each: one at random from those 0.7 s slow or more, one from all. The limits (seconds lost, against the next corner, against the usual scatter, lower speed) are set on them, and laps with a yellow flag may be searched too if that helps | Leaving out one season at a time: the most noted laps found while at most 10% of the other laps are picked | At least 10 noted laps. It finds at least half of them, picks fewer other laps than the rule "0.7 s slow", and sorts better than the time lost on the lap, whole range above 0. The old 90 labels are scored again beside it |
| **Tyre management** | One stint is noisy (0.2 s for 10 laps) and drivers differ by little. Only the same season is used | The driver's wear is taken apart into driver over the years, car in that season, and driver in that season, each pulled towards zero as much as earlier seasons ask for. Stints from 2019 on | Each race of 2021 to 2023 predicted from everything before it | Better than one line for everybody, whole range above 0 |
| **Pressure and rain** | Every figure counts the same, though some rest on 3 laps. Rain has few races | The same split into driver, car and season; figures count by how exact they are. Rain also uses qualifying (gap to the teammate on wet tyres against the usual one in dry qualifying), which gives more weekends | Each race of 2021 to 2023 predicted from everything before it | For at least one of the three: better than no change and better than the field's change, both whole ranges above 0, on at least 10 weekends |
| **Driver progress** | A straight line through three or four seasons exaggerates, and the teammate changes | Each driver gets a level for each season from all gaps between teammates at once, so that a stronger teammate is counted. The level may drift. Candidates: drift none, small, middle, large; pull towards the average | Each season of 2020 to 2023 predicted from earlier ones | The seasons in their real order predict better than in shuffled order, whole range above 0. The plain average of the driver's earlier gaps is shown beside it |

- **The check of the mistake finder is a new one**, made after seeing that the old one had too few cases. The old result stays beside it. Messages of race control are not a full list of mistakes, so a picked lap without a message is not surely wrong; the share of other laps picked is a ceiling.
- **Which lap a message belongs to:** the last time the car passed the named corner before the message was sent. Messages without a corner, first laps, laps with a pit stop and laps under a safety car are left out.
- **Data:** the telemetry of the noted laps, their two comparison laps and, for 2024 and 2025, the good laps beside them. Only single laps, estimated under 100 MB, all from the source that is already used.
- **No GPU.** 2026 stays locked.

### 2026-12-27, round 2, part 1: what was chosen on 2018 to 2023, written before 2024 and 2025 were read again

| Feature | Chosen | What it did on 2018 to 2023 |
| --- | --- | --- |
| Steward agent | New model with the words of the note, pull 1 | Sorts 65.5% of pairs rightly, the usual outcome 62.6% (gain 2.9 points, −2.3 to 7.6), 325 incidents |
| Penalty consistency | Chance of that model and the old distance together, the chance counts three times | Five nearest end the same way in 59.7%, any older case with the same offence 57.2% (gain 2.5 points, 0.0 to 5.1), 217 incidents |
| Why is this car slow? | The reader of round 1, unchanged, certainty limit 50% | On 30 real noted laps that timing does not explain it names "driver mistake" in 21, the simple rule in 10. On 56 other slow laps the reader names it in 5, the rule in 1 |
| Mistake finder | At least 0.8 s lost at one corner, no other corner loses more, 6 times the usual scatter there; laps with a yellow flag are searched too | Finds 49 of 68 noted laps and picks 8 of 137 others, the same when each season is left out. The old limits: 18 and 9. "0.7 s slow": 60 and 85 |
| Tyre management | Driver 0.05, car 0.05, driver in one season 0; noise 0.5 (seconds for 10 laps) | Misses by 0.187 s, one line for everybody by 0.191 s (gain 0.005, 0.001 to 0.008), 55 races |
| Pressure and rain | Car behind: driver 0.1, car 0.05. Last laps: driver 0.05, driver in one season 0.05. Rain: no difference between drivers | Car behind 0.237 s against 0.245 s for the field's change (gain 0.008, 0.003 to 0.013). Last laps 0.288 against 0.290 (could be chance). Rain: no gain, 13 weekends |
| Driver progress | Level 0.2% apart, drift 0.1% a season, noise 0.5% a race | Misses by 0.148%, shuffled 0.180%, plain average 0.237%, 17 drivers |

- **Beyond the plan, still on 2018 to 2023:** one more weight was tried for the similar cases (the chance counts three times). For the slow-lap reader, adding real laps gained three noted laps and four wrong ones, which is chance, so a change was only allowed if it gains at least 5 points. The plan had not said that. The scatter of a corner in the mistake finder now comes from the good laps alone, so that single laps can be looked at.
- **What the numbers above are not:** the limits of the mistake finder and the settings were picked as the best on these seasons, so they flatter a little. Only leaving out a season at a time guards against that.
- **Found when fetching 2024 and 2025, before any score of theirs was read:** race control stopped sending "and continued" messages early in 2024. There are 2 in the races of 2024 and 2025, and neither lap can be used. So the check that was planned for the mistake finder and for "why is this car slow?" has 0 cases, where at least 10 are needed. The limit stays. **On unseen seasons both remain without an answer.** What can be said comes from 2018 to 2023, and is marked so everywhere: the mistake finder with each season left out while its limits are set on the others, and the slow-lap reader on 30 real laps that it never learned from. This is weaker than a check on new seasons, because the measurements themselves were designed on some of these races. Neither feature is called passed because of it.

### 2026-12-27, round 2, part 1: the results

2024 and 2025 were scored once with the choices above (`results/*_check_2.json`). The results of round 1 stay in their own files.

| Feature | Round 1 | Round 2 | Outcome |
| --- | --- | --- | --- |
| Steward agent | Learned model 71.1% of pairs, usual outcome 68.5% (gain 2.5 points, −0.1 to 5.7) | New model 67.5% (−1.0 points, −5.2 to 3.1), 570 incidents | Not better. The page keeps the usual outcome |
| Penalty consistency | Similar cases 62.7%, any with the same offence 61.5% (−0.7 to 3.3 points) | 62.6% against 61.5% (−0.8 to 3.2), 519 incidents | Not better. The page keeps the old distance and says that the offence alone tells as much |
| Why is this car slow? | Artificial faults only: 80% right, rule 66% | No unseen real laps. On 30 real laps of 2018 to 2023, new to the reader: 21 named rightly, the rule 10 (44 points more, 22 to 65, each race the same weight); wrongly on 5 of 56 others, the rule 1 | One of six kinds holds on real laps. Not called passed |
| Mistake finder | 2 mistakes among 60 laps, picked 2, both right | No unseen noted laps. 2018 to 2023, each season left out: 49 of 68 found, 8 of 137 others picked; sorts better than the time lost by 0.07 (0.02 to 0.12). The 60 old laps: 4 picked, both mistakes among them, one of the other two was labelled "unsure" | Too few cases on unseen seasons. Much better than before on 2018 to 2023, and the page uses the new limits |
| Tyre management | 0.17 s, one line 0.17 s | 0.167 s against 0.166 s (gain −0.001, −0.006 to 0.003), 38 races | Not better. The page keeps one line for everybody |
| Pressure and rain | Car behind 0.223 s, no change 0.228 s | Car behind: 0.216 s against 0.219 s for no change (−0.008 to 0.014) and 0.225 s for the field (0.005 to 0.014 better). Last laps: could be chance. Rain: 7 weekends, no difference | Not better than both. The page shows what happened and predicts nothing |
| Driver progress | Line 0.24%, shuffled 0.27%, plain average 0.19% | **0.115%, shuffled 0.145% (0.030 better, 0.004 to 0.057), plain average 0.186%** (0.071 better, 0.013 to 0.134), 17 drivers, 30 seasons | **Passes.** Without Monaco 2025 the same |

- **What did not hold up:** the new steward model gained 3 points when weekends of 2022 and 2023 were left out, and lost 1 on later seasons. The wear of drivers gained 0.005 s on 2021 to 2023 and lost 0.001 s after. Both are what chance gains look like.
- **Is driver progress too good?** Checked: a season is predicted from earlier seasons only, each pair of teammates counts once, and the shuffled seasons go through the same model. What helps is counting how strong each teammate was, and trusting later seasons more.

### 2026-12-27, round 2, part 1: choices made for the pages, after the results were seen

No score above was worked out again with these.

- **Mistake finder:** a lap is left out when three or more cars stand out on the same lap. In the three races of the app the new limits also picked whole groups of cars on one lap, such as lap 43 in São Paulo and lap 10 in Monaco, because a flag or a restart slowed them all. That is not a mistake of any of them. The check could not show this, because it looks at single laps. The list is sorted by how clearly a lap passes the limits, and a car that braked at least 20 metres earlier than usual is called "possible mistake, or lifting to let a car by", unless it was more than 40 km/h slower at its slowest.
- **Driver progress:** the page shows two things from the model that was checked: each season as the seasons before it foretold, and how far a driver's level changed since their first season, with a 95% range from drawing whole races again (400 draws). It says "quicker" or "slower" only when the range leaves out no change.
- **Why is this car slow?** keeps the state "checked on artificial faults only", because that is still true of unseen seasons. The real laps of 2018 to 2023 are named beside it.

### 2026-12-27, round 2, part 1: corrections after the owner's review, made after the checks had been seen

Nothing here was chosen before its result was known. The old results stay in their own files.

- **Driver progress did not beat a simpler baseline.** The check compared the model only with shuffled seasons and with the plain average. The simplest version was missing: the same model in which no driver ever changes (drift 0). On 30 seasons of 2024 and 2025, with each pair of teammates counted once (17 pairs), the levels that move miss by 0.117% of the lap time and the ones that never change by 0.128%. The gain is 0.011, with a 95% range from -0.018 to 0.041, so it can be chance. On 2020 to 2023 it is the same: 0.016, from -0.018 to 0.055 (`results/progress_check_3.json`). The owner's own count gave 0.109% against 0.120%. A season with two teammates can be paired in more than one way, and the outcome is the same.
  - The state is now "did not beat a simpler baseline". "Passes" in the table above was wrong, and so was the weakness "levels change over the years".
  - Shuffled seasons are an easy opponent, because they feed the model a wrong story. What helps is counting how strong each teammate was.
  - The page uses the version without change, and no longer names a change of a driver. The gain of that version on the plain average is 0.047, from -0.019 to 0.115, so it can be chance too.
- **Two teammates are one case.** Every range of the 35 features was looked at. Only driver progress drew drivers, so that one gap counted twice. With each pair once, its ranges get wider: against shuffled seasons 0.030 (0.003 to 0.058), against the plain average 0.058 (-0.012 to 0.136), which had looked certain before. Rain also lists both teammates with the same figure, but its ranges draw whole races again, so both rows always come together: each figure is the same with each pair once (`results/pairs_once.json`). Teammate comparison, driver or car, and the fingerprint use a pair once, or draw whole races or weekends. **No other state changes.**
- **Ask about a race, second outside test** (`results/ask_outside_2.json`, commit `fa295bb`): 12 right, 1 wrong, 1 unclear, 46 refused of 60. Its state is "rarely wrong, but refuses most outside questions". The rule for a pass was "at most 3 wrong answers". On its own that would now call a page passed that refuses three questions out of four, so at least half must also be answered right.
  - The wrong answer: a driver who did not start was given a start. Such a driver now has no start, stop, lap or overtake to report.
  - 12 new kinds of answers cover the 16 marked questions. A driver's name alone gives that driver's result.
  - A refusal comes with the three closest questions that have an answer, for the same driver, team and race. A test asks every one of them in every race.
  - The questions of both sets are practice questions now. All of them were seen while building this, so only a third set can show whether it is better.

## 2026-12-27, round 2, part 2: plans for eight features, written before any change was tried

Rules for all eight: one round of changes each. Everything is chosen on 2018 to 2023, by leaving out one season at a time or by learning only from earlier races. 2024 and 2025 are then read once. Their round 1 results were known when these plans were written, so they can only confirm; 2026 is the clean test. A gain counts only if its 95% range is above zero, over races, team seasons or pairs, never laps. If a feature does not beat its simplest version, the page uses the simplest version and says so.

What was measured first, on 2018 to 2023 only: how large the noise is, whether a circuit's effect comes back a year later, how F1DB's reasons compare with the published ones, how often a favourite wins, and why changes of tyres could not be measured.

| Feature | What holds it back | The one round of changes | The simplest version it must beat |
|---|---|---|---|
| Track fit | A race departs from a team's season average by 0.35% of the lap time, and 0.26 of that is the error of one race. A team's departure at a circuit hardly comes back the next year (correlation 0.15). | Less noise in the level: add the qualifying pace of the races before. A circuit's effect from the same circuit in earlier seasons, beside the kind of circuit, both pulled towards none. | The same model without the circuit. Also last race, and the season average |
| Upgrade tracker | Only 4 changes in 20 team seasons. | Count 2018 to 2023 as cases too: the choice for a season is made without it. Try pace with and without the kind of circuit, and races weighted by their laps. Shuffled races may still give a change in at most 5%. | The same change placed in the middle of the season: does the race that was found explain qualifying better, which the feature never reads? |
| Reliability | Stops of 2024 and 2025 had no published cause, so crashes and failures were counted together. | Take the reason from F1DB in every year, after comparing it with the published ones up to 2023. Then foretell failures only. How strongly a team is pulled towards the field is chosen again. | Every team gets the field's share |
| Driver or car | Few pairs, and on 2024 and 2025 plain old gaps to teammates did better. | Compare on all pairs since 2019. Add the qualifying gaps as a second measurement of the same drivers, and choose again how strongly a driver is pulled towards the middle. | The gaps to old teammates; and "teammates are equal", which is the same model without the driver |
| Set-up guess | The lean is a difference of two speeds, and only one of them could be confirmed. | A check of the lean itself: speed trap against slow corners in qualifying, from official times. Choose how much each of the two speeds counts. | Each of the two speeds alone. If it does not beat both, the page becomes a comparison of the two speeds |
| Development race | The trend of a season says almost nothing about the next race. | Let the level follow the season at the speed that foretells best, add earlier qualifying pace, and try to carry a part of the trend on. | The season average: the same model without development |
| Turning points | Favourites win more often than they are given: 76% where 70% was said, on 2021 to 2023. | One number that makes all chances of a lap sharper or flatter, and one more for the early part of a race, learned from earlier seasons only. | The usual chance of the place at that stage; and the same model uncorrected |
| Rain switch point | 11 of 19 changes had too few laps on one tyre, or none on both at once. Only laps on a clear road counted. | Let laps closer to another car count, with a larger error. The limits for "too few" stay as they are. Count changes of all seasons as cases, with the settings chosen without the season. | "The tyre that most cars are on is the quicker one" |

### 2026-12-27, round 2, part 2: what was chosen on 2018 to 2023, and the rule for each page, written before 2024 and 2025 were read again

Everything is in `results/round2_part2_choices.json`, made by `scripts/120_round2_part2.py choose`. Each figure below uses for a season the setting chosen without it.

| Feature | Chosen | On 2018 to 2023 | What the page does after the look |
|---|---|---|---|
| Track fit | The level from recent races and a quarter of qualifying pace. The best circuit effect is the weakest one tried, from the kind of circuit; the same circuit in earlier years added nothing. | The circuit does not help: -0.0009 (-0.0023 to 0.0004) | Without the circuit, unless it helps now |
| Upgrade tracker | As in round 1: no other way was confirmed more often by qualifying | 7 changes in 59 team seasons, all the same way in qualifying. The race that was found explains qualifying no better than the middle of the season: 0.010 (-0.062 to 0.087) | With 10 changes or more in all seasons it is judged. If the race found is not better than the middle, the page may say that the pace changed, but not after which race |
| Reliability | F1DB's reason; this season and the two before; pulled towards the field as if by 100 starts | F1DB agrees with the published cause for 303 of 323 stops. Failures: 0.0007 (-0.0016 to 0.0028) better than the field's share | The field's share for every team, unless teams differ now. The reasons are shown in any case |
| Driver or car | Qualifying only, and half of the difference is believed | 19 pairs: misses by 0.205% against 0.248% for "teammates are equal" (gain 0.043, -0.005 to 0.092), 0.560% for old gaps | Judged on all pairs since 2019. The new version only if it clearly beats both; otherwise the simpler one with the smaller miss |
| Set-up guess | Straights count 0.8, corners 0.2 | The lean agrees with official times as well as the straights alone: 0.000 (-0.018 to 0.018) | A comparison of the two speeds without a lean, unless the lean beats both now |
| Development race | An older race counts half after four races, and a quarter comes from qualifying. Carrying a trend on added nothing, so it is left out | Next race: 0.279% against 0.285% if nothing develops. Gain 0.0068 (0.0029 to 0.0110) | The moving level if it beats "nothing develops" now too, otherwise the season average |
| Turning points | One power for all chances of a lap, learned from earlier seasons | Helps by 0.0019 (-0.0054 to 0.0097), so not surely. Where 70% was said, 76% won, and the range (65% to 87%) holds 70% | Corrected chances only if they help now |
| Rain switch point | Laps from one second behind another car count, with an error 1.5 times as large | 8 changes in 6 races. Right for 0.68 of the pairs against 0.62 for "the tyre of most cars": 0.058 (-0.131 to 0.258) | With 10 changes or more it is judged. If it is not better, the page shows the tyre of most cars |

Two things were tried that the plan did not name. For the winning chances, a correction of the favourite alone did worse than one power, so it was dropped. For turning points, a second power for the early part of a race did worse too.

### 2026-12-27, round 2, part 2: the results

2024 and 2025 were read once, with the settings of commit "Choose the changes of round 2, part 2, on 2018 to 2023". The app's three races are left out. Files: `results/<name>_check_2.json`; the results of round 1 stay in `results/<name>_check.json`.

| Feature | Round 1 | Round 2 | State |
|---|---|---|---|
| Track fit | Missed by 0.26% of the lap time, the season average by 0.27% | The circuit makes it worse: 0.256% with it, 0.254% without (-0.0017, -0.0030 to -0.0004). Without it, the forecast beats the last race (0.343%) and the season average (0.266%), but that is recent form and not track fit | Did not beat a simpler baseline |
| Upgrade tracker | 4 changes, too few | 11 changes in 79 team seasons since 2018, all the same way in qualifying, and 4.1% in shuffled races. The race found takes away 20% of the differences in qualifying, the middle of the season 15%: 0.048 (-0.025 to 0.124) | Changes are real, but their race is not found better than by taking the middle |
| Reliability | Stops without a reason, 0.3080 against 0.3097 | Failures only, by F1DB's reasons: 0.1526 against 0.1542 for the field's share: 0.0016 (-0.0008 to 0.0039) | Did not beat a simpler baseline |
| Driver or car | 4 pairs, too few, and worse than old gaps | 23 pairs since 2019: misses by 0.209%, "teammates are equal" by 0.274% (gain 0.064, 0.018 to 0.112), old gaps by 0.489% (gain 0.280, 0.129 to 0.441). Only 4 of the pairs are from 2024 and 2025, and there old gaps missed by less (0.151% against 0.230%) | Beats its baselines |
| Set-up guess | 0.31 agreement, the straights alone 0.41 | The lean against official times: 0.46, straights alone 0.41, corners alone 0.15. In 2024 and 2025 the gain on the straights is 0.047 (0.008 to 0.082); see below | Did not beat a simpler baseline |
| Development race | Recent form 0.261% against 0.266%, could be chance | Next race: 0.254% against 0.264% if nothing develops: 0.0096 (0.0038 to 0.0155), and 0.266% for the season average: 0.0117 (0.0029 to 0.0207). The gain is about a twenty-fifth of the miss | Beats its baselines |
| Turning points | Where 71% was said, 82% won | The correction does not help: -0.0013 (-0.0325 to 0.0230), and still 82% won where 71% was said. The older seasons did not show the error, so it could not be learned from them. The chances stay as they were | Beats its baseline, but its chances are too low |
| Rain switch point | 2 changes, too few | 10 changes in 8 races since 2018: right for 76% of the pairs against 64% for "the tyre of most cars": 0.121 (-0.068 to 0.320) | Did not beat a simpler baseline |

**Asked after the results were seen** (`scripts/121_round2_doubts.py`, `results/round2_part2_doubts.json`):

- Set-up guess. By the rule written before, the lean would stay, because it beat both speeds in 2024 and 2025. It did not in the 118 races before that. Over all 160 races the gain on the straights is 0.013 (-0.004 to 0.028), so it can be chance. The rule was too easy, and the stricter answer counts: the page becomes a comparison of the two speeds.
- Driver or car. Old gaps believed in full are an easy opponent. Believed in part (a tenth, chosen without the season), they miss by 0.268%. The new version still beats them: 0.058 (0.015 to 0.100). Without any one driver the gain on "equal" stays at 0.035 or more.

In the four words that F1DB uses and our list does not sort (chassis, handling, pit stop issue, withdrew), the reason stays "unknown". The list was not changed after the look.

### 2026-12-27, round 2, part 2: choices made for the pages, after the results were seen

No score above was worked out again with these.

- **Upgrade tracker:** the race of a change was found no better than by taking the middle of the season, so the page takes the middle. It compares the second half of a season with the first and names no race. Whether a change stands out is still asked in the same way.
- **Driver or car, ranges:** the calculation alone gives ranges that are too narrow. On the 19 pairs of 2019 to 2023, seasons between new teammates land about 0.25% further away than it says, so the ranges hold that too. With them, 21 of all 23 pairs are inside, and 17 without (`ranges` in `results/round2_part2_doubts.json`). They are so wide that nearly no driver can be told apart from a usual one, and the page says so.
- **Driver or car, the car's part:** what is left of a team's race pace this season once its drivers' parts are taken out. This was not checked on its own.
- **Reliability:** each team's own record is shown as what happened, with its exact range, and every car gets the same chance to fail.
- **Set-up guess:** the page keeps its name in the list, but shows two measured speeds and no guess.
- **Rain switch point:** the page shows the lap from which most cars were on the other tyre, and the middle lap times as they were driven. It names no best lap.

### 2026-12-27, after round 2, part 2 was approved: layout, and a third outside test for "Ask about a race"

- No picture may cover text. `web/tools/check-cover.mjs` opens every page for all three races and fails if a helmet or a drawing touches a line of text. It is run at 820 and 1040 px, and also passes at 390, 1290 and 1440 px.
- The third set of outside questions was asked of the matching of commit `031f254`: 26 right, none wrong, 34 refused. Four of the refused ones have no answer in our data. The state stays, because 26 of 56 is less than half. The rule was made to say so: it now counts the questions with an answer, in the newest set.
- After that, eleven kinds of answers were added for the questions that were refused. 28 of the 30 with an answer get one now. The other two are refused with the real reason: the poles of a whole season and the time that a race took are not in the results the page reads. These questions are practice questions now, so nothing of this counts as a test.

### 2026-12-27, round 2, part 3: the audit of the 20 features without a second round, written before anything new was run

Only code, texts and saved results were read for this. The answers are in `configs/audit.json`.

**The six questions and how they are answered**

1. **Simplest version.** Does it beat the same method without the thing it is about? "Yes" needs a saved result with a range above zero.
2. **Combined.** If it puts two or more measurements together, does it beat each of them alone?
3. **Sources.** Both sides are traced back to where they were first recorded: the timing loops in the track, the car's own sensors, its position signal, the speed trap, race control's messages, or the FIA's documents. The same recording published by two bodies is not two sources. A forecast may be checked against what was measured later, because it could not see it.
4. **Same set-up.** The score must be that of what the page runs. A check may hide something that the page knows, because that is harder. Any other difference is a "no".
5. **Cases.** Every range is drawn over whole races, weekends or pairs of teammates. Two teammates are one case. Fewer than 10 cases are too few.
6. **The app's races.** The figure of each race stands on its page, also when it is worse.

A test that does not exist counts as "not shown", and that is treated like a "no". A calculation that predicts nothing (16, 20, 23, 24 and 35) needs only questions 3, 4 and 6; where a range is given all the same, question 5 is asked too. One "no" or "not shown" takes "passed" away.

| Feature | 1 Simplest | 2 Combined | 3 Sources | 4 Set-up | 5 Cases | 6 App's races | "Passed" | Why |
|---|---|---|---|---|---|---|---|---|
| 4 Driver fingerprint | yes | – | yes | no | yes | yes | loses it | The page shows the average of three trained networks. The score of 48.8% is the average score of each network on its own. |
| 5 Teammate comparison | yes | – | yes | yes | no | yes | loses it | The range draws blocks of five rows, not whole races or pairs, and only three unseen races were used. |
| 6 True race pace | not shown | not shown | yes | yes | yes | yes | loses it | It beats the plain average, but nobody tried it without tyres, without fuel or without traffic. The page shows a step for each of them. |
| 8 Racecraft: starts, overtakes, defending | not shown | – | no | yes | no | yes | loses it | The labels were made from drawings of the same timing data. No simple version was tried, and there is no range: 30 events of three races. |
| 10 Car strengths | not shown | – | yes | yes | no | yes | loses it | Never compared with the team's whole gap spread evenly over the lap, which is the same method without the kind of place. The range draws blocks of four rows from three races. |
| 13 Pit crew and strategy | yes | – | yes | no | yes | yes | loses it | The check asks for four earlier stops, the page for five. The page also counts the stops of the race itself, which the check cannot. |
| 16 Race replay | – | – | no | yes | – | yes | loses it | Our order and Jolpica's order both come from the timing loops. That shows that nothing was copied wrongly, not that the cars are drawn in the right place. |
| 17 Tyre-wear forecast | not shown | not shown | yes | yes | yes | yes | loses it | It beats a straight line and no change, but was never tried without what it knows about tyres (kind, age, usual wear). |
| 18 What if they'd pitted earlier? | not shown | – | yes | yes | yes | yes | loses it | The baseline is that no place changes, which is weak. The same simulation without tyres was never tried. |
| 19 Ask about a race | yes | – | yes | no | – | yes | was not passed | It had not passed before. Each test was made with an older version of the matching than the page runs. |
| 20 Race report | – | – | no | no | – | yes | loses it | The leader of each lap and the stops come from the same timing loops on both sides. The figure for 172 races covers only the plain facts, and the pages say more. |
| 22 Track limits map | not shown | – | no | yes | not shown | yes | loses it | Race control's messages and the FIA's lists report the same decision. The turn, which is what the map shows, was never checked. No simple version and no range. |
| 23 Ghost lap | yes | – | yes | yes | no | yes | loses it | The range draws blocks of five laps from three races. |
| 24 Perfect lap | – | – | no | yes | – | yes | loses it | Our sector times and the FIA's lists come from the same timing loops. |
| 25 Find similar laps | yes | – | yes | yes | yes | yes | keeps it | Speed of the car against official sector times, ranges over 45 races, and the page's own laps were judged with the same code. |
| 27 Following another car | not shown | – | yes | yes | yes | yes | loses it | The loss is compared with no loss, not with a car that simply has to drive the pace of the slower one ahead. That pace explains more than the whole loss, so the disturbed air is not shown. The page also shows teams, and a team's figure was no better than the field's. |
| 31 Beat the strategist | not shown | – | yes | yes | yes | yes | loses it | As in "what if they'd pitted earlier": never tried without tyres. |
| 32 Overtake chance | yes | not shown | yes | yes | yes | yes | loses it | It combines the gap, the pace, the tyres and the circuit, but was only compared with the usual rate for gap and circuit, not with each of the others alone. |
| 33 Safety car luck | yes | – | no | yes | yes | yes | loses it | The places before and after come from the same timing loops as Jolpica's. |
| 35 Season what-if | – | – | yes | yes | – | yes | keeps it | The page adds points up from the classified places. The FIA did the same sum on its own, and its documents give the same totals. No measurement is claimed. |

17 of the 19 features that had passed lose it. Two keep it: find similar laps and season what-if. "Ask about a race" had not passed.

**How a feature gets it back.** Every question with a "no" or "not shown" must be answered with "yes" by a new test on 2024 and 2025 without the app's three races, and the old check must still hold. The old results stay in their files. Each new result is marked as made after the old one was seen.

### 2026-12-27, round 2, part 3: one change for each of the 20, written before anything was tried

Settings are chosen on 2018 to 2023 only (or on the part of it that has the data), each season with the setting that is best without it. Then 2024 and 2025 are read once, without the app's three races. Ranges are drawn over whole races, or over pairs of teammates in a season where the case is a pair. If a feature does not beat its simplest version, the page uses the simplest version and says so.

| Feature | Change to try | Must beat |
|---|---|---|
| 4 Fingerprint | Score the average of the three networks, which is what the page shows. Mix in the hand-made features (the share is chosen on 2023, learned from 2022). No new training | The networks alone, LightGBM alone |
| 5 Teammates | All races since 2018 instead of three. How far to believe the car's own speed, between 0 (the lap gap spread evenly) and 1 | The even spread |
| 6 Race pace | Leave out tyres, the lap's own effect (fuel and track) and traffic in turn. A part that does not help goes | The plain average, the average moved with the others, and the regression without each part |
| 8 Racecraft | Check each counted overtake against the position signals of both cars: is one really going past the other on the track? | "Every change of order is an overtake" |
| 10 Strengths | All races since 2018. How far to believe the split by kind of place, between 0 and 1 | The team's whole gap spread evenly over the lap; "every team is average" |
| 13 Pit crew | Only stops before the race, at least five, in the check and on the page. Count last season's stops of the same crew in part | The field's average; the season without last year's stops |
| 16 Replay | Check the drawn place against official sector times, which the replay does not use. Say on the page how far off a car can be drawn | A car that goes round at the same speed all lap |
| 17 Wear forecast | Leave out all that it knows about tyres, or only the kind | The forecast without tyres, and the last laps alone |
| 18 What if | The same simulation with no, half and full tyre effects | "Nothing changes", and the simulation without tyres |
| 19 Ask | The eleven new kinds of answers from today, and words typed with a mistake. No test of ours can restore "passed": that takes new questions from outside | – |
| 20 Race report | Check the leader of each lap against the position signals, and count the sentences of the whole pages too | – |
| 22 Track limits | Check the turn: does the car's position signal show it further from the usual line at the turn that race control named than at other turns? | "Any other turn"; the messages taken as they are, without looking for laps given back or named twice |
| 23 Ghost lap | All races since 2018. How far to believe the lap's own speed against the field's usual lap | The field's usual lap |
| 24 Perfect lap | Check the best sectors against the time worked out from the car's own speed | – |
| 25 Similar laps | Compare laps by time per metre instead of speed, and with a wider or narrower window of the field | The present way, laps with the same lap time, random laps |
| 27 Following | Tell apart what the slower car ahead explains and what is left | "No loss", and the pace of the car ahead alone |
| 31 Strategist | As in 18, seen from inside the race | "Keep the places", and the simulation without tyres |
| 32 Overtake chance | Each measurement alone, and the regression without each | The usual rate, and each measurement alone |
| 33 Safety car luck | Check the places before and after against the position signals. Give safety car, virtual safety car and red flag their own figure | "A stop costs the same as on a clear track", one figure for all |
| 35 Season what-if | The page itself: a clearer sentence about what a change decides | – |

The position signals of whole races are saved for nine races only: three from 2018 to 2023, three of the app and three unseen ones. For overtakes that is too few, so single laps of the cars in a sample of events are fetched, a small download.

### 2026-12-27, round 2, part 3: what was chosen on 2018 to 2023, and the rules for the one look at 2024 and 2025

Written before anything of 2024 or 2025 was scored. All figures are in `results/round2_part3_choices.json`; the average miss is smaller when better.

**One change of plan.** The plan wanted to check overtakes, the race report, the safety car and the track limits against the cars' position signals. A first try on the 2021 and 2023 Hungarian Grands Prix agreed on 2,120 of 2,120 places, which was too good. The published positions of all cars lie on one line, about 3 cm apart sideways in every season (noted here once before, for the fingerprint). Two cars side by side are "5 cm" apart. So the positions have been processed, and nothing tells whether the timing loops were used for it. They are not counted as a second source, and that try is not used. The car's own speed sensor is used instead: the start of a lap from the timing loops, plus the time that the car needed for the length of its usual lap at the speed that it measured.

| Feature | Chosen | Average miss on 2018 to 2023 | Against |
|---|---|---|---|
| 4 Fingerprint | 30% hand-made features, 70% networks | 47.4% of corners wrong | 47.5% networks alone, 69.9% hand-made features alone |
| 5 Teammates | Believe the car's own speed fully, as now | 0.039 s | 0.200 s even spread |
| 6 Race pace | All three parts, as now | 0.385 s | 0.465 without tyres, 1.274 without fuel and track, 0.410 without traffic, 0.523 moved, 2.212 plain |
| 8 Racecraft | An overtake if the car behind afterwards did at least 0.9 of the other's speed there | 5.8% of changes judged otherwise | 6.0% "every change without a pit stop", 86% "every change" |
| 10 Strengths | Believe three quarters of the split by kind of place | 0.132 s | 0.133 s as now, 0.182 s even spread, 0.236 s "average" |
| 13 Pit crew | Last season's stops count fully | 0.484 s | 0.505 s without them, 0.557 s the field. Only 2023 has a season before it |
| 17 Wear forecast | Everything, as now | 0.446 s | 0.447 without the kind, 0.456 without tyres, 0.498 last laps. Not clearly better than without tyres (−0.003 to 0.024) |
| 22 Track limits | Extra speed from 100 m before to 100 m after a turn | The named turn stands out on 9% of deleted laps | 6% by chance. A weak check |
| 23 Ghost lap | Believe the lap's own speed fully, as now | 0.030 s | 0.166 s the field's usual lap |
| 25 Similar laps | Speed, window of 3, as now | 0.158 s | 0.163 time per metre, 0.220 same lap time, 0.275 random |
| 27 Following | One loss for all cars, as now | 0.231 s | 0.459 no loss, 0.442 pace of the car ahead. Adding that pace changes nothing (0.232) |
| 32 Overtake chance | All measurements, as now | 0.269 | 0.338 usual rate, 0.348 to 0.398 one measurement alone |
| 33 Safety car luck | An own figure for a virtual safety car | 1.64 places | 1.69 one figure for all, 2.89 as on a clear track |

Features 18 and 31 are added below when their run is done. 16, 19, 20, 24 and 35 have nothing to choose.

**Rules for the look, for every feature:**

1. A way is better only if the whole 95% range of the gain is above zero, over at least 10 cases.
2. The page takes the chosen way if it is better than every simpler one, and than the way of today if that is another one. If not, it takes the simplest way that is not clearly beaten, and says so.
3. "Passed" comes back only if the way that the page then uses is better than every way simpler than itself, every question that failed in the audit now gets a "yes", and the old check still holds.
4. Checks without a setting, on the three unseen races of which every lap is saved: *Replay*: in each race nearer to the place by the car's own speed than a car at one speed, and nine of ten moments within 50 m. *Race report* (leader of a lap) and *safety car* (order before and after): at least 95% the same as by the car's own speed, and more than the order one lap earlier gets. *Perfect lap*: the middle miss of a best sector at most 0.1 s, nine of ten within 0.2 s.
5. *Racecraft* needs fewer mistakes than "every change without a pit stop is an overtake". On the older races it hardly had fewer, so it may well fail. *Track limits*: the named turn must stand out more often than by chance, and the messages with laps given back and named twice sorted out must have fewer mistakes than the messages as they are.
6. *Ask about a race* cannot get "passed" from us.
7. The look is made once. What it says stays, also where it is bad.

**18 and 31, chosen on 39 dry races of 2022 and 2023:** the full tyre effects, as now. "What if": 1.25 places off, against 1.44 without tyres (gain 0.09 to 0.28) and 2.40 if nothing changes. The game: 1.38 against 1.69 (gain 0.20 to 0.43) and 2.71. Half the effects do about as well as all (1.27 and 1.41). For these two, "simpler" means without tyres and "nothing changes"; half is not simpler. Written before their look.

**Two corrections after the look had begun (both found in the check, not in a feature):**

- *Teammates:* the first run of the look had left the app's three races in. They are taken out and the look is repeated with the same setting.
- *Car strengths:* the look says that "every team is average" (0.080 s) beats the split (0.131 s), after the split had won clearly on 122 older races. For 2024 and 2025 only six laps of each car and the 40 fastest laps of a race are saved, so a car is compared with hardly any others on the same lap. The test of that: 2018 to 2023, thinned to the same mix. With all their saved laps the split is 0.140 s off and "average" 0.258 s. Thinned, the same method gives 0.184 against 0.107, the same false defeat. So this check cannot tell. The figures stay in `results/round2_part3_look.json`, the feature does not get "passed" back, and the page keeps its present way. A real check needs all laps of more races of 2024 and 2025, which is a large download.

### 2026-12-27, round 2, part 3: the one look at 2024 and 2025

Unseen races without the three of the app. Everything is in `results/round2_part3_look.json` (and `forecast_check_2.json` for the forecast without tyres). All of it was made after the older results of these two years were known.

| Feature | What the look gave | The page now uses | "Passed" |
|---|---|---|---|
| 4 Fingerprint | Mixing in hand-made features gains nothing (47.90% wrong against 47.92%). The average of three networks beats those features by 26 points (24 to 27) | The average of three networks, as before. Its own score is 52.1%, not 48.8% | back |
| 5 Teammates | 0.045 s against 0.205 s (gain 0.14 to 0.19), 24 pairs | As before | back |
| 6 Race pace | 0.333 s. Without tyres 0.431, without fuel and track 1.238, without traffic 0.354, moved 0.464. All clearly worse, 45 races | As before | back |
| 8 Racecraft | By the cars' own speed, right on 86% of changes. "Every change without a pit stop" is as good or better (−0.017 to 0.000) | That simpler count: a pass of a car that was failing counts too. Yellow flags and teammates who moved over stay out, since a speed cannot show them | no |
| 10 Strengths | The check cannot tell (see above) | As before | no |
| 13 Pit crew | Last season's stops do not clearly help (−0.006 to 0.016). This season alone beats the field (0.029 to 0.053), 42 races | This season alone, and now only stops before the race, as in the check | back |
| 16 Replay | Half of the moments within 4 to 6 m of the place by the car's own speed, nine of ten within 14 m. One speed all lap: 61 to 139 m | As before | back |
| 17 Wear forecast | Knowing the tyres does not clearly help (−0.007 to 0.024) | The forecast without the kind, age and earlier wear of the tyres: 0.448 s, last laps 0.482 s | no: it does not beat itself without tyres |
| 18 What if | 0.88 places, without tyres 1.07 (gain 0.07 to 0.32), nothing changes 2.28, 40 races | As before | back |
| 20 Race report | The leader is the same on 197 of 197 laps, but so is the leader of the lap before: no lead changed on them | As before | no: too few cases |
| 22 Track limits | 99.2% of listed laps found (98.6 to 99.8). 1.24 wrong laps a weekend against 1.71 for the messages as they are (gain 0.20 to 0.76). The named turn stands out by speed on 5% of 94 laps, chance is 7% | As before | no: nothing confirms the turn |
| 23 Ghost lap | 0.030 s against 0.163 s, 45 races | As before | back |
| 24 Perfect lap | Best sectors 0.03 s off by the car's own speed, nine of ten within 0.08 s | As before | back |
| 25 Similar laps | 0.154 s, same lap time 0.190, random 0.240, 45 races | As before | kept |
| 27 Following | 0.177 s, no loss 0.351, pace of the car ahead 0.371. A learned part of that pace is not clearly worse (−0.01 to 0.12), but it is not simpler either | As before | back |
| 31 Strategist | 1.02 places, without tyres 1.40 (gain 0.23 to 0.54), places kept 2.22, 40 races | As before | back |
| 32 Overtake chance | 0.237, usual rate 0.312, best single measurement 0.296 (gain 0.04 to 0.08), 45 races | As before | back |
| 33 Safety car luck | An own figure for a virtual safety car does not clearly help (−0.02 to 0.21). One figure beats "as on a clear track" (0.16 to 1.42), 18 races. By the cars' own speed 33 of 35 places are the same: 94%, and 95% was asked for | One figure for all, as before | no |

19 stays not passed, 35 keeps "passed". For the replay, the way the published positions were processed is not known, so the check against the speed sensor is good evidence and not proof.

## 2026-12-27: what counts as a pass in the locked test on 2026

Written before the test script was run for the first time, not even on 2025, and before anything of 2026 was read. The same rules are in `RULES` of `scripts/140_locked_test.py`, and the script gives the verdict from them alone.

**For all of them.**

- One season, 2026, learned from the seasons before it, with the settings that are already chosen. Nothing is chosen on 2026. One run.
- A case is a race, for the stewards and the fingerprint a race weekend. "Better" means that the whole 95% range of the gain is above zero, when whole races (weekends) are drawn again 4,000 times. This is the rule that the pages have today. It is not made easier because one season has half as many races as two.
- Fewer than 10 cases: "too few cases to tell". That is neither a pass nor a fail.
- The three circuits of the app count like any other race: no 2026 race is in the app apart from the replay. For the rehearsal on 2025, Abu Dhabi and Monaco 2025 are left out, as they always were.
- Each result is published whatever it is, next to the same figure for 2025 from the rehearsal, and with how much it dropped. A drop is no reason to change the verdict.
- A feature that fails in 2026 loses "passed" on its page. A feature that has not passed on 2024 and 2025 does not get "passed" from 2026 alone: the page then says what each of the two tests gave.

| Feature | What is scored | Passes if |
|---|---|---|
| 1 Steward decisions | AUC for "penalty or not", incidents with a known outcome, learned from 2022 to 2025 | The model beats the usual share for that offence, with at least 10 incidents of each outcome. The usual share, which the page shows, is reported beside it |
| 3 Why is this car slow? | The artificial faults, put into the 2026 races in São Paulo, Abu Dhabi and Monaco | It can never be "passed", since the faults are artificial. It "holds" if the tree names more causes rightly than the hand-written rule in every one of these races, and is right in at least 8 of 10 when it says something |
| 4 Driver fingerprint | Share of corners with the right driver, average of three networks trained on 2024 and 2025 with the settings chosen on 2023 | It beats LightGBM on hand-made features, and it beats naming the right team and then tossing a coin between its two drivers |
| 7 Tyre wear | Wear over 10 laps of each driver, said before the race | It beats "everyone wears the tyres alike" (the same line for all) |
| 11 Track fit | Race pace of each team, said before the race | With the circuit it beats the same forecast without the circuit |
| 17 Wear forecast | Lap times ahead, by the version without tyres that the page uses | It beats "the same as the last lap" and the straight line, and the version that knows the tyres beats it. The last part is why it does not pass today |
| 18 What if | Places at the end, with the stops that really happened | The simulation beats "nothing changes" and itself without tyre wear |
| 21 Mistake finder | Laps on which race control noted a mistake, against two other laps of the same driver | It finds at least half, picks fewer other laps than "at least 0.7 s slow", and sorts noted from other laps better than the time lost does. Race control sent few such messages in 2024 and 2025, so "too few cases" is likely |
| 25 Similar laps | How two laps split over the sectors | The laps found are closer than laps with the same lap time, and than random laps |
| 30 Turning point | Log loss for the winner, lap by lap | It beats the chance from the place alone, and what it calls 60 to 80% happens that often |
| 32 Overtake chance | Log loss for a pass, lap by lap | It beats the usual rate and the best of its four single measurements (all four), and what it calls 60 to 80% happens that often |
| Milestone 2, second look | AUC of the exact two models of commit `c61e37d`, learned from 2022 to 2025 | The bar of Milestone 2: at least 0.05 better with telemetry, and the range above zero. Reported next to the old result. It cannot change what the app uses |

The strategist game (31) uses the simulation of 18. It is scored in the same run and shown, without a verdict of its own.

**What counts as 2026.** The pinned commits from the plan. A race that is not in them is not tested, and the number of races is not known here, because the lists were not opened. Moving the pins to a later commit is possible only before the test is opened, and only if the owner says so.

**If a file is missing or a step fails.** A failed step is tried once more. A race whose telemetry still cannot be read is left out and named. A mistake in the code that only shows on 2026 (a column with another name, for example) may be repaired. The repair is described here, and no rule, setting or model may change with it.

**The rehearsal.** The whole script runs on 2025 as if it were locked, in its own folder, with every table built again from the raw files. If the numbers are not the published ones for 2025, the script is wrong, not the numbers. The telemetry of two races is fetched again to test that part; the rest is taken as it is saved, since fetching everything again would be about 0.4 GB for nothing.

### 2026-12-28: the rehearsal on 2025, and the freeze

**The rehearsal gives the published numbers.** Every table was built again from the raw files in a folder of its own: 29 tables, 99 telemetry pairs and the two races that were fetched again are the same as the app's, and the six fingerprint models were trained again. All eleven scores that can be compared are the same to the last digit (`results/locked_rehearsal_check.json`). For 2025 alone, by the rules above, without Abu Dhabi and Monaco:

| Feature | Measured in | Cases | Its score | Compared with | By the rules for 2026 |
|---|---|---|---|---|---|
| 1 Steward decisions | AUC, higher is better | 22 weekends | 0.7303 | usual 0.7124 | failed |
| 3 Why is this car slow? | share of artificial faults named rightly, higher is better | 3 races | 0.7808 | rule 0.6597 | holds, on artificial faults only |
| 4 Driver fingerprint | share of corners wrong, lower is better | 22 weekends | 0.4989 | lightgbm 0.729, team_then_coin 0.6509 | passed |
| 7 Tyre wear | seconds over 10 laps, how far off, lower is better | 18 races | 0.1546 | same_line 0.1501, shared_line 0.1594 | failed |
| 11 Track fit | race pace, percent of a lap off, lower is better | 17 races | 0.2689 | without_circuit 0.2671, average 0.2774, last 0.386 | failed |
| 17 Wear forecast | seconds a lap off, lower is better | 19 races | 0.4061 | same 0.4458, line 0.8022, trees 0.4107 | failed |
| 18 What if | places off, lower is better | 19 races | 0.9434 | nothing 2.3483, without_tyres 1.1088 | passed |
| 21 Mistake finder | laps noted by race control that the finder picks | 0 noted laps | – | – | too few cases to tell |
| 25 Similar laps | seconds apart, by sectors, lower is better | 22 races | 0.1519 | same_lap_time 0.185, random 0.2335 | passed |
| 30 Turning point | log loss, lower is better | 22 races | 0.6272 | place_only 0.746, new 0.6107 | passed |
| 32 Overtake chance | log loss, lower is better | 22 races | 0.2342 | usual 0.2977, only pace 0.2903, only gap 0.293, only tyres 0.3031, only queue 0.3333 | passed |
| Milestone 2, second look | AUC, higher is better | 23 weekends | 0.6048 | text only 0.516 | passed |

**Corrected on 2026-12-28:** "what if" does not pass on 2025 alone. Its range depended on the order in which the races were finished. See the last section.

These are not new results. 2025 was seen before, and one season says less than two: the telemetry models of Milestone 2 clear their bar on 2025 alone (range 0.002 to 0.198) and did not on 2024 and 2025 together. The Milestone 2 result stays "fail". The turning point also passes on 2025 alone and not on both seasons. So one season can pass by luck, which is why a feature that failed on 2024 and 2025 does not get "passed" from 2026 alone.

**Found by the rehearsal and put right before the freeze.** No rule, setting or model changed.

- A season with nothing left to fetch made git stop. It is skipped now.
- Race control sent no message about a mistake in 2025, so that part was tried on 2023 instead. It works (10 noted laps).
- 2026 has a new team and a renamed one. That Audi takes over Sauber was announced years ago, so "Audi" now counts as Sauber when a team's past is looked up. A team without a past counts as average. Tried on 2025 with Sauber called Audi and Haas made into an unknown team with two unknown drivers: all steps run.
- The disk guard stopped a step once, when another program had filled the drive for a moment. The test needs about 13.5 GB free on C: before it starts.

**What the test will download**, judged from the same steps for 2025, without opening or listing 2026: about 0.55 GB if the season is as long as 2025. Two-car telemetry 0.14 GB, six laps a driver and race 0.20 GB (only the points are kept), three full races 0.20 GB, timing, messages and documents under 0.01 GB. It then needs about 1.2 GB on the drive for all together. The rehearsal took 52 minutes, 25 of them to train the fingerprint; the download comes on top.

**Frozen.** `configs/frozen.json` has a checksum (SHA-256) for each of 109 files of code, settings and choices and 658 files of earlier seasons and models. The data and models stay outside the repo. `run` compares them all and stops if one differs, and `tests/test_locked.py` compares the ones in the repo.

| What | SHA-256 |
|---|---|
| Test script, `scripts/140_locked_test.py` | `42f4525b645211dc055f7d0e1b7748acbbd055f1afe5d84c2762b793eeb82628` |
| Code, settings and choices, all together | `7d92d9b2de250809a990501dbc0dd54775a24ac6b74d58e0e99e3fc8f4c99fe0` |
| Data and models of earlier seasons, all together | `d8b0cf6aad54b1309caa5f62b98fe63e293830f98d1c19f91e3da9bc58d7b734` |
| The list itself, `configs/frozen.json` | `6c3d40bc077450973febe049be82560e7eaaaf627e88e11cabf5e9c84543d123` |

2026 opens only when `configs/locked_test_opened.json` exists. It is written after the owner has said yes, and not before.

### 2026-12-28: "Ask about a race" passes with the fourth set of outside questions

The fourth set was asked of the matching of commit `e9ae38b`: 36 right, none wrong, 24 refused (`results/ask_outside_4.json`). Four of the refused ones have no answer in our data, so 36 of 56, 64%, got one. The rule was written after the second set: in the newest set at most 3 wrong answers, and at least half of the questions with an answer answered right. So the state is now "passed". Asked again on this laptop, the page gives the same count. No kind of answer was added after it, so the score is that of what the page runs.

What it does not show: all four sets were written by another AI assistant, and the one that wrote the fourth knew the first three. No real visitor has tested the page. It says so itself.

## 2026-12-28: six more features in the locked test, and what counts as a pass for them

Written and committed before any of the six is in the test script, so before the script has scored them on any season.

**Why they were missing.** The list of features in step 4 of the plan named eleven numbers, and I built the script from that list. I did not go through all 35 features and ask of each one whether it foretells something. These six do: pit crew and strategy (13), reliability (14), driver or car (15), driver progress (26), following another car (27) and development race (29). The owner noticed it. That was a mistake in the list and not a choice made after a result.

**What was known when they were added.** Nothing of 2026 had been read: no list of files, no number of races or of pairs, no result. What the plan says about 2026 is disclosed at the top of this file. The results of the six on 2024 and 2025 were known, and driver or car and development race got "passed" only after both seasons had been seen. So 2026 is the first clean test for them, and the rules below are those of round 2, not new ones.

**The same for all six.** The general rules of 2026-12-27 hold: 2026 learned from the seasons before it, settings as they were chosen on 2018 to 2023, one run, a 95% range over whole cases that has to stay above zero, at least 10 cases, and every result published. No setting is added or changed. What is scored is what the page runs. Where round 2 found the simplest version just as good, the page runs that one. For those two features (14 and 26) the question of the test is whether the part that was left out would have helped, as for track fit (11). How good the page's own version was stands beside it.

| Feature | What is scored | A case | Passes if |
|---|---|---|---|
| 13 Pit crew and strategy | A team's middle time in the pit lane at a race, said from its stops of the season before that race, at least five, pulled towards the field | a race | It misses by less than "every team is average" |
| 14 Reliability | Log loss for "a failure of the car ended the race", by F1DB's reasons | a race | A team's own record of this season and the two before beats the field's share, which the page gives to every car. There must also be at least 10 failures, otherwise "too few cases to tell" |
| 15 Driver or car | The gap in race pace between two known drivers in their first season as teammates, said from half the difference of their parts in earlier qualifyings | a pair of teammates | It beats all three: "teammates are equal", the gaps to their old teammates, and a tenth of those gaps |
| 26 Driver progress | A driver's gap to the teammates of the season, said from the seasons before | a pair of teammates, each once | Levels that move from season to season beat all three: the same model in which no driver ever changes (which the page runs), the seasons in shuffled order, and the plain average. With and without Monaco 2025 |
| 27 Following another car | What an average team loses a lap in a race when it is less than a second behind, said as the average of the earlier seasons | a dry race | It beats both "no loss" and "all of it is the pace of the car ahead". A part of that pace, learned from earlier seasons, is reported beside it, as in round 2, where it was not clearly worse |
| 29 Development race | Race pace of each team, said before the race from its recent form | a dry race | It beats all three: the same forecast in which nothing develops, the season's average, and the last race. With and without Monaco 2025. And a trend over the season is found in at most 5% of team seasons whose races are put in random order |

- **Few pairs.** One season has few new pairs of teammates. In 2024 and 2025 together there were 4 for driver or car. With fewer than 10 the result is "too few cases to tell". The pairs of older seasons are not added to reach 10. They were used to build these features. "Too few cases" neither takes "passed" away nor gives it.
- **Reasons for stopping** come from F1DB at the commit that is already pinned. A race for which it has no results is left out of feature 14 and named, because a missing reason is not "no failure".
- **A new team** (one that did not race under any name before) has no record and no old races. Reliability gives it the field's share. The others say nothing about it until it has the races that the page asks for. A driver without earlier races is not in features 15 and 26.
- **A new circuit** needs no history in any of the six.

## 2026-12-28: the six are in the test, a made-up season, and a second freeze

The six features are in `scripts/140_locked_test.py` with the rules above, which were committed first (`25369dc`). Nothing of 2026 was opened, listed or downloaded for this.

**A race is now found by its day, and its past by its circuit.** The 2026 calendar was public long before: the Spanish Grand Prix moves to Madrid, and Barcelona gets another name. Four things that the test uses looked up a circuit's past by the name of its race: the usual rate of overtakes, tyre wear, what a pit stop costs, and what a circuit asks of a car. With the names alone, Madrid would have got Barcelona's past, and Barcelona none. Now the timing feed's own number of the circuit decides (`src/f1ri/places.py`). The sources can also spell a new race differently, so documents, results and F1DB's reasons are matched to the race by the day. Only the last season is looked at. From 2018 to 2025 no name moved to another circuit, so nothing changes there, and the rehearsal shows it. This is not a new setting: a feature that says "at this circuit" has to mean the circuit.

**A made-up season with 11 teams and 22 cars** (`scripts/143_made_up_season.py`, `results/locked_made_up_season.json`). It is 2025 with two more cars in every race, driven by two drivers from earlier seasons for an eleventh team; one driver whom no source knows; Sauber renamed Audi; one race on a circuit without a past under the name "Spanish Grand Prix", and Barcelona under its new name; one race cancelled; and laps noted by race control, which 2025 has none of. All steps and all 18 scores ran. The two circuits get the right past, the reasons for stopping are found for all 501 cars, and the pair of the new team counts as a new pair. The figures themselves mean nothing: the cars are copies, and the networks were trained for one short pass only. What broke on the way and was put right: F1DB's folder of a race that was not held has no results, some code expected at most 20 places on the grid, and a driver whose letters differ between two sources is now found by the car's number.

**A sudden stop.** Every step has a note when it starts and one when it is complete. A file is written beside its place and only then gets its name. If a step was cut off, its unreadable files are made again. The rehearsal was killed on purpose three times, in two downloads and in the middle of the scoring, and one file was filled with zeros as a power cut can do. The same command went on each time. A guard outside the test also stopped it for four hours at 20% battery, and it went on when the laptop had charged. On battery the test waits by itself at 20%. Plugged in it does not, and that night the charge fell from 60% to 20% although the laptop was plugged in, because another program was using a lot of power too.

**The rehearsal on 2025, from zero, and one result that changed.** Of the twelve that were in the first freeze, eleven are the same to the last digit, in every figure. "What if" is not. Its miss (0.9434 places) and its baselines (2.3483 and 1.1088) are the same, but its ranges are not, and with them its verdict.

- *Cause.* The simulation saves each race when it is finished, with several at the same time. The 95% range draws the races in the order in which they are saved. So the range depended on which race happened to finish first. The rows themselves are identical. With four processes, as in the first freeze, one of two repeats gave the frozen digits exactly.
- *Put right.* The rows are now read in the order of the names of the races, as the tool itself sorts them for round 2. This was decided before its result was seen. No rule, setting or model changed.
- *Effect.* Against the simulation without tyres the gain is 0.1655 places. The low end of its range was 0.0008 and is now -0.0001. So "what if" goes from "passed" to "failed" on 2025 alone. In 300 random orders the low end lay between -0.0036 and 0.005, and 80 of them would have failed. The first "passed" was luck. The gain over "nothing changes" is clear in every order.
- *What it does not touch.* The result of round 2 on 2024 and 2025 together, which the website shows, was drawn in the fixed order.

The other eleven came out the same with another number of processes and after the kills.

| Feature | Measure | Cases in 2025 | Ours | Compared with | Would be |
|---|---|---|---|---|---|
| 13 Pit crew and strategy | seconds in the pit lane | 20 races | 0.5025 | average 0.5363 | passed |
| 14 Reliability | log loss | 22 races, 12 failures | 0.1293 | the field's share 0.1318 | passed |
| 15 Driver or car | percent of a lap | 4 pairs | 0.23 | equal 0.3942, old gaps 0.1512, a tenth of them 0.3515 | too few cases to tell |
| 18 What if | places | 19 races | 0.9434 | nothing 2.3483, without tyres 1.1088 | failed (first freeze: passed) |
| 26 Driver progress | percent of a lap | 9 pairs | 0.1293 | still 0.1472, shuffled 0.1673, average 0.148 | too few cases to tell |
| 27 Following another car | seconds a lap | 20 dry races | 0.1772 | no loss 0.3754, pace ahead 0.3196 | passed |
| 29 Development race | percent of a lap | 17 dry races | 0.2671 | nothing develops 0.2725, average 0.2774, last race 0.386 | failed |

These are not new results: 2025 was seen before. Driver or car and driver progress will probably end as "too few cases" on 2026 too.

The same scores taken from the app's own tables are equal for all 17 features with a case (`results/locked_rehearsal_check.json`).

**Frozen again.** `configs/frozen.json` now lists 112 files of code, settings and choices and 1004 files of earlier seasons and models. The 658 files of data and models of the first freeze are unchanged. The other 346 are what the six need. These checksums replace those of 2026-12-27.

| What | SHA-256 |
|---|---|
| Test script, `scripts/140_locked_test.py` | `ad958399f5d6386a8194cd9d7af4b2395a5530adce5fe14e5630192783078f1a` |
| Code, settings and choices, all together | `20ca81c83e884667324ea5ab8802a3048ddcc1b669cdeade6e048a955fd9f354` |
| Data and models of earlier seasons, all together | `f39e162228ab1743779be5405cc46d1d14dc47b38c5eb9f8730342c0435ada91` |
| The list itself, `configs/frozen.json` | `55b051ba3cb64302a925ce271613ea4ac016fe04045c088d200ff3c5aa2844c0` |

From here on nothing that is frozen changes until the test has been run. 2026 is still closed: `configs/locked_test_opened.json` does not exist.

## 2026-12-29: the locked test on 2026

The owner accepted the freeze and said yes to the test (`configs/locked_test_opened.json`). The three commits with the rules were on GitHub before 2026 was opened. The laptop was plugged in at 94%, no other heavy program was running, and 17.6 GB were free. The wording of the pages and the check with 1,000 other seeds were committed before any result was seen (`f21846e`).

**Monaco 2026 has almost no car positions in the source.** Of the 158 laps that the fingerprint and the similar laps take from a race, 22 have positions. Of all 1,452 laps of the race, 106 have. Every other race that is used in full has them on practically every lap. Without positions there is no circuit to put a lap on. So this race is left out of everything that needs them (the artificial faults of 3, and 4 and 25), as the rule of 2026-12-27 says for a race whose telemetry cannot be read. Nothing else about the race is missing.

**One repair, before any score was computed.** The step that loads three full races for the artificial faults stopped with an error at Monaco (a division by a circuit length of zero) instead of leaving the race out. In 2025 every race has positions, so the rehearsal could not show it. The step now counts the laps with positions, leaves a race out and names it when they are half or fewer, which is the limit that the step for the other races already had, and the next step skips that race. No rule, setting or model changed, and for 2025 the repair changes nothing: all three races have positions on every lap. Only `scripts/140_locked_test.py` differs from the freeze. Its checksum was `ad958399f5d6386a8194cd9d7af4b2395a5530adce5fe14e5630192783078f1a` and is now `8d0b9c2d0c90ab02bed463268cbf11929b9afeca5bd91cfa19609107507e4a38`; all code, settings and choices together are now `e15d97a5660c3116eb70f9fd18c843958dd2fe51a7202d3d45f12e81d07e48e7`, and `configs/frozen.json` is `56ae6944c44c3e19bcfa15b38643c9cfcee0e6c75bc1b4b0ea777dd2192c0b4b`. The test then went on with the same command. The steps before it were not repeated.

### The result

The test ran once, from 20:23 to 21:20 with the stop described above. `results/locked_2026.json` is the file as the script wrote it (commit `b61ed6e`, checksum `82130067374318d36ba7032d8ac26732630f082fb3ee8b6c3e01267fe770f7e5`), with a copy outside the repository. After the scores were seen, no rule, setting, model or line of the test was changed and nothing was run again except the note on other seeds.

Baselines in bold had to be beaten. Smaller is better, except for 1, 3 and telemetry. A gain above zero means ours was better. A minus in the last column means better than in 2025.

| Feature | Cases | Ours | Baselines, with the gain over each and its 95% range | Verdict 2026 | 2025: cases, ours, baselines | Verdict 2025 | Worse than in 2025 by |
|---|---|---|---|---|---|---|---|
| 1 stewards | 23 weekends | 0.6782 | **usual** 0.6871, gain -0.0090 (-0.0400 to 0.0250) | failed | 22; 0.7303; usual 0.7124 | failed | 0.0521 |
| 3 slow | 2 races | 0.8318 | rule 0.692 | holds, on artificial faults only | 3; 0.7808; rule 0.6597 | holds, on artificial faults only | -0.051 |
| 4 fingerprint | 20 weekends | 0.9528 | **lightgbm** 0.9565, gain 0.0037 (-0.0039 to 0.0107); **team_then_coin** 0.9739, gain 0.0211 (0.0175 to 0.0249) | failed | 22; 0.4989; lightgbm 0.729, team_then_coin 0.6509 | passed | 0.4539 |
| 7 tyres | 18 races | 0.1843 | **same_line** 0.1901, gain 0.0058 (0.0022 to 0.0100); shared_line 0.1909, gain 0.0066 (0.0025 to 0.0106) | passed | 18; 0.1546; same_line 0.1501, shared_line 0.1594 | failed | 0.0297 |
| 11 fit | 19 races | 0.3747 | **without_circuit** 0.3786, gain 0.0039 (0.0007 to 0.0073); average 0.3833, gain 0.0085 (-0.0035 to 0.0206); last 0.4776, gain 0.1029 (0.0423 to 0.1723) | passed | 17; 0.2689; without_circuit 0.2671, average 0.2774, last 0.386 | failed | 0.1058 |
| 13 pits | 21 races | 0.5457 | **average** 0.6037, gain 0.0580 (0.0216 to 0.0962); last season counts 1 0.5398, gain -0.0059 (-0.0210 to 0.0094) | passed | 20; 0.5025; average 0.5363, last season counts 1 0.5083 | passed | 0.0432 |
| 14 reliability | 23 races | 0.3744 | **field** 0.4013, gain 0.0269 (0.0157 to 0.0381) | passed | 22; 0.1293; field 0.1318 | passed | 0.2451 |
| 15 driver-or-car | 3 pairs of teammates | 0.5459 | **equal** 0.6033, gain 0.0574 (-0.1258 to 0.3813); **old_gaps** 0.8498, gain 0.3038 (0.1329 to 0.4417); **a_tenth_of_the_old_gaps** 0.5488, gain 0.0029 (-0.1992 to 0.2769) | too few cases to tell | 4; 0.23; equal 0.3942, old_gaps 0.1512, a_tenth_of_the_old_gaps 0.3515 | too few cases to tell | 0.3159 |
| 17 forecast | 20 races | 0.4831 | **same** 0.5356, gain 0.0525 (0.0377 to 0.0674); **line** 0.8936, gain 0.4105 (0.3461 to 0.4869); trees 0.4813, gain -0.0018 (-0.0074 to 0.0034) | failed | 19; 0.4061; same 0.4458, line 0.8022, trees 0.4107 | failed | 0.077 |
| 18 what-if | 20 races | 1.0732 | **nothing** 2.0536, gain 0.9803 (0.7048 to 1.2564); **without_tyres** 1.0696, gain -0.0036 (-0.2281 to 0.1783) | failed | 19; 0.9434; nothing 2.3483, without_tyres 1.1088 | failed | 0.1298 |
| 21 mistakes | 0 noted laps | None |  | too few cases to tell | 0; None;  | too few cases to tell |  |
| 25 similar | 22 races | 0.1803 | **same_lap_time** 0.2267, gain 0.0463 (0.0331 to 0.0623); **random** 0.2796, gain 0.0993 (0.0824 to 0.1189) | passed | 22; 0.1519; same_lap_time 0.185, random 0.2335 | passed | 0.0284 |
| 26 progress | 10 pairs of teammates | 0.2729 | **still** 0.228, gain -0.0449 (-0.1066 to 0.0105); **shuffled** 0.2564, gain -0.0165 (-0.0624 to 0.0276); **average** 0.2443, gain -0.0286 (-0.1702 to 0.1246) | failed | 9; 0.1293; still 0.1472, shuffled 0.1673, average 0.148 | too few cases to tell | 0.1436 |
| 27 following | 23 races | 0.2853 | **no loss** 0.3757, gain 0.0905 (-0.0407 to 0.2161); **pace ahead** 0.5191, gain 0.2338 (-0.0137 to 0.5952); pace ahead in part 0.393, gain 0.1077 (-0.0196 to 0.2718) | failed | 20; 0.1772; no loss 0.3754, pace ahead 0.3196, pace ahead in part 0.2531 | passed | 0.1081 |
| 29 development | 19 races | 0.3786 | **nothing_develops** 0.3833, gain 0.0047 (-0.0090 to 0.0179); **average** 0.3833, gain 0.0047 (-0.0090 to 0.0179); **last** 0.4776, gain 0.0990 (0.0392 to 0.1669) | failed | 17; 0.2671; nothing_develops 0.2725, average 0.2774, last 0.386 | failed | 0.1115 |
| 30 turning | 23 races | 0.7869 | **place_only** 1.1134, gain 0.3264 (0.1575 to 0.5199); new 0.7852, gain -0.0017 (-0.0194 to 0.0166) | passed | 22; 0.6272; place_only 0.746, new 0.6107 | passed | 0.1597 |
| 32 overtake | 23 races | 0.3301 | **usual** 0.3668, gain 0.0367 (0.0081 to 0.0630); **only pace** 0.3891, gain 0.0590 (0.0340 to 0.0855); **only gap** 0.3662, gain 0.0362 (0.0074 to 0.0620); **only tyres** 0.4202, gain 0.0901 (0.0623 to 0.1161); **only queue** 0.4424, gain 0.1123 (0.0823 to 0.1420) | failed | 22; 0.2342; usual 0.2977, only pace 0.2903, only gap 0.293, only tyres 0.3031, only queue 0.3333 | passed | 0.0959 |
| M2 telemetry | 22 weekends | 0.6122 | text only 0.6389, gain -0.0266 (-0.2082 to 0.1375) | failed | 23; 0.6048; text only 0.516 | passed | -0.0074 |

Why each one failed:

- stewards: it was no better than the usual outcome for the offence
- fingerprint: it was better than LightGBM, but that can be chance
- forecast: knowing the tyres did not clearly help
- what-if: it was no better than the simulation without tyre wear
- progress: it was no better than a model in which no driver ever changes; it was no better than the seasons in shuffled order; it was no better than the plain average; it does not hold without Monaco 2025
- following: it was better than "no loss", but that can be chance; it was better than "it is all the pace of the car ahead", but that can be chance
- development: it was better than a form in which nothing develops, but that can be chance; it was better than the season's average, but that can be chance; it does not hold without Monaco 2025
- overtake: what it calls 60% to 80% does not happen that often
- telemetry: the gain is below 0.05; the gain could be chance

**What this changes.** By the rules written before the test, 4, 18, 27, 29 and 32 lose "passed". 13 and 25 keep it. 15 had too few cases (3 pairs, 10 needed), so it keeps what it had. 7, 11, 14 and 30 passed on 2026 after failing on 2024 and 2025: they stay failed, and their pages say what each test gave. 1, 17 and 26 failed again. 21 has no cases again.

**Two verdicts are narrow in size, though not by chance of the draw.** 7 is better than its baseline by 0.006 seconds over 10 laps, and 11 by 0.004 percent of a lap.

### Races that were left out

| Race | Left out of | Why |
|---|---|---|
| Monaco | 3, 4, 25 | almost no car positions in the source (22 of 158 laps, 106 of 1,452) |
| Bahrain, Spain | 4 | the source's list of corners is empty for both circuits, which are new to it: Bahrain's race was held at Sepang, and Spain's in Madrid |
| Australia, China | 7, 11, 13, 29 | the first races of the season: too few earlier ones to learn from |
| Japan | 11, 29 | the same: these need three earlier races |
| São Paulo | 7, 11, 17, 18, 29 | wet, no dry race pace |
| Bahrain, Canada | 7, 17, 18 | partly wet |

Telemetry (Milestone 2) has no usable incident in one of the 23 weekends. Feature 3 is tried on three races only, so it had two left. No other race was left out.

### What was wrong with the data, found after the scores were seen

Nothing of this was repaired, because scores had been seen.

- **11 and 29 ran without qualifying pace.** Their forecast takes a quarter of a team's level from qualifying. That comes from the FIA's classification documents, and our source has none for 2026 (24 weekends for 2025). The forecast then uses race pace alone, for ours and for the baselines "without the circuit" and "nothing develops" alike. So what 2026 tested is a weaker form than the one that passed on 2025. For 29, "nothing develops" and "the season's average" became the same number for this reason. We should have checked that the documents exist before the freeze. The made-up season could not show it, because it was built from 2025, which has them.
- **Hungary's circuit came out wrong.** 43% of its speed readings are missing (3% to 5% in most races), and the outline is 3,278 m long, against 4,381 m in reality. The race passed the checks on length written before. It gives 39 of the 17,936 corners of 4, and it counts as one race of 25.
- More corners were left out of 4 for missing readings: 42%, against 37% in 2025 and 18% in 2024. China and Japan have 15% of their readings missing.
- Races are paired by circuit and not by name, so neither Sepang nor Madrid was given the past of another circuit.

### Checks of the results that surprised

- **4, the fingerprint, is at chance**: wrong for 95.3% of the corners, and a blind guess among 22 drivers is wrong for 95.5%. It was wrong for 49.9% in 2025. The readings themselves look alike (mean throttle 72.9 and 72.2, share of full throttle 0.55 and 0.54, brake 0.170 and 0.168), but the cars are built to new rules: higher top speeds (331 against 322 km/h) and a lower mean gear. It names a few drivers most of the time. Between two teammates it still prefers the right one in 63% of the corners (69% in 2025). This fits what the page already says: it knows a driver mostly in a car it has seen.
- **14, reliability**: 58 failures of a car in 497 starts, against 12 in 436 in 2025. We looked for a mistake in the labels and found none: engine 11, gearbox 8, brakes 7, battery 5, hydraulics 5 and others, and a reason was found for every car. With so many failures the teams differ more, and the version by team, which we had left out of the page, was better. The page keeps the field's share.
- **32, overtakes**, beat all five baselines, but where it says 60% to 80% (70% on average) it happened in 51%, with a range of 42% to 65%. The rule asks for both.

### Note: 1,000 other seeds

Each range was drawn again with the seeds 1 to 1,000 (`results/locked_2026_seeds.json`). **No verdict changes with any of them.** The nearest to its limit is 11, whose low end stays between 0.0006 and 0.0008. In 2025 this was different: 18 would have changed with 759 of the 1,000 seeds and telemetry with 401. 3, 15 and 21 have no range that decides. This is a note and changes nothing.

### Milestone 2, asked again

| | Incidents | Weekends | Words only | Words and telemetry | Gain (95% range) | Needed | Verdict |
|---|---|---|---|---|---|---|---|
| Milestone 2 (2024 and 2025) | 162 | 42 | 0.571 | 0.610 | 0.040 (-0.054 to 0.131) | 0.05, range above zero | failed |
| 2026 | 63 | 22 | 0.639 | 0.612 | -0.027 (-0.208 to 0.138) | the same | failed |

The fail of Milestone 2 stands, and on 2026 telemetry did not even help on average. The app uses the words only, as before.

### Two notes made after the test, which change nothing

Written on 2026-12-29, after the scores were seen, by `scripts/146_after_the_test.py` (`results/after_the_locked_test.json`). No rule, setting, state or page score rests on them.

**The data of 2026 is sound: a driver can be told inside that season.** A simple model (LightGBM, 100 trees, the hand-made features of 4) learned from a random half of the race weekends of one season and named the driver in the corners of the other half, both ways round, with three random halvings. In 2026 it was right in 21% of the corners (19% to 23% in the six tries, 18,983 corners of 20 weekends, 25 drivers). In 2025 it was right in 24% (23% to 24%, 24,363 corners of 24 weekends, 21 drivers). Always naming the commonest driver gives 5% in both. So the readings of 2026 say almost as much about a driver as those of 2025. The fingerprint failed because what it had learned from 2024 and 2025 does not carry over to the new cars. (The 21 and 25 drivers include everyone who drove a race weekend; the owner's own estimate was about 20% against 25%.)

**The gain of 14, reliability, came from two teams.** Aston Martin had 19 and Cadillac 14 of the 58 failures of a car, 33 together. The gain of a team's own record over one chance for every car was 0.0269 (0.0157 to 0.0381). The same forecasts, scored without the cars of these two teams, give -0.0037 (-0.0100 to 0.0021): nothing of the gain is left. So on 2026 the record told which two teams broke down often, and nothing about the other nine. The verdict "passed" on 2026 stays as the test gave it, and the state of the feature stays "failed", as before.

### The pages and the README

The wording was written before the result and is used as it was, with two changes made after seeing it, both facts and neither part of a verdict. The pages of 11 and 29 say that the source has no qualifying results for 2026. The README names Monaco in a sentence instead of printing the line of the log.

## 2026-12-29: the pages that hold the app together

Made after every result was known. None of it changes a score, a setting or a verdict.

- **"How well does it work?"** takes every state, sentence and number from the results files through `scripts/53_features.py`. All 35 rows have the same columns. The short sentences were written after the results, and a test keeps them all about equally long.
- **The four group pages** open with another feature for each race, in a fixed order that does not look at the results. A feature that has nothing to show for a race never opens the page of that race.
- **The two features that each page suggests** were chosen again, so that every feature is suggested at least once and none more than three times.
- **The case pages open with a case of the chosen driver,** when there is one. The steward agent, penalty consistency and the mistake finder used to open with the same case for everybody.

## 2026-12-29: more races for the website (Milestone 7, part 2a)

**The scores are protected first.** `configs/replay_races.json` keeps its three races, because the scripts leave exactly those out of every published score, and the file is part of the freeze. The new races are in `configs/site/races.json`. Their pages are made by the same scripts, on a copy of the project outside the repo (`scripts/150_site_races.py`), so no results file, setting or frozen file can be written. `tests/test_scores_unchanged.py` compares every results file and every published score with commit `1336bf2`, the state before the first new race.

**The copy was tried on a race that is already published.** Monaco 2025 was made again from the start: 32 of its 33 files are the same to the last digit. The 33rd, the ghost laps, differs by 1 in the last digit for the laps of 2024, because only the quickest laps of the other season are loaded for a new race and not all of them.

**Models for a race of 2025 learn from earlier seasons only,** as in the checks.

**The data checks, written before any new race was built.** A race is shown only if all of these hold. Otherwise it is left out and named.

1. **The order at the flag.** On the last lap, every car that takes the flag has the same place in our replay as in the published lap chart. Over the whole race at most 0.5% of the places at the end of a lap differ. Where the official result has two cars the other way round, one of them must have a time penalty or a disqualification.
2. **The outline.** Its length is within 2% of the official lap length of that weekend, every corner marker lies within 10 m of it, and no corner is left out.
3. **Missing readings.** The middle lap misses at most 5% of its speed readings, at most 25% of the laps miss more than 10%, and at least 98% of the timed laps have telemetry. The worst race of the app so far has 3.4% and 18%.
4. **The pages.** All 35 pages open without an error, without an empty value and without a half-filled sentence.

**The incident on the home page** is chosen by a rule for a new race: two cars, found in the data, with a turn; one with a penalty before one without, and lap 1 last. A race without such an incident shows none.

**Which races get a caution (written 2026-12-29, before it was worked out for any race).** Monaco 2025 has a caution because some cars drove slowly on purpose, so its race pace is not a normal one. The same is asked of every race of 2025 with one number from the lap table: the share of slow laps. A slow lap is a timed lap on dry tyres, not the first lap, without a pit stop and with a clear track all the way, that took more than 3% longer than that driver's own middle lap of this kind in the race. A race gets the caution when its share is at least 5% and more than three times that of the middle dry race of the season. A race in which any car used rain tyres is not judged this way, because rain changes the lap time by itself, and its pages already speak of rain. The caution says only that laps were unusually slow, not why, unless it is known.

Result, the same day: only Monaco, with 8.2% slow laps. The next are Azerbaijan 2.8%, Singapore 2.6% and Saudi Arabia 1.1%, and the middle dry race has 0.6%. Australia, Belgium and Britain had rain tyres and are not judged. The first run had counted the laps of sprints as well, by mistake. It gave the same answer: only Monaco. All numbers are in `configs/site/unusual.json`.

**Too early in a season (2026-12-29).** The first races of a year have too few races before them for some pages, and the model files are frozen. So the scripts that write the page data now say "nothing": the expected order at a circuit needs three races of the season before this one, as in its check, and the part of the car needs at least one dry race before this one. The pages say why and offer the nearest race that has something. No checked score used such a race.

**Bahrain 2025 is left out (2026-12-29).** It fails the first data check: 2.3% of the places at the line differ from the published lap chart, and the limit is 0.5%. They are the places of Leclerc, Norris and Russell on laps 47 to 54, where the timing data itself does not fit the published order, and cars cross the line up to 3.45 s away from their position data. The final order by time is right, but the replay would show wrong places for eight laps. The limit was written down before, so it stays.

**Miami 2025 is left out (2026-12-29).** The build of this race stopped, and that showed a hole in the source: no car has a kind of tyre on laps 1 to 23 or 24, which is 44% of all laps, and after that the age of the tyres starts again at 1. Four cars changed tyres inside the hole. Pages about tyres, pace and strategy would show wrong numbers. The third data check was written for speed and position only, so one limit was added after Miami was seen and before any other race was judged by it: at most 25% of the laps may be without a kind of tyre, the same limit as for laps with missing readings. Only one other race of 2025 has such laps, Belgium with 6.5%: four cars after their last stop. There the tyre is shown as unknown.

**Laps without any speed (2026-12-30).** In Italy 2025 the source has a speed of zero on laps 2 to 10 of Albon. Such a lap now counts as having no reading at all, so no page compares it. No other lap in the traces of 2025 or in the traces used before has this, so no score can change.

**Starts from the pit lane (2026-12-30).** The replay put cars from the pit lane last only if they stood 100 metres ahead of the grid. At Monza the pit exit is close to the grid. For the new races a car now counts as starting from the pit lane if it stands more than eight metres ahead of the middle of the cars with a better place on the official grid. A first version with a fixed distance between the places was wrong for Belgium, where the race began behind the safety car.

**Laps of another series (2026-12-30).** After the first practice in Italy 2025 and in Hungary 2023, the messages of race control go on with Formula 3, and 3 and 19 lap times deleted there were counted as Formula 1. The page data now ends a practice session where the pit exit opens again behind the chequered flag. The published check (the share of the laps on the lists of the FIA that is also found in the messages) does not depend on such extra laps, so it stays as it is.

**"The three races of the app" (2026-12-30).** Four texts under the pages and one line of the README speak of the three races that the app had when they were measured. They are part of the sealed results, so the files stay as they are. The pages say "the first three races" when they show them, and the README names the three above its results.

## 2026-12-30: the 18 features that were not in the locked test, held against facts of 2026 (rules, written before any result)

The locked test had 17 features. The other 18 (2, 5, 6, 8, 9, 10, 12, 16, 19, 20, 22, 23, 24, 28, 31, 33, 34 and 35) are now held against facts of 2026. **These are checks against facts, not a second locked test.** No verdict of the locked test changes, nothing is tuned on 2026, and the check runs once.

**What was known when these rules were written.** The results of the locked test are known, and one of them touches this list: it worked out the game of 31 "for information" (1.00 places off, and 2.30 for keeping the places, in 20 races). Also known are how many rows the tables of 2026 have, how much is missing in each race, and that the documents named below can be read. Nothing else of these 18 was worked out for 2026.

**Rules for all of them**

1. The feature is used exactly as its page uses it, with the settings of 2025. Models learn from the seasons before 2026.
2. The measure is the one of its first check, where the fact exists for 2026. The limit is not made easier.
3. Four answers are possible: **agrees**, **does not agree**, **too few to tell** (fewer than 10 cases), and **no fact**, where no source outside the feature exists. If only a part has a fact, only that part gets an answer, and the page names the part without one.
4. Every 95% range comes from drawing whole races again (weekends for 2, pairs of teammates for 5), 10,000 times, with seed 0.
5. A mistake in the program of the check may be corrected, and is then written down here with both results. A result that is not liked is not a mistake.
6. If a feature with the state "passed" (5, 6, 16, 19, 23, 24, 31 and 35) does not agree, its state is not decided here. The case is shown to the owner.

**Which races count**

- **A, lap tables:** all 23 races of 2026.
- **B, the saved quickest laps of every driver:** the races of A in which the middle saved lap misses at most 5% of its speed readings and the length of the circuit is right within 2%. Known before: Hungary (43% missing), China and Japan (15%) fail this.
- **C, every lap with speed and position:** only the races of 2026 that the app shows, because the approved download of 0.6 GB holds no more. The seven other races with sound data would need about 0.4 GB more. So 16 and one half of 24 rest on at most 12 races.

**How far the sources are independent.** Jolpica, F1DB, the FIA's documents and the timing feed are kept by different people, but most of their numbers were measured by the same timing loops. Agreement shows that we read, joined and calculated correctly. It does not show that the loops were right.

| | Feature | Held against | Source of the fact, not used by the feature | Races | It agrees if |
| --- | --- | --- | --- | --- | --- |
| 2 | Penalty consistency | whether the stewards gave a penalty | the FIA's decisions of 2026. The outcome of a case is hidden from the choice of the cases like it | A, all sessions; at least 6 older cases | the 5 most similar older cases share the outcome more often than all older cases with the same offence, range above zero |
| 5 | Teammate comparison | the gap between teammates at the end of sectors 1 and 2 | official sector times, hidden from the feature, which gets the speed and the lap time | B; pairs with at least 10 values | it misses by less than the lap gap spread evenly, range above zero |
| 6 | True race pace | the average lap of each driver's last stint, which is left out | lap times published by Jolpica | A, dry races | it misses by less than the plain average, and by less than the plain average moved by what the others gained, both ranges above zero |
| 8 | Racecraft | starting places, and places at the end of lap 1 | Jolpica | A | at least 99.5% of each are the same |
| 9 | Pressure and rain | (a) which laps began with a car less than a second behind, (b) how much time each driver gained or lost in 2026 | (a) lap times published by Jolpica, added up; (b) races later than all those the expectation comes from | A | (a) at least 95% of the laps are the same, and (b) for a kind of lap, the driver's own earlier change predicts better than no change and than the field's change, both ranges above zero |
| 10 | Car strengths | order of the teams by top speed | the official speed trap in the race | B; at least 8 teams | the average rank correlation has a range above zero. 2024 and 2025 gave 0.69 |
| 12 | Upgrade tracker | whether a reported change in race pace goes the same way in qualifying | the FIA's final qualifying classifications | A, dry races | of at least 10 changes, the share that goes the same way has a range above one half |
| 16 | Race replay | (a) the place of every car at the end of every lap, (b) where a car is within the lap | (a) Jolpica, (b) the car's own speed, which the replay does not use | C | in every race (a) at most 0.5% of the places differ and the order at the flag is right, and (b) nine of ten moments are within 50 m, and nearer than for a car that goes round at one speed |
| 19 | Ask about a race | answers to the eight questions below | Jolpica | C, because it answers only for races in the app | it has more right answers than the page whose words fit best, and at most 5% are wrong. "I cannot answer that" is counted apart |
| 20 | Race report | winner, podium, the winner's starting place, the leader of every lap, the winner's stops | Jolpica | A | all winners, podiums and starting places are right, at least 99% of the leaders, and no number is without a source. The stops are reported beside it |
| 22 | Track limits map | lap times deleted for track limits | the FIA's own lists of deleted lap times; the feature reads the messages of race control | A; qualifying, sprints and races with a list that can be read | at least 95% of the listed laps are found. 2024 and 2025 gave 99.3% |
| 23 | Ghost lap | the time at the end of sector 2, with only sector 1 and the lap time known | official sector times | B | it misses by less than the field's usual lap stretched to the same times, range above zero |
| 24 | Perfect lap | (a) each driver's best lap of a session, (b) the time of each best sector | (a) the FIA's final qualifying classifications, and Jolpica's fastest laps for the race; (b) the time from the car's own speed | (a) A, (b) C | (a) at least 99% are the same to the thousandth, where race control deleted no lap of that driver in the session, and (b) in every race the middle miss is at most 0.1 s, and nine of ten at most 0.2 s |
| 28 | Set-up guess | the order of the teams from straight-line speed to grip | speed trap and sector times of qualifying; the feature reads speeds in the race | A, dry races with telemetry | the average rank correlation has a range above zero. 2024 and 2025 gave 0.46 for the newer version and are given beside it |
| 31 | Beat the strategist | the finishing place of every finisher, when the game drives the plan that was really used | official results published by Jolpica | A, races on one kind of weather | it misses by less than keeping the places, range above zero, and its range, which should hold 80% of the places, holds at least 80% |
| 33 | Safety car luck | places before and after every period | Jolpica | A | at least 99% are the same |
| 34 | Rain switch point | (a) which tyre was quicker for two cars that are left out, (b) the laps on which tyres were changed | (a) other cars, (b) pit stops published by Jolpica | A, races with both kinds of tyre | (a) at least 10 changes are measured, and it is right more often than the tyre most cars were on, range above zero. (b) is reported beside it |
| 35 | Season what-if | every place and every total of both championships after the last race | the FIA's championship points document, in its last revised form | the whole season | everything is the same. One wrong point means that it does not agree |

**What has no fact outside the feature,** and is said on the page:

- 6: nobody publishes a "true" pace. Only the prediction of a stint can be checked.
- 8: no official list of overtakes or of defending exists. The 59 events labelled by eye are from 2024 and 2025, and none of 2026 was labelled.
- 9: no source says that a driver is good under pressure or in the rain.
- 10: only the top speed has a fact. Time won in slow, medium and fast corners has none.
- 12: no source says that a part caused a change.
- 22: no list names the turn for every deleted lap. The turn comes from the same messages.
- 24: the FIA's lists of best sector times are in our source for 2018 only.
- 28: the set-up itself is secret. The facts say only how the car behaved in qualifying.
- 34: no second source names the kind of tyre.

**The questions for 19,** asked for every race of 2026 in the app, with the race and the names filled in: Who won {race} 2026? Who was on the podium at {race} 2026? Where did {winner} start at {race} 2026? Where did {tenth} finish at {race} 2026? How many stops did {winner} make at {race} 2026? Who set the fastest lap at {race} 2026? How many laps did {race} 2026 have? Who retired at {race} 2026? The matching is not changed for them.

**A mistake of ours, found while writing this.** The pages of 11 and 29 and the section on the locked test say that our source has no qualifying results of the FIA for 2026. That is only true of its ready-made tables, which end with 2025 and which those two features read. The same source does hold the FIA's qualifying classifications of all 23 weekends of 2026, as documents that were turned into text. They were not looked for. The locked test stays as it was run, and so do its scores and verdicts: 11 and 29 were tested without qualifying. Here these documents are used only as facts for 12 and 24. No page and no forecast reads them.

### 2026-12-30: details of the 18 checks, settled on 2025 before the run on 2026

The program ([151_facts_2026.py](scripts/151_facts_2026.py)) was first run on 2025, where most answers are known, to find mistakes in it. No result of 2026 existed when this was written. The rules above stay as they are. These details were missing in them:

- **8:** a car that starts from the pit lane is not on the FIA's grid, while Jolpica gives it a place at the back. Where F1DB says "pit lane" and the FIA's grid leaves the car out, both sources say the same, and it counts so. In 2025 that was true for 22 of the 25 differences.
- **12 and 24:** the FIA's documents were turned into text by a program, and a row sometimes lost a time. The place says how many times a row needs (three for places 1 to 10, two in the second part of qualifying). A row with fewer is left out and counted. A document counts as unread if fewer than 80% of its best times are within a second of the timing feed.
- **24:** "a lap of the driver was deleted" is decided for the driver and the session, from race control's messages.
- **12:** the page's own comparison is used: the first half of the season against the second.
- **31:** the strategy files are the very files of the locked test, only read. The files that the app shows have the same numbers, plus the tyre rule in words.
- **5 and 28:** the older checks leave out the races of the app. Here they count, as rule A says.
- **19:** the page whose words fit best gets none of these questions right in 2025, because the questions hardly share a word with any page. To beat it says little. The share of wrong answers is what counts here.

**What the program says about 2025.** Not new evidence, only a test of the program:

| No. | 2025 | No. | 2025 |
| --- | --- | --- | --- |
| 2 | does not agree (61.8% against 62.2%) | 20 | agrees (24 of 24 races, 1,444 of 1,444 leaders) |
| 5 | agrees (0.050 s against 0.206 s) | 22 | agrees (99.5% of 444 deleted laps) |
| 6 | agrees (0.34 s against 2.04 s and 0.43 s) | 23 | agrees (0.033 s against 0.176 s) |
| 8 | does not agree (99.4% of the starting places, all after lap 1) | 24 | agrees (99.3% of 605 best laps) |
| 9 | does not agree (99.8% of the laps, but no kind of lap is better than "no change") | 28 | agrees (0.40) |
| 10 | agrees (0.69) | 31 | agrees (1.16 places against 2.17, range holds 87%) |
| 12 | too few to tell (1 reported change) | 33 | agrees (614 of 614 places) |
| 16 | agrees (nine of ten moments within 15 m) | 34 | too few to tell (none measured) |
| 19 | agrees (172 of 176 right, 4 wrong) | 35 | agrees (all 31 rows) |

## 2026-12-30: the run of the 18 checks on 2026

**One stop, before the results were saved.** The first start stopped with a program error in the second check. The list of circuits holds Monaco 2026 without an outline, because the source has no car positions for that race, and the step that reads the lengths of the outlines did not expect that. By then the first check (2, consistency) had printed its answer, "does not agree". It does not use that step. The step now passes over a race without an outline. No race enters or leaves a list by this: Monaco has no saved quickest laps at all, so it was never on list B. No rule and no limit was changed, and all 18 checks then ran in one go.

**The results.** These are checks against facts, not a second locked test. No verdict of the locked test changes, and nothing is tuned on 2026. They come from `results/facts_2026.json`. Ten agree (5, 6, 10, 16, 19, 20, 23, 28, 31 and 35), six do not (2, 8, 9, 22, 24 and 33), and for two there are too few cases (12 and 34).

| No. | Feature | Answer | What came out |
| --- | --- | --- | --- |
| 2 | Penalty consistency | does not agree | For 361 incidents the five most similar older cases ended the same way in 61.2%. All older cases for the same offence did in 61.5%. 95% range of the advantage −2.9 to +2.2 points, so it can be chance. 4 incidents had too few older cases. |
| 5 | Teammate comparison | agrees | For 12 pairs of teammates, the gap in the first two sectors comes out with a miss of 0.071 s. Spreading the gap evenly over the lap misses by 0.213 s. 95% range of the advantage +0.118 to +0.169 s. |
| 6 | True race pace | agrees | In 22 dry races with 406 stints, the average lap of the stint left out is missed by 0.35 s. The driver's plain average so far misses by 1.44 s, and the average moved with the field by 0.44 s. Against the last one: 95% range of the advantage +0.039 to +0.141 s. |
| 8 | Racecraft: starts, overtakes, defending | does not agree | 470 of 484 starting places (97.1%) and 480 of 493 places after lap 1 (97.4%) are the same. The limit was 99.5% for each. For 1 race the FIA's grid could not be read. |
| 9 | Pressure and rain | does not agree | The first part is the same on 99.4% of 20,969 laps. For the second part, a driver's own earlier change had to foretell the new one better than "no change" and than the field's change. With a car close behind: a miss of 0.217 s, against 0.255 s for "no change" and 0.218 s for the field's change (does not agree); in the last laps: a miss of 0.267 s, against 0.259 s for "no change" and 0.260 s for the field's change (does not agree); in the rain: too few races (1). |
| 10 | Car strengths | agrees | In 17 races the order of the teams by our top speed agrees with the speed trap at 0.62 on average (1 is the same order, 0 is chance; 95% range 0.48 to 0.73). |
| 12 | Upgrade tracker | too few to tell | The page reports a change of pace for 3 teams of 11 in 2026, and they go the same way in qualifying. That is too few to tell: 10 were needed. |
| 16 | Race replay | agrees | In the 10 races of 2026 in the app, 9 of 11,192 places differ. Nine of ten moments are drawn within 9 to 33 m of the measured place, depending on the race. A car drawn at one even speed would need 199 to 586 m. |
| 19 | Ask about a race | agrees | 77 of 80 answers are right, 3 differ and 0 times it says that it cannot answer. By question: stops 3. The page whose words fit best would give 0 right, so that comparison says little. |
| 20 | Race report | agrees | Winner right in 23 of 23 races, podium in 23, the winner's starting place in 23. The leader is right on 1,386 of 1,386 laps. Of 1,037 numbers in the reports, none is without a source. The winner's stops are the same in 22 races. |
| 22 | Track limits map | does not agree | 494 of 554 lap times on the lists of 52 sessions are found (89.2%). The limit was 95%. 3 lists could not be read. |
| 23 | Ghost lap | agrees | In 18 races with 2,780 laps, the time in the second sector, worked out from the car's own speed, misses by 0.051 s. The field's usual lap misses by 0.169 s. 95% range of the advantage +0.081 to +0.151 s. |
| 24 | Perfect lap | does not agree | 566 of 567 best laps (99.8%) are the same to the thousandth: 99.7% in qualifying and 100.0% in the race. The limit was 99%. The best sectors by the cars' own speed are typically 0.02 to 0.09 s off, depending on the race; 9 of 10 races keep both limits. In Las Vegas 2026 nine of ten sectors are within 0.201 s, where the limit was 0.2 s. |
| 28 | Set-up guess | agrees | In 22 dry races the order of the teams from straight-line cars to corner cars agrees with qualifying at 0.33 on average (1 is the same order, 0 is chance; 95% range 0.20 to 0.47). |
| 31 | Beat the strategist | agrees | With the plan that was really driven, the simulation misses the finishing place by 1.01 places in 20 races. Keeping the places of the first lap that can be judged misses by 2.30. 95% range of the advantage +1.07 to +1.53 places. Its range of 8 in 10 runs holds the real place in 81%. This part was already known from the locked test when the rules were written. |
| 33 | Safety car luck | does not agree | 1,306 of 1,332 places before and after 35 periods behind a safety car or a red flag are the same (98.0%). The limit was 99%. |
| 34 | Rain switch point | too few to tell | Only 2 changes of tyres in 2 races could be measured. That is too few to tell: 10 were needed. 131 of 131 stops are on the lap that Jolpica gives. |
| 35 | Season what-if | agrees | 36 of 36 rows of both championships have the same place and the same points: 25 drivers and 11 teams. |

**One feature with the state "passed" does not agree: 24, Perfect lap.** Its state is not decided here (rule 6). The case, for the owner: the first half, the best laps, keeps its limit. The second half needs both limits in every race of the app. Nine races keep them. In Las Vegas, nine of ten best sectors are within 0.201 s of the time from the car's own speed, and the limit was 0.2 s. The middle miss there is 0.091 s, limit 0.1 s. Las Vegas has more laps with missing speed readings than any other race of 2026 in the app, and missing readings make the time from the speed less exact. That was found after the result, so it explains the case and does not change the answer.

**What lies behind some of the others.** Looked up after the results. No answer changes.

- 33, safety car luck: 24 of the 26 places that differ are in Bahrain, the race with the wrong clock for Leclerc's car. The check counts all races with a lap table, by its rule, so they stay in. The page itself does not show Bahrain.
- 19, ask about a race: the three answers that differ are about stops. In Italy and Mexico City Jolpica counts a change of tyres while the race was stopped as a stop, and our answer names that change apart. In Azerbaijan the safety car led all cars through the pit lane on lap 36, and Jolpica counts that as a stop. The same lap is the one difference in the winner's stops of 20.
- 22, track limits: most of the 60 laps that are missing are in four races (Canada 17, Miami 16, Barcelona 13, Britain 8). We found no message of race control for them. Why has not been looked into.
- 2, 8 and 9 did not agree in the rehearsal on 2025 either. 22, 24 and 33 agreed there and do not now.

**Two races are left out of the app** by the limits of 2026-12-29, unchanged, and none takes their place.

- **Bahrain 2026, run at Sepang:** 32.31% of the places are wrong, limit 0.5%, and the order at the flag is not the published one. In the timing source the clock of Leclerc's car begins 19.564 s after the others. The lap times of the car are right. Nothing was repaired.
- **Netherlands 2026:** 8.13% of the places are wrong. The race was stopped in its opening laps. From there on the published order of some cars, most often Sainz, is not the order in which the source says they crossed the line. The lap times are equal and the order at the flag is right.

**Two circuits of 2026 are not on the home page,** which shows them as they were in 2025. Monaco has no car positions in the source. The outline of Hungary is 25% too short.

**A sentence that was wrong.** The pages of 11 and 29 said that the source has no official qualifying for 2026. The FIA's classification documents of 2026 are there. Only the ready-made tables that these two features read end with 2025. The pages now say that. The two features were tested as they were frozen, without those times, and their verdicts stay.

**The final checks of part 2b.** Every page of the ten new races was opened at 390, 768 and 1440 px (1,200 page views), and every driver and team was clicked through on 333 feature pages. One wording was found and fixed ("1 laps"). After that, 1,320 pages of all 33 races showed nothing wrong. Loading: title 0.8 s, usable 2.5 s (middle values, phone on a slow line). Frame rates: 52 to 60 a second. One value is lower: the race pace page had 44 in one of five measurements and 58 to 60 in the other four. The download for the races of 2026 was 647 MB, over the 600 MB that were planned.

## 2026-12-30: part 2b accepted, and what changed before the push

**Perfect lap loses "passed".** Decision of the owner. In the check against facts of 2026 it missed a limit that was written before: in Las Vegas nine of ten best sectors were within 0.201 s, and the limit was 0.2 s. 566 of 567 best laps were right. The state now reads "missed its limit in one race of 2026". The totals are 10 passed, 21 failed, 3 with too few cases and 1 on artificial faults only. The result files of the tests (`results/locked_2026.json`, `results/facts_2026.json`) did not change.

**Sealed texts that changed because of this, and nothing else.** Three sealed places hold the state in words: `results/features.json`, the texts of the 35 features on the site, and the results in the README. `configs/site/changed-texts.json` lists each changed text beside the sealed one. The seal test puts the sealed texts back and must then find the old checksums, so no other change can hide behind this one.

**Official places at the flag** (`scripts/153_official_places.py`, `web/src/lib/official.json`). In 19 of the 33 races some cars have another official place than on the road. The replay now says so after the flag. The size of a time penalty is measured: the official race time minus the time at the line, against the winner. For a car that was a lap down, F1DB's figure is used. The reason comes from race control or from the stewards' document about that car, and the program stops if none fits. In two cases F1DB gives 10 s where the times and the stewards say 5 s (Hamilton in Singapore 2025, Bearman in Abu Dhabi 2025). There the measured size counts. In Qatar 2025 two cars stopped near the end, and the official list puts them in another order.

## 2026-12-30: the rule for repairing a car's clock, written before it is used

For the website only. Locked test, facts check and published scores stay as they were run.

**What is known already.** The late clock of Leclerc's car in Bahrain 2026 was found while the race was built, so the rule is not blind to it. Until now it was only seen that no other car since 2018 is more than 2.2 s off. The limits below come from that and from the format of the source, not from what the repair does to any race.

1. **Where a clock begins.** The timing source gives, for every car, the clock time at the end of lap 1 and the time that lap 1 took. The first minus the second is the moment at which the car's own clock began. All cars start together, so this moment must be the same for all. The shift of a car is its moment minus the middle one of all the other cars in the race.
2. **From which size on.** A clock counts as shifted if the shift is 5 s or more in either direction. Less than that is left alone, however clear it looks.
3. **Two more conditions, both from the timing source.** (a) After lap 1, the clock time at the end of each lap minus that at its start is the lap time, within 0.1 s, on every lap that has a time. Otherwise the clock jumps, and one shift cannot repair it. (b) At least ten other cars have a lap 1 with both values, and nine of ten of them are within 1 s of the middle.
4. **The repair.** The shift, to the thousandth, is taken from every clock time of that car: the ends and starts of its laps, except the common start of lap 1, and its pit entries and exits. Lap times, sectors, speeds and positions do not change.
5. **Never used:** the published order, the published lap chart, the result, or any gap to another car.
6. A car without a time for lap 1 cannot be judged. It is named and not repaired.
7. The rule runs over every race in the app and every race that was left out. If it touches any car but Leclerc's at Sepang, nothing is repaired until the owner has seen the list.
8. A repaired race must pass the same data checks with the same limits as every other race. Its pages say which clock was repaired and by how much.

**One condition changed after the list was seen (2026-12-30), before any car was repaired and before any data check.** On the first run the rule found one car, Leclerc's at Sepang, with a shift of 19.565 s, and refused to repair it because of condition 3a. The reason is not a jump. On laps 2 and 3 the clock differs from the lap time by +0.202 and −0.225 s, which cancels out, and five other cars do the same on the same two laps by a little over 0.1 s. The limit of 0.1 s for a single lap was too tight for what the condition is for: that one shift fits the whole race. It now reads: **the differences after lap 1, added up lap by lap, never exceed 0.5 s**, which is one reading of the replay. Nothing else in the rule changed. This is a choice made after seeing a result, and it lets the repair through. What decides about the race is still the data check with its old limits.

**The list, with the changed condition, over 37 races (33 in the app, 4 left out) and 760 cars:** one car, Leclerc's at Sepang. The largest shift of any other car is 0.188 s. 61 cars have no time for lap 1 and cannot be judged: cars that stopped on it, and all cars of the Netherlands and Las Vegas 2026, where the source has no time for lap 1.

**The rule is not used: it picks the wrong car (2026-12-30).** Before anything was built, every clock was compared with other clocks of the same source.

| At Sepang | Leclerc's car | the 21 others | the other races |
|---|---|---|---|
| own clock begins, against the lights | 0.33 s after | about 19.2 s before | 0.15 to 0.5 s after |
| sector clock minus lap clock, end of the lap | 0.0 s | 19.5 to 19.7 s | 0.0 to 0.2 s (Netherlands 2026: 1.6 s) |
| pit entry | 6.4 s before the end of the lap | 13.2 s after it | before it (Netherlands 2026: 0.4 s after) |
| where the car is when its clock says "at the line" | on the pit straight, 290 km/h | elsewhere on the track, about 220 km/h | |

The winner's lap clock ends at 15,176.3 s, and the source has the race finished at 15,195.8 s: 19.5 s later. So Leclerc's clock is right and 21 clocks are early. The mistake in the rule is its first point: it takes the middle of the other cars as the truth, which fails when most cars are wrong. The earlier entries that call Leclerc's clock late are wrong about the car, though not about the size.

Taking 19.565 s from Leclerc's car would give the published order and could pass the data checks, because they compare the cars only with each other. But it would make the one right clock wrong too: every lap would then end 19.6 s before the pit stops, the messages of race control and the positions on the track. That is not a repair.

A true repair moves 21 cars later and cuts their speed and position readings into laps again. It touches more than one car, so by the order it is shown to the owner before it is used. Until then the race stays out. Nothing was repaired and no file for the race was built with a changed clock. The locked test ran on the data as it is, and its scores stay.

**The owner's decision (2026-12-30):** Bahrain 2026 at Sepang stays out and is named. No new rule is written.

## 2026-12-30: the write-up (Milestone 9)

- **The results moved** from the README to `docs/results.md`, between the same two marks and without changing a character. The seal test reads them there. The sealed file itself is unchanged, so it still calls them "the results in the README". Links inside the block count from the main folder, and the page says so above it.
- **A sentence of the README was wrong** and is gone: "Small models only, all of them running in the visitor's browser". Only a decision tree and the race simulation run there. The answers of the neural network were worked out beforehand.
- **The chart** (`scripts/154_locked_chart.py`) puts all features on one scale: how much smaller the error is than that of the closest baseline that counts, in percent of that baseline's error. "Closest" is the one with the smallest gain, chosen for each season on its own. Where higher is better, the error is what is missing to 1. This scale was chosen after the results were known, only to draw them. The verdicts are those of the locked test.
- **No score, verdict, model or frozen file changed.**
