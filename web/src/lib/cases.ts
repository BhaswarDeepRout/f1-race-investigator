/** The words of the five incident pages. All filled in by code. Nothing here comes from an FIA document, and nobody is ever called wrong. */
import type { Car, Facts, Limits, Mistake, Mistakes, Outcome, PastCase, Slow, SlowLap, StewardCase, Stewards } from "./data";
import { list, secs } from "./say";

type Name = (code: string) => string;
const pct = (v: number) => `${Math.round(v * 100)}%`;
export const OFFENCE: Record<string, string> = {
  collision: "causing a collision", impeding: "impeding another car", "not named": "an offence that the note does not name", max_delta: "driving too slowly between the safety car lines", advantage: "leaving the track and gaining an advantage",
  forcing_off: "forcing another car off the track", unsafe_release: "an unsafe release", yellow_flag: "yellow flags", track_limits: "track limits", safety_car: "driving behind the safety car", pit_speed: "speeding in the pit lane",
  start: "the start procedure", instructions: "not following the race director's instructions", escape_road: "how the car came back from an escape road", erratic: "erratic driving", practice_start: "a practice start",
  unsafe_condition: "a car in an unsafe condition", rejoin: "rejoining the track", pit_procedure: "the pit lane procedure", red_flag: "red flags", moving: "moving under braking", pit_line: "crossing the pit lane line",
  blue_flag: "blue flags", weighing: "the weighing procedure",
};
export const OUTCOME: Record<string, string> = {
  none: "no further action", time_5: "a 5-second penalty", time_10: "a 10-second penalty", reprimand: "a reprimand", grid: "a grid penalty", fine: "a fine", warning: "a warning",
  drive_through_or_heavier: "a drive-through penalty or more", lap_deleted: "a deleted lap",
};
export const offence = (key: string) => OFFENCE[key] ?? OFFENCE["not named"];
export const outcome = (o: Outcome) => OUTCOME[o.outcome] ?? (o.penalty ? "a penalty" : OUTCOME.none);
/** Which car got the penalty, only when the source shows it. Nothing for a single car or without a penalty. */
export function whoSay(o: Outcome & { cars: Car[] }, last?: Name): string {
  if (!o.penalty || o.cars.length < 2) return "";
  return o.who?.length ? `for ${list(o.who.map((c) => carName(c, last)))}` : "";
}
export const unclear = (o: Outcome & { cars: Car[] }) => o.penalty && o.cars.length > 1 && !o.who?.length;
const UNCLEAR = " The source does not make clear which car got it.";
export const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
export const carName = (c: Car, last?: Name) => (c.code ? (last ? last(c.code) : c.code) : `car ${c.n}`);
export const where = (c: { session: string; lap: number | null; turn: string | null }) => [c.session, c.lap && `lap ${c.lap}`, c.turn && `turn ${c.turn}`].filter(Boolean).join(", ");

export type Says = "penalty" | "no penalty" | "not enough evidence";
export function verdict(p: number, [low, high]: [number, number]): Says {
  return p > low && p < high ? "not enough evidence" : p >= high ? "penalty" : "no penalty";
}
const VERDICT: Record<Says, string> = { penalty: "This usually ends in a penalty", "no penalty": "This usually ends without a penalty", "not enough evidence": "There is not enough evidence to lean either way" };

