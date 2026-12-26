# How it is worked out

One short note for every calculation in the shared tables and the replay. The code is in `src/f1ri/tables.py`, `circuit.py` and `replay.py`, and each has unit tests.
The checks against official data are in `results/table_checks.json`, with every mismatch in `results/table_mismatches.csv`.

## Shared tables

- **Finished lap:** a lap with a lap time. The first lap of a sprint has no published time, so there a third sector time or a position is enough. The last row of a car that
  stopped is a lap it never finished, and is not counted.
- **Clean lap:** a finished lap that is not the first lap, has no pit stop, saw no yellow flag, safety car, virtual safety car or red flag anywhere on the track, and is not more
  than 7% slower than the driver's usual lap in that stint. For any other lap the first reason why is kept.
- **Stint:** laps on one set of tyres. It ends when the compound changes or the tyre age starts again, not when a car only drives through the pit lane.
- **Pit stop:** time from the pit lane entry to the pit lane exit. It includes driving through the pit lane, so it is longer than the time the car stands still. Visits without a tyre change,
  behind the safety car or during a red flag are marked and kept apart.
- **Gap:** difference between the times at which two cars crossed the line at the end of the same lap.
- **Position change:** two cars whose order swapped between the end of one lap and the next. The cause is a pit stop if either car was on a lap into or out of the pits, otherwise the safety car or
  red flag if there was one, otherwise "on track".
- **Weather:** the latest reading at the end of the lap, never a later one.
- **Result:** most laps first, then who crossed the line first. Time penalties and disqualifications after the race are not included.
- **Number of laps:** every middle value is shown with the number of laps behind it, and hidden below three laps.

## Circuits

- **Outline:** the average of the real position readings of the 40 fastest clean laps of that race weekend, in 800 short stretches. It is the line the cars drove, so it is 0.5% to 2% shorter than
  the official length, which is measured along the middle of the track.
- **Official length:** average speed times lap time of the fastest laps in the FIA tables. It counts only when at least five drivers agree to the metre.
- **Corner numbers:** published corner positions, used only if they are within 20 m of that weekend's outline.
- **Corner times:** the lap is split halfway between neighbouring corners. The parts add up to the lap time.

## Replay

- **Position of a car:** its measured position, matched to the nearest place on the outline, twice a second. When a car is parked or in the pit lane it is shown beside the nearest part of the
  track.
- **Order and gap at any moment:** the order follows the distance driven. The gap is the time since the car ahead passed the same place. Both use the positions as they are.
- **Drawing the cars:** positions arrive unevenly, so a car drawn straight from them surges. For drawing only, each car's distance is lightly smoothed (the average of five readings, weighted 1, 2, 3, 2, 1) and
  follows a curve between readings that never goes backwards. The effect is measured in `results/drawing_checks.json`.
- **No spoilers:** the race is shown two seconds behind the replay clock. Smoothing and the curve need readings up to two seconds after the moment shown, so nothing later than the clock is used. A test
  changes everything after the clock and checks that nothing on the page changes, including the drawn cars.
- **Cars that stop:** a car's data ends with its last finished lap, because the source has none for a lap that was not finished. The page then says "no data", and "out" once a lap and a half have passed.

## Two laps compared

- **Place on the lap:** from the car's own speed, which is smoother than its measured position, and then shifted slightly so that it reaches the end of each sector exactly at the official sector time.
- **Time lost so far:** the difference between the times at which both cars reached the same place. It is exact at the end of each sector. `results/trace_checks.json` shows how far the saved files are from the
  source, and how far the time at the end of sector 2 is off when that sector time is left out. The first lap is not compared, because it starts from a standstill.
- **Saved files:** 512 speeds a lap, each stored on its own as a 16-bit number in steps of 0.1 km/h. A test unpacks every saved lap with the website's own code and compares it with the source.
- **Missing speed readings:** the source fills holes with a straight line. Holes over 0.6 seconds are marked on the chart, and nobody is called faster there. From 1.8 seconds, or 1.2 where the speed falls by 30 km/h or
  more, the speed is worked out from the measured positions instead. A test on hidden real readings shows that this is better only for long holes (`results/speed_holes.json`).
- **Frozen speed readings:** sometimes the source repeats an old speed and then jumps, for example 311 and then 147 km/h. A repeat of at least 0.3 seconds counts as missing when one of these is true:
  1. no new message came from the car (the engine speed is repeated too, or the throttle reads above 100%), and the next speed differs by at least 8 km/h or nothing came for 2 seconds;
  2. the driver was off the throttle or braking for at least 0.2 seconds of it, and the next speed is at least 8 km/h lower;
  3. the next speed is further away than a car can brake (200 km/h per second) or accelerate (120).

  Anything else, such as top speed or the pit lane limit, is kept. `results/frozen_readings.json` compares the rule with measured positions, which it never uses. It was written on the three replay races. Three older races
  were used only as a check. They were looked at more than once, because the first look showed that speed and position clocks can be apart, by almost half a second in the 2019 race. That is now corrected in the check.
- **Corner groups:** neighbouring corners, cut at the longest straights.
- **Line colours:** the team colours. If two are hard to tell apart, also for people who are colour-blind, the second driver gets another colour and the label says so.

## Helmets, plates and cars

Original drawings in our own colours for each team (`configs/teams.json`). Names, numbers and teams come from the timing data of that season (`web/src/lib/grid.json`). No real helmet, logo or photo is used.

## Telemetry network and driver fingerprint

- **Points:** one every 8 m along the lap, with speed, throttle, brake, gear, engine speed and how the track turns. Frozen or missing readings stay marked as missing and are never filled in.
- **Learning without labels:** parts of a window are hidden and the network fills them in. It never sees the driver, team, season or car number.
- **One corner:** 320 m before it to 192 m after it. Six clean laps for each driver and race. A corner with any missing reading is left out, which costs more corners in 2025 than in other seasons.
- **Fair seasons:** 2024 is learned from 2022 and 2023, and 2025 from 2023 and 2024. New drivers are left out, because nothing was there to learn them from.
- **Teammates:** the share of corners where the real driver gets a higher chance than the teammate. 50% is chance.
- **What it does not show:** the car's gearing and sensors give the team away, and set-up differs between teammates. It knows a driver in a familiar car, not a driving style: a newcomer is usually taken for the driver who was already there.
