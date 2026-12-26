# F1 Race Investigator

An app for investigating past Formula 1 races: incidents, drivers, constructors and strategy. It is being built in the open, one
milestone at a time. Small models only, all of them running in the visitor's browser.

**Status:** the incident table is built, and the first question is answered for now: we could not show that telemetry helps. The shared tables are built and checked. The website has its first two pages, a home page and a race replay, and is not published yet.

Unofficial and non-commercial. Not connected to Formula 1, the FIA or any team.

## The first question

Race control notes an incident before anyone decides on it. Can a model say whether a penalty will follow, and does telemetry help?

Official decision documents look like the obvious input, but their wording gives the answer away. So this project uses them only as labels,
and takes its input from race control messages sent **before** the decision.

## Results so far

These are development numbers from seasons up to 2025. The 2026 season is locked for one final test.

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

### Does telemetry help? We could not show that it does

162 two-car incidents from races and sprints in 2024 and 2025, 71 of them penalised. The plan was committed before the only scoring run.

| Logistic regression | AUC | Brier score, lower is better |
|---|---|---|
| Usual rate for the offence | 0.58 (0.50 to 0.66) | 0.245 |
| Text only | 0.57 (0.48 to 0.66) | 0.246 |
| Telemetry only | 0.61 (0.50 to 0.70) | 0.246 |
| Text plus telemetry | 0.61 (0.52 to 0.70) | 0.248 |

Telemetry added 0.040 AUC (95% interval -0.054 to 0.131). To pass it needed at least 0.050 with an interval above zero, so this is a **fail**. LightGBM, which could not change the result, gave 0.038.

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
| Lap time | 13,026 | 0 | 0 of 11 |
| Position each lap | 13,026 | 0 | 0 of 11 |

The replay has the official order at the end of every lap for 3,712 of 3,712 positions in 3 races. All 24 circuit outlines are within 1.9% of the official length.

### Can a network learn to read telemetry without labels?

A small network (338,213 parameters) filled in hidden parts of 54,652 race laps from 2018 to 2023, without seeing driver, team or season. Tested on 12 other races from those seasons:

| Typical error in speed (km/h) | Network | Straight line | Middle of all laps at that place |
|---|---|---|---|
| 64 m hidden | 3.2 | 7.4 | 7.3 |
| 128 m hidden | 4.4 | 17.3 | 7.3 |
| 256 m hidden | 6.6 | 35.2 | 7.3 |
<!-- /results -->

`penalty` means that the stewards imposed anything on the official list, including a reprimand, warning or fine.
Rules and choices are in [DECISIONS.md](DECISIONS.md), sources and licences in [DATA.md](DATA.md).

## Limits

- Before 2022, most notes do not say what the offence was, and many investigations were never noted first. The steward models are fitted on 2022 onwards.
- Some noted incidents have no outcome that could be matched with certainty. They are left out, not guessed.
- The link samples were read by the AI assistant that wrote the code, not by an independent person.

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
and `43_fingerprint.py` with `settings`, `score` and `pedals` in that order. Its score also runs only once.

The website needs Node 22 or later. Scripts `20` to `31` make and check its data, which is already in `web/public/data`.

```powershell
cd web
npm ci
npm run build
npm run preview
```

How each number is worked out: [docs/how-it-is-worked-out.md](docs/how-it-is-worked-out.md).

## Licence

The code is MIT. The data belongs to its sources.