export type Step = { title: string; text: string; chance: number | null };
/** What the agent opens, in order. Only the record of the offence moves its answer. */
export function steps(c: StewardCase, d: Stewards): Step[] {
  const near = c.similar.filter((s) => s.penalty).length, seasons = d.before - 1 > d.first ? `${d.first} to ${d.before - 1}` : `${d.first}`;
  const out: Step[] = [
    { title: "Start with the average", text: `Of ${d.past} noted incidents from ${seasons}, ${pct(d.average)} ended in a penalty.`, chance: d.average },
    { title: "Open the record of the offence", chance: c.chance,
      text: c.known ? `${c.known} of them ${c.known === 1 ? "was" : "were"} for ${offence(c.offence)}, and ${c.known_penalties} ended in a penalty.${c.known < 10 ? " That is few, so the average still counts." : ""}` : `None of them was for ${offence(c.offence)}, so the average stays.` },
    { title: "Look for similar past cases", chance: null,
      text: c.similar.length ? `Of the ${c.similar.length} most similar older ${c.similar.length === 1 ? "case" : "cases"}, ${near} ended in a penalty. This does not move the answer, because on unseen seasons similar cases said no more than the record of the offence.` : "There is no older case for this offence." },
  ];
  if (c.facts) out.push({ title: "Read the telemetry", chance: null, text: `${factsSay(c.facts)} These are facts beside the case, not a reason for any decision.` });
  return out;
}
export function factsSay(f: Facts): string {
  const out: string[] = [];
  if (f.closest !== null) out.push(f.closest >= 50 ? "The two cars were never closer than 50 metres" : `The two cars came within about ${Math.max(5, Math.round(f.closest / 5) * 5)} metres of each other`);
  if (f.gap !== null && Math.abs(f.gap) < 7) out.push(`${out.length ? "were" : "They were"} ${Math.abs(f.gap).toFixed(1)} seconds apart 8 seconds before`);
  const order = f.swapped === null ? "" : f.swapped ? " Their order changed." : " Their order stayed the same.";
  return out.length ? `${out.join(" and ")}.${order}` : "Telemetry gives no clear picture of this moment.";
}
/** Before the visitor has decided, nothing may give the outcome away. */
export function stewardSay(c: StewardCase, d: Stewards, last: Name, shown: boolean): string {
  const who = list(c.cars.map((x) => carName(x, last)));
  if (!shown) return `Race control noted ${who} for ${offence(c.offence)}. What do you say: penalty or no penalty? Then see what usually happens, and what the stewards decided.`;
  const v = verdict(c.chance, d.unsure);
  return `${VERDICT[v]}: the chance is ${pct(c.chance)}, from how earlier incidents for ${offence(c.offence)} ended. The stewards' decision was ${[outcome(c), whoSay(c, last)].filter(Boolean).join(" ")}.${unclear(c) ? UNCLEAR : ""}`;
}
export function consistencySay(c: StewardCase, last: Name): string {
  const who = list(c.cars.map((x) => carName(x, last))), same = c.similar.filter((s) => s.penalty === c.penalty).length;
  const start = `The case of ${who} ended with ${[outcome(c), whoSay(c, last)].filter(Boolean).join(" ")}.${unclear(c) ? UNCLEAR : ""}`;
  if (c.older < 6) return `${start} There ${c.older === 1 ? "is only 1 older case" : `are only ${c.older || "no"} older cases`} for ${offence(c.offence)}, too few to compare.`;
  const all = (c.penalty ? c.older_penalties : c.older - c.older_penalties) / c.older;
  return `${start} Of the ${c.similar.length} most similar older cases, ${same || "none"} ended the same way ${c.penalty ? "with a penalty" : "without a penalty"}. Among all ${c.older} older cases for ${offence(c.offence)} it was ${pct(all)}.`;
}
export const pastSay = (p: PastCase) => `${p.event} ${p.year}, ${list(p.cars.map((c) => carName(c)))}`;

// --- Track limits ---
export const count = (d: Limits, session: string | null) => {
  const by = new Map<string, number>();
  for (const l of d.laps) if (!session || l.session === session) by.set(l.turn ?? "?", (by.get(l.turn ?? "?") ?? 0) + 1);
  return by;
};
export function limitsSay(d: Limits, session: string | null, last: Name): string {
  const by = [...count(d, session)].sort((a, b) => b[1] - a[1]), n = by.reduce((s, [, v]) => s + v, 0), when = session ? `In ${session === "Race" || session === "Sprint" ? `the ${session.toLowerCase()}` : session.toLowerCase()}` : "Over the weekend";
  if (!n) return `${when}, no lap time was deleted for track limits.`;
  const who = new Map<string, number>();
  for (const l of d.laps) if (!session || l.session === session) who.set(l.code, (who.get(l.code) ?? 0) + 1);
  const most = Math.max(...who.values()), top = [...who].filter(([, v]) => v === most).map(([c]) => last(c));
  const first = by[0][0] === "?" ? "at a turn that was not named" : `at turn ${by[0][0]}`;
  return `${when}, ${n} lap ${n === 1 ? "time was" : "times were"} deleted for track limits, ${by[0][1] === n ? "all" : `${by[0][1]} of them`} ${first}.${most > 1 && top.length <= 3 ? ` ${list(top)} lost most${top.length > 1 ? ", with" : ":"} ${most}${top.length > 1 ? " each" : ""}.` : ""}`;
}

