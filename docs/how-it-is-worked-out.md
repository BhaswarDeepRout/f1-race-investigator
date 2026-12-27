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

## Laps that can be compared

- **Missing readings:** a lap is offered only if at most 10% of its time has no real speed reading. The limit comes from a test: real patterns of missing readings were copied onto nearly complete laps. Up to 10% missing, nine of ten laps keep their time
  within 0.2 seconds at every place (`results/missing_limit.json`). If a driver's quicker lap is left out, the page says so.
- **Stray readings:** a lap with a change of speed that no car can make (more than 300 km/h lost or 200 gained per second) is not offered either.

## Teammate comparison

- **Shared laps:** the same lap number, both laps clean, on the same kind of tyre. At least 5.
- **Gap:** the middle one of the differences on those laps, with a 95% range from resampling blocks of 5 laps. Sectors use the official times.
- **Corner:** its part of the lap reaches halfway to the neighbouring corners.
- **True race pace beside it:** tyres, fuel and traffic are not taken out of shared laps, so the same pair is also shown in true race pace. The page says so first when the two disagree: they point opposite ways and at least one is clear, or one is clear and the
  other is unsure and less than half as large.

## Car strengths

- **Corner:** 120 m to each side of its slowest point, or halfway to the next corner. Slow is under 120 km/h, medium up to 200, fast above. A numbered bend where the field loses less than 10 km/h belongs to a straight.
- **Clear road:** only clean laps that began more than 2 seconds behind the car ahead. A lap spent behind another car shows that car, not this one.
- **Fair comparison:** each such lap is compared with the middle time of all cars on the same laps of the race, two laps either way, because cars get lighter and the track changes.
- **Result:** the middle of a team's laps, against the average team. At least 10 laps.

## True race pace

- **Method:** one regression a race on clean laps, with each driver, a smooth effect of the lap number, the kind and age of the tyres, and a car less than 1 or 2 seconds ahead at the start of the lap.
- **Fuel:** not published. The effect of the lap number holds fuel burnt off and the track changing together.
- **No effect the wrong way round:** older tyres or a car ahead can never make a car faster. Where laps seem to say so, something else changed, such as the rain, and that effect is set to zero.
- **Range:** from repeating the regression 200 times on resampled blocks of laps.

## Ghost lap

- **Both laps** start together. The place of each car comes from its own speed, exact at the end of each official sector.
- **Lead:** the time between both cars at the place that the car behind has reached.
- **Other season:** the same circuit and layout, with that day's weather and tyres beside it.

## Tyre management

- **Dry races only.** In rain the track changes faster than the tyres, so no wear is shown.
- **Fuel hides wear:** cars get lighter while tyres get older. The effect of fuel and track comes from the whole field in true race pace, and for a driver's own stints from a fit without that driver. It never comes from the stint itself.
- **Field line:** the wear of each kind of tyre with at least 60 clean laps. **Dots:** a driver's clean laps without fuel, track and traffic.
- **What we could not show:** that some drivers wear tyres less than others. A driver's wear so far in a season does not predict the next race, and neither does a second model with a part for the driver and one for the car.

## Tyre-wear forecast

- **Inputs, all known at the end of the lap:** tyre and age, the last laps and their trend, what other cars gained or lost lately, the car ahead, and wear and fuel effect at this circuit in earlier seasons.
- **Model:** LightGBM, learned from the seasons before the race. A ridge regression is nearly as good. The straight trend of the stint is far behind.
- **Range:** 8 of 10 laps, from the model's own misses on the season before, which it had not seen either.

## Pit crew and strategy

- **Time in the pit lane,** from entry to exit. How long a car stood still is not in the source.
- **Normal stops only.** Left out: the first stop after a time or drive-through penalty, a stop within 10 seconds of a teammate's, one more than 10 seconds over the middle stop of the race, and one more than 2.5 seconds under it, which is too quick for new tyres.
- **A team's figure:** its middle stop of the season so far against the middle of each race, pulled towards the field as if there were 16 ordinary stops more.

## "What if they'd pitted earlier?" and beat the strategist

- **One car is simulated, lap by lap,** on top of the real race: pace, tyre wear, the cost of a stop, and the chance of getting past a car. A car that does not get past is held up behind it. Following costs nothing more. All other cars keep their real times.
- **Passing:** how often a car that would have caught another one, and was so much faster on a clear lap, got by at this circuit in earlier seasons. A stop costs less behind the safety car, and nothing during a red flag.
- **Range:** 200 runs with different luck in pace, laps, wear, stops and passing. Both plans get the same luck. The best and the worst tenth are left out.
- **No place for some cars:** the real plan is driven first. If the real result is not within its range, or a range is wider than 6 places, the page says that this car cannot be simulated in this race.
- **Rules:** a dry race needs two kinds of tyre, and Monaco 2025 needed three sets (`configs/tyre_rules.json`). Tyres changed under a red flag count as a new set. Other plans are refused.
- **In the game,** pace, tyres, traffic and stops are judged again after every lap, from laps up to that one and from earlier seasons. A test changes the rest of the race and checks that the page stays the same.
- **Not offered:** races in which both dry-weather and wet-weather tyres were used. The track then decides the pace, and the simulation was worse than assuming that nothing changes.

