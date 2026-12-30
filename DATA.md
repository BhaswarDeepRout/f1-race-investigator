# Data

No raw data, FIA document or document text is stored in this repository. The scripts fetch what they need into a folder outside it
(`f1data` in your home folder, or the folder named in the `F1DATA` environment variable).

## Sources

| Source | Used for | Licence file found |
|---|---|---|
| [TracingInsights/2018](https://github.com/TracingInsights/2018) | Race control messages, sessions, telemetry | MIT and Apache-2.0 |
| TracingInsights/2019 to 2024 | Same | MIT |
| TracingInsights/2025 and 2026 | Same | Apache-2.0 |
| [TracingInsights/DDocs](https://github.com/TracingInsights/DDocs) | FIA decision documents as text: **labels only, read locally, not republished** | None found |
| [Jolpica](https://github.com/jolpica/jolpica-f1) | Published lap times, positions on every lap and results: **checks only, kept outside this repository** | CC BY-NC-SA 4.0 |
| [F1DB](https://github.com/f1db/f1db) | Finishing places, starting places, laps, fastest laps and reasons for stopping, 2018 to 2026: the season what-if and the race report | CC BY 4.0 |
| [fia.com documents](https://www.fia.com/documents) | The original of each decision. Linked, never hosted | Site terms: personal, non-commercial use with credit |

Thanks to TracingInsights and F1DB for collecting and sharing this data.

## Pinned commits

The commits are in `configs/data.json`. All of them could be fetched on 25 December 2026.

The plan listed the commits of 2023 and 2025 the wrong way round: `e2cfc1bd…` belongs to the 2023 repo and `bace43f9…` to the 2025 repo.
Each exists only in the repo named here, so nothing was replaced by a newer version.

## What the data is like

- **Message times are in UTC**, as full dates. (The plan expected seconds from the start of the session.) `session_info.json` gives each
  session's offset from UTC, which is needed because FIA documents use local track time.
- Telemetry has about 7.5 rows a second. Car data and position data arrive separately, at roughly half that rate each, and the gaps between
  them are filled by interpolation. It cannot show light contact or centimetres of space.
- **Positions lie on one line.** In all six races looked at (2019 to 2025), half of the car positions are within about 0.1 m of one line around the track. So they show where on the lap a car is, but not
  where on the track's width. Speed and position clocks can also be apart: about 0.1 seconds, and almost half a second in the 2019 German race.
- **Frozen speeds.** Sometimes the source repeats an old speed and then jumps. The rule that finds them is in `docs/how-it-is-worked-out.md`.
- **Stray speeds.** Now and then one reading is impossible, for example 131, 220 and 86 km/h within half a second under braking. Laps with one are not compared.
- **Six races have full telemetry for the checks:** the first three of the app, and the same circuits in the other of the seasons 2024 and 2025, which are used for checks and as ghosts (`configs/check_races.json`).
- Fields are the same in every season from 2018 to 2025. A driver has no file for a lap that was not completed, so the lap of a crash is
  sometimes missing.
- The document repo has no documents for the 2021 Styrian Grand Prix. There are no race control files for the 2018 Australian Grand Prix, and no telemetry for the 2018 Bahrain Grand Prix.
- Some documents are only partly turned into text. Ones without a readable decision are not used.
- **Links to FIA documents.** The app links to fia.com where the document was found under its usual address, which worked for every document it needs up to 2024 and for few of 2025. The others link to the copy in the document repo, and the app says so.
- **Deleted lap times** come from race control messages, which name car, turn and time from 2020. The FIA's own lists are read only to check them.
- **The positions in the lap data are not an official source.** FastF1 works them out from the same finishing times that we use. So the order of the cars is checked against the positions that Jolpica publishes, never against that column.
- **Starting grids** are the FIA's own documents, from the document repo, for 2020 to 2026. Only car numbers and places are read from them. A car that starts from the pit lane has no place.
- **2026 was locked until the test on it had run,** on 29 December 2026. Since then its races may be shown. No model learns from it, and no setting was chosen on it.
- **The ready-made tables of official qualifying times end with 2025.** For 2026 the source has the FIA's qualifying classifications only as documents. They are read as facts for two checks, and no page uses them.
- **Bahrain 2026 was run at Sepang in Malaysia,** and Spain 2026 in Madrid. For both circuits the source has no list of corners. Their corners have our own letters.
- **The lap clocks of Bahrain 2026 do not agree.** This race was run at Sepang. The lap clocks of 21 of its 22 cars are 19.6 seconds early. Only the clock of Charles Leclerc's car fits the start, the sector clocks, the pit times, the position on the track and the chequered flag. (Until 30 December 2026 this text said the opposite, that Leclerc's clock was late.) The lap times are right. The replay would show wrong places, so this race is not in the app.