// --- Possible mistakes ---
export const KIND: Record<Mistake["kind"], string> = {
  in: "possible lock-up, or too fast into the corner", out: "possible slide or wide exit", early: "possible mistake, or lifting to let a car by", time: "possible mistake, seen in the time more than in the speed",
};
export function mistakeSay(m: Mistake, last: Name): string {
  const least = Math.min(m.slowest, m.way_out), at = m.slowest <= m.way_out || m.kind === "in";
  const slow = least > -3 ? "Its lowest speed was about as usual" : at ? `At its slowest, the car was ${Math.round(-m.slowest)} km/h slower than usual there` : `On the way out, the car was ${Math.round(-m.way_out)} km/h slower than usual`;
  const brake = Math.abs(m.later) >= 16 ? `, and it braked about ${Math.round(Math.abs(m.later) / 8) * 8} metres ${m.later > 0 ? "later" : "earlier"}` : "";
  return `Lap ${m.lap}, turn ${m.corner}: ${KIND[m.kind]}. ${last(m.code)} lost ${secs(m.lost)} around this corner, more than anywhere else on the lap. ${slow}${brake}.${m.yellow ? " There was a yellow flag on this lap." : ""}`;
}
const share = (d: Mistakes) => Math.round((100 * d.known.others_picked) / d.known.other_laps);
export const mistakesSay = (d: Mistakes) => (d.laps.length ? `In ${d.searched.toLocaleString("en")} laps, ${d.laps.length} ${d.laps.length === 1 ? "has" : "have"} one corner where the car suddenly lost far more time than usual. Each is only a possible mistake: in older races, ${share(d)}% of laps without a noted mistake were picked too, and the data cannot see a locked wheel or a car off the road.` : "No lap of this race stands out.");