## Incident pages

- **Steward agent:** (penalties for the offence + 5 × average) ÷ (cases of the offence + 5), from earlier seasons. Between 40% and 60% it says that there is not enough evidence. Similar cases and telemetry are shown, but do not move the number.
- **Similar cases:** same offence, older, from another weekend. The distance adds 1 for another kind of session, 1 for each car more or less, 1 if only one was on the first lap, 0.5 if only one names a turn, 0.25 for each year apart, and for two
  cars with telemetry the average difference of 8 values, each divided by its usual spread.
- **Slow lap:** lap time minus the average of the driver's best 6 clean laps on the same kind of tyre within 12 laps, after taking out fuel and track. From 0.8 s it counts as slow.
- **Facts first:** a pit stop, a flag, rain with a field at least 0.8 s slower, or a car ahead that was within a second at both ends of the lap and at least 0.5 s slower than this car's good laps. Then nothing is guessed.
- **Looks most like:** for other laps, a decision tree of at most 6 questions, learned from artificial faults of 2018 to 2022, says which kind the readings are closest to. Never what the timing data can show or rules out, and only above 50% certainty. Otherwise the page lists what was measured differently.
- **The network and its agent** were compared with the tree in the same set-up and were right less often, so the page no longer uses them. The recipes of the artificial faults are in `src/f1ri/faults.py`.
- **Possible mistake:** one corner, from 200 m before it to 350 m after it, loses at least 0.8 s, more than any corner that is not next to it, and 6 times as much as the driver's good laps differ there. These limits were set on laps of 2018 to 2023 on which race control noted that a car spun or left the track and carried on. When three or more cars stand out on the same lap, none is shown. A car that brakes 20 m earlier than usual may be letting someone by, and is called that.
- **Track limits:** every lap time that race control deleted, once, without those it gave back.

## Driver pages

- **Fingerprint:** the saved answers of the network trained from scratch, the average of three runs, for up to six laps a driver. It reads 64 places of 8 metres: 320 m before a corner to 192 m after it.
- **Similar laps:** from each lap, the middle of all laps within 3 laps of it on the same kind of tyre is taken out. The distance is the root mean square of the difference in speed, every 8 metres. Only laps of other teams, dry with dry and wet with wet.
- **Perfect lap:** the best official time of each sector in one session, added up. Sectors that end or begin in the pit lane are left out, because the pit lane can be shorter than the track.
- **Driver progress:** the difference in true race pace to the teammate, in percent of the lap time. A race counts once. A season's figure is the middle of its races, and its range comes from drawing whole races again. **A driver's own level:** all pairs of teammates since 2018 are solved at once, with one level for each driver (`src/f1ri/levels.py`). Levels that move from season to season were tried and were not clearly better, so the page does not use them. What the seasons before foretell uses nothing later.
- **Pressure:** what true race pace leaves over on laps that began with a car less than a second behind, or on the last 10 laps, against the same driver's other laps of the race. **Rain:** the gap to the teammate on shared laps on tyres for the wet, minus their usual gap in dry races of the season.

## Overtakes, safety cars and turning points

- **A pass, for every page and for the race simulation:** on a lap with a clear track, a car that began the lap behind another one on the same lap crosses the line in front of it. Neither was in the pits, and both finish the lap. A clear road means that the car ahead began the lap more than 2 seconds earlier (`src/f1ri/passing.py`).
- **Not an overtake:** the other car stops within 2 laps or loses at least 5 seconds on that lap, or it is a teammate who loses at least 1 second on it. A lapped car that takes the flag has not stopped.
- **Racecraft, start:** the FIA's starting grid against the order at the end of lap 1, among the cars that finished it. The grid place shown is the FIA's own number, also behind an empty place. **Defending:** laps on a clear track that began with another car less than a second behind, and how many ended with the driver still ahead.
- **Overtake chance:** a logistic regression on the usual rate for that gap and circuit, both cars' pace so far, the gap, tyres, whether the car ahead is held up itself, the first laps and rain tyres. Learned from earlier seasons.
- **Following another car:** what true race pace leaves over on laps that began less than 1 second, or 1 to 2 seconds, behind another car, minus the same on a clear road. At least 5 laps of each kind. Speeds are compared with the driver's clear laps on the same kind of tyre within 10 laps.
- **Safety car luck:** the order at the end of the last lap before a safety car, virtual safety car or red flag, against the order at the end of its last lap, among the cars that ended both. If a car stopped on that last lap, the order one lap later is used for every car. **What a stop costs:** the places lost from the lap before the stop to the end of the lap out of the pits, under a safety car and on a clear track alike. A tyre change under a red flag is free and is not a stop.
- **Turning points:** after each lap, a regression shares 100% between the running cars. It reads gaps, places, pace so far, stops still owed, laps to go and the flag on that lap. A chance that moves by at least 20 points on one lap is a swing. The list of turning points is made after the race: a swing that is at least half undone within two laps is left out, and so is the way back, unless it ends 20 points or more from where the car had been. A test changes every later lap and checks that nothing shown for a lap changes: not the chances, the order, the gaps, the swings or the facts beside them.

