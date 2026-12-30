# Making everything again

The scripts in `scripts/`, in the order in which they run. They were used with Python 3.12 on Windows and fetch about 700 MB at first, and several GB for all features, into a folder outside this repository (see [DATA.md](../DATA.md)).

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

The website needs Node 22.12 or later. Its data is already in `web/public/data`. To make it again, run `20_fetch_races.py`, once more with `--unseen`,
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

How each number is worked out: [how-it-is-worked-out.md](how-it-is-worked-out.md).

The results are written by `08_readme.py` (into [results.md](results.md)), the chart of the README by `154_locked_chart.py`, its pictures by `node tools/readme-pictures.mjs` in `web`, and the README below its header by `155_readme.py`.
