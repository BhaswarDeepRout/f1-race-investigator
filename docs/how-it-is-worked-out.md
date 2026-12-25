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

- **Position of a car:** its measured position, matched to the nearest place on the outline, twice a second. Between two readings the car moves evenly. When a car is parked or in the pit lane it is
  shown beside the nearest part of the track.
- **Order and gap at any moment:** the order follows the distance driven. The gap is the time since the car ahead passed the same place.
- **No spoilers:** everything on the replay page is worked out from data up to the replay clock, half a second behind it. A test changes everything after the clock and checks that nothing on the page changes.
- **Cars that stop:** a car's data ends with its last finished lap, because the source has none for a lap that was not finished. The page then says "no data", and "out" once a lap and a half have passed.