## A team over a season

- **Race pace of a team:** the average of its cars' true race pace in percent of the lap time, minus that of the middle team. Below zero is quicker. Races with rain are left out.
- **Kind of circuit:** the share of a lap at full throttle, in slow corners and in fast corners, from the race before at the same circuit.
- **Track fit:** the average of the season so far, in which a race 4 races ago counts half, and a quarter of which comes from the qualifyings in the same way. Two things about the circuit were tried on top: a regression on its kind, and what a team gained at the same circuit in earlier years. Both made the forecast slightly worse on unseen races, so they are not used.
- **Upgrade tracker:** the kind of circuit is taken out first, team by team. Every split of a team's dry races into before and after is tried, with at least 4 races on each side and 12 in all. A change is reported if at most 4% of 2,000 random orders of the same races show one as clear. The race it began at could not be found better than by taking the middle of the season, judged by qualifying. So the page compares the second half of the dry races with the first and names no race. This is made after the season, from all its races.
- **Declared parts:** short part names from the FIA's car presentation documents of 2024 and 2025, with a link to each document. They do not enter the search for a change.
- **Development race:** the order after each race is that of the level described under track fit, without the circuit. It is checked by what it says about the next race. The trend is a line through the pace over the season, tested like the changes above.
- **Set-up guess:** the speed on straights and the speed in corners, each against the middle team. Their difference was the guess of round 1. It says no more than the straights alone, so the page shows only the two speeds. Only laps on a clear road, at least 4 a team, in dry races. The speed trap is never read by the page, only by its check.
- **Reliability:** the share of starts that a failure of the car ended, over this season so far and the two before. The reasons are F1DB's, sorted by their words: contact comes first, then punctures, illness and an empty tank, then parts of the car. What fits none of them stays unknown. Every car gets the average of all teams as its chance, because the teams' own records foretold no better. A team's record is shown with its exact range. A car that was disqualified or did not start has not stopped.

## The last five pages

- **Driver or car:** qualifying laps since 2018 are split into a driver's part, a car's part for that season, how the two suit each other, the team's day and the rest. Each part is pulled towards zero by as much as such parts usually vary. Half of a driver's part is believed. The car's part is what is left of its race pace this season once its drivers' parts are taken out. Only sessions before the race shown are used. Teammates and drivers who changed teams are the only links that tell a driver from a car, and the page counts them. The range of a driver holds the error of the calculation and how far seasons between new teammates usually land from it (0.25% for a pair, from 2019 to 2023). If it includes the usual driver, the page says that the driver "cannot be told apart". The fingerprint is not used.
- **Rain switch point:** the lap from which most cars were on another kind of tyre, and the middle lap times on both from 8 laps before to 8 after. Laps with a flag, a stop or a car less than one second ahead are left out. It needs 5 laps and 3 cars on each kind of tyre, and both kinds on at least 2 laps. A calculation of our own, which takes out drivers and lets the difference move from lap to lap, said which tyre was quicker only slightly more often than "the tyre of most cars". That can be chance, so the page does not use it.
- **Season what-if:** finishing places from [F1DB](https://github.com/f1db/f1db) and the points rules of each season, which the page lists. Equal points are decided by wins, then second places, and so on. The totals are compared with the FIA's points documents, which the calculation never reads.
- **Ask about a race:** the words of a question are matched with 53 kinds of answers, a race and drivers or a team. Small spelling mistakes are allowed. Every kind lists the words that it uses. If another word is left over, except grammar, the question is refused, and the page suggests the three closest questions that have an answer, for the same driver, team and race. A driver who did not start gets no start, stop or lap. An answer is read from the file of the page it links to. Everything runs in the browser, and no question is sent anywhere.
- **Race report:** fixed sentence patterns with gaps. Every number, name and lap in a gap carries the place in a saved file it was read from, and a test reads it again. A pattern itself may hold no number and no name of a driver or team.