// --- Why is this car slow? ---
export const CHECK: Record<string, string> = {
  tyres: "Tyres", ahead: "Car ahead", flags: "Flags", weather: "Weather", straights: "Straight-line speed", corners: "Corner speed", braking: "Braking", throttle: "Throttle", mate: "Teammate", pits: "Pit lane",
};
const more = (v: number, unit: string, up: string, down: string, least: number, same: string) => (Math.abs(v) < least ? same : `${Math.abs(v).toFixed(unit === "s" ? 1 : 0)} ${unit} ${v > 0 ? up : down}`);
/** One opened check in words, from the same numbers that the agent reads. */
export function readingSay(name: string, v: number[], can: boolean): string {
  if (!can) return "Cannot be read: too much telemetry is missing on this lap.";
  const gap = (c: number) => (c <= 0 ? "no car within 3 s" : `a car ${((1 - c) * 3).toFixed(1)} s ahead`);
  switch (name) {
    case "tyres": return `${Math.round(v[0] * 30)}${v[0] >= 2 ? " or more" : ""} laps old. By the wear of this race that costs ${v[1] < 0.05 ? "almost nothing" : `about ${secs(v[1], 1)} a lap`}.`;
    case "ahead": return `At the start of the lap ${gap(v[0])}, at the end ${gap(v[1])}.`;
    case "flags": return v[0] >= 1 ? "Safety car, virtual safety car or red flag on this lap." : v[0] > 0 ? "A yellow flag on this lap." : "Track clear.";
    case "weather": return `${v[0] ? "It rained" : "No new rain"}${v[1] ? ", and the car was on tyres for the wet" : ""}. The other cars lost ${v[2] * 2 >= 0.3 ? `${secs(v[2] * 2, 1)}${v[2] >= 3 ? " or more" : ""} too` : "little or nothing"}.`;
    case "straights": return `Top speed ${more(v[0] * 10, "km/h", "higher", "lower", 1.5, "as usual")}. Early on the straights ${more(v[1] * 10, "km/h", "faster", "slower", 1.5, "as usual")}, late ${more(v[2] * 10, "km/h", "faster", "slower", 1.5, "as usual")}.`;
    case "corners": return `Slow corners ${more(v[0] * 10, "km/h", "faster", "slower", 1.5, "as usual")}, medium ${more(v[1] * 10, "km/h", "faster", "slower", 1.5, "as usual")}, fast ${more(v[2] * 10, "km/h", "faster", "slower", 1.5, "as usual")}. The worst corner cost ${secs(Math.max(0, v[3]), 1)}${v[4] >= 0.3 ? `, ${secs(v[4], 1)} more than the next` : ""}.`;
    case "braking": return `Brakes ${more(v[0] * 20, "m", "later", "earlier", 4, "at the usual place")} and ${more(v[1] * 20, "m", "longer", "shorter", 4, "for as long as usual")}. Slows down ${Math.abs(v[2]) < 0.15 ? "as hard as usual" : v[2] < 0 ? "less hard" : "harder"}.`;
    case "throttle": return `Full throttle for ${Math.abs(v[0] * 10) < 0.1 ? "as long as usual" : `${Math.round(Math.abs(v[0] * 10))}% of a lap ${v[0] > 0 ? "more" : "less"} than usual`}. ${v[1] * 200 >= 40 ? `Rolls ${Math.round((v[1] * 200) / 10) * 10} m more with both pedals up.` : "No extra coasting."}`;
    case "mate": return v[1] ? `The teammate ${v[0] * 2 >= 0.3 ? `lost ${secs(v[0] * 2, 1)}${v[0] >= 3 ? " or more" : ""} too` : "did not lose time on this lap"}.` : "The teammate has no lap to compare.";
    default: return v[0] ? "The car drove into the pit lane." : v[1] ? "The car came out of the pit lane." : "No pit stop on this lap.";
  }
}
const FACT: Record<string, string> = { "pit stop": "a pit stop", flags: "a flag or safety car", weather: "rain or tyres for the wet, and a slower field", traffic: "a slower car ahead that held this one up" };
export const fact = (f: string) => FACT[f];
/** What each kind of artificial fault is called. Never the cause of a real lap. */
export const LOOKS: Record<string, string> = {
  "tyre wear": "worn tyres", "lifting to save fuel or energy": "lifting to save fuel", "loss of power": "power faults", "loss of grip or damage": "grip faults", "braking problem": "braking faults", "driver mistake": "driver mistakes",
};
/** What was measured differently from the driver's good laps, in plain words. `x` holds the opening values and then all readings. */
export function differences(l: SlowLap): string[] {
  const v = l.x, out: string[] = [], add = (yes: boolean, s: string) => { if (yes) out.push(s); }, km = (x: number) => `${Math.abs(x * 10).toFixed(0)} km/h`;
  add(v[3] >= 0.5, `The tyres were ${Math.round(v[2] * 30)} laps old, which costs about ${secs(v[3], 1)} a lap by the wear of this race`);
  add(v[4] >= 1 / 3 || v[5] >= 1 / 3, "Another car was less than two seconds ahead for part of the lap");
  add(v[9] * 2 >= 0.5, `The other cars were ${secs(v[9] * 2, 1)} slower too`);
  if (!l.can[4]) return [...out, "Too much telemetry is missing on this lap to compare speed and pedals"];
  add(Math.abs(v[10]) >= 0.3, `Top speed was ${km(v[10])} ${v[10] > 0 ? "higher" : "lower"}`);
  add(v[13] <= -0.3 || v[14] <= -0.3 || v[15] <= -0.3, `Lowest speeds were down, by ${list([[v[13], "slow"], [v[14], "medium"], [v[15], "fast"]].filter(([x]) => (x as number) <= -0.3).map(([x, n]) => `${km(x as number)} in ${n} corners`))}`);
  add(v[17] >= 0.3, `One corner cost ${secs(v[17], 1)} more than any other`);
  add(Math.abs(v[18]) >= 0.4, `Braking began ${Math.abs(v[18] * 20).toFixed(0)} m ${v[18] > 0 ? "later" : "earlier"}`);
  add(v[19] >= 0.4, `Braking took ${(v[19] * 20).toFixed(0)} m longer`);
  add(v[21] <= -0.3, `Full throttle was used for ${Math.round(-v[21] * 10)}% less of the lap`);
  add(v[22] >= 0.2, `The car rolled ${Math.round(v[22] * 20) * 10} m more with both pedals up`);
  return out.length ? out : ["Nothing stands out: a little time was lost in many places"];
}
/** The timing data comes first. Without a fact, the lap may only look like an artificial fault, and no cause is ever named. */
export function slowSay(l: SlowLap, last: Name, looks: string, done: boolean): string {
  const start = `Lap ${l.lap} took ${last(l.code)} ${secs(l.loss, 1)} longer than the good laps around it, with fuel and track taken out.`;
  if (l.facts.length) return `${start} The timing data shows why: ${list(l.facts.map((f) => FACT[f]))}.`;
  const none = `${start} The timing data does not explain it: no pit stop, no flag, no rain that slowed the field, and no car ahead that clearly held this one up.`;
  if (!done) return `${none} Open the other checks to see what was different.`;
  return LOOKS[looks] ? `${none} It looks most like our artificial ${LOOKS[looks]}. That is a likeness, not a cause.` : `${none} It does not look clearly like any of our artificial faults, so only what was measured differently is listed.`;
}
export const slowest = (d: Slow, code: string) => d.laps.filter((l) => l.code === code).sort((a, b) => a.lap - b.lap);
