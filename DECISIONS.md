# Decisions

Every rule fixed in advance, and every choice made after seeing a result, with its date.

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

Use two-car incidents in races and sprints, 2024 and 2025 together, each season predicted from earlier ones. Planning had 161 of these.

- **Pass:** text plus telemetry beats text only by at least 0.05 AUC, **and** the 95% interval of the difference (10,000 resamples of whole race weekends) stays above zero.
- **Anything else is a fail.** Do not add features and try again until it passes.

| Result | What happens |
|---|---|
| Pass | The steward agent uses the note, telemetry and past cases. |
| Fail | The steward agent uses the note and past cases only, and the app says that telemetry did not help. It is still finished to the same standard as every other feature. |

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
