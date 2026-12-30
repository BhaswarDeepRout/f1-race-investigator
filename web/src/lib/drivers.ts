/** The words of the five driver pages of batch 4. They describe results, never a person's character, and never call the fingerprint a driving style. */
import type { Alike, Answer, Best, Change, Perfect, Pressure, PressureKind, Prints, Progress } from "./data";
import { lapTime } from "./format";
import { list, ordinal, secs } from "./say";

type Name = (code: string) => string;
const pct = (v: number) => `${Math.round(v * 100)}%`;
const times = (n: number, of: number) => (n === of ? (of === 1 ? "on the only lap" : `on all ${of} laps`) : n ? `on ${n} of ${of} laps` : `on none of ${of} ${of === 1 ? "lap" : "laps"}`);

// --- Driver fingerprint ---
export const right = (a: Answer, code: string) => a[2] === code;
/** Average chance of every driver that was among the three likeliest on these laps. */
export function guesses(answers: Answer[]): [string, number][] {
  const sum = new Map<string, number>();
  for (const a of answers) for (const k of [2, 4, 6] as const) sum.set(a[k], (sum.get(a[k]) ?? 0) + (a[k + 1] as number));
  return [...sum].map(([c, v]) => [c, v / answers.length] as [string, number]).sort((a, b) => b[1] - a[1]);
}
export function printSay(d: Prints, code: string, corner: number, mate: string | null, last: Name): string {
  if (d.silent) return `For this season the network names nobody, because on the races of 2026 it was no better than guessing. Below is only what it would read: how ${last(code)}${mate ? ` and ${last(mate)}, the teammate,` : ""} drove through turn ${d.corners[corner].name}.`;
  const who = last(code), all = d.answers[code];
  if (!all) return `The network has no answer for ${who}: it learned from ${list(d.learned.map(String))}, and ${who} drove too few races then. It can only name drivers whom it has seen often enough before.`;
  const here = all.filter((a) => a[1] === corner), hit = here.filter((a) => right(a, code)).length, total = all.filter((a) => right(a, code)).length;
  const whole = `Over all corners of this race it names ${who} in ${pct(total / all.length)}, where guessing gives ${pct(1 / d.drivers.length)}.`;
  if (!here.length) return `Every lap by ${who} has a hole in the data at turn ${d.corners[corner].name}. ${whole}`;
  const [top] = guesses(here), other = top[0] === code ? "" : ` Here it leans towards ${top[0] === mate ? `the teammate, ${last(top[0])}` : last(top[0])}.`;
  return `From turn ${d.corners[corner].name} alone, the network names ${who} ${times(hit, here.length)}.${other} ${whole}`;
}

// --- Find similar laps ---
export function alikeSay(d: Alike, code: string, lap: number, last: Name): string {
  const q = d.laps[code]?.[lap];
  if (!q) return `There are too few laps to compare with lap ${lap} by ${last(code)}.`;
  const [c, n, far] = q.near[0];
  return `Lap ${n} by ${last(c)} looks most like lap ${lap} by ${last(code)}. Once what the field did at that time is taken out, their speeds are typically ${far.toFixed(1)} km/h apart, against ${q.usual.toFixed(1)} km/h for a middling lap. Only drivers from other teams on the same kind of tyre are searched, ${q.of} laps in all.`;
}

// --- Perfect lap ---
export const gain = (b: Best) => Math.max(0, b.real - b.perfect);
export function perfectSay(b: Best, session: keyof Perfect["sessions"], last: Name, field: Best[] = []): string {
  const who = last(b.code), when = session === "Race" ? "in the race" : "in qualifying", g = gain(b);
  if (g < 0.0005) return `${who}'s best lap ${when} already had all three best sectors: ${lapTime(b.real)}. By this measure there was nothing left.`;
  // Everyone's best sectors, not only this driver's: with those, some cars change places and most do not.
  const place = (of: (x: Best) => number) => 1 + field.filter((x) => of(x) < of(b)).length, now = place((x) => x.real), then = place((x) => x.perfect);
  const order = !field.length ? "" : now === then ? ` If everyone had put their best sectors together, ${who} would still be ${ordinal(now)}.` : ` If everyone had put their best sectors together, ${who} would be ${ordinal(then)} instead of ${ordinal(now)}.`;
  const own = b.laps.filter((n) => n === b.real_lap).length, laps = new Set(b.laps).size;
  return `${who}'s three best sectors ${when} add up to ${lapTime(b.perfect)}, ${secs(g, 3)} quicker than the best real lap, ${lapTime(b.real)}. They come from ${laps} different laps${own ? `, and ${own === 1 ? "one sector is" : "two sectors are"} from that best real lap` : ""}. It is a best case, not a lap that was certainly possible.${order}`;
}

// --- Driver progress ---
export const side = (v: number) => `${Math.abs(v).toFixed(2)}% ${v < 0 ? "quicker" : "slower"}`;
export function progressSay(d: Progress, code: string, year: number, last: Name): string {
  const q = d.drivers[code], who = last(code), now = q?.seasons.find((s) => s.year === year), then = q?.seasons.filter((s) => s.year < year) ?? [];
  if (!q?.seasons.length) return `There are fewer than ${d.least} races in any season in which both ${who} and a teammate had ${d.used} usable laps, so there is nothing to compare.`;
  const known = now ? `In the middle race of ${year}, ${who} was ${side(now.gap)} than ${list(now.mates.map(last))}${now.low < 0 && now.high > 0 ? ", but the range includes level" : ""}.` : `In ${year}, ${who} has too few races with a teammate to compare.`;
  if (!then.length) return `${known} There is no earlier season to compare with.`;
  const old = then[then.length - 1];
  const before = `In ${old.year}, against ${list(old.mates.map(last))}, it was ${side(old.gap)}.`;
  return `${known} ${before} This does not show progress: when we assume that no driver ever changes, we foretell the next season about as well.`;
}

// --- Pressure and rain ---
export const PRESSURE: Record<PressureKind, { name: string; when: string }> = {
  behind: { name: "A car close behind", when: "with a car less than a second behind" }, last: { name: "The last 10 laps", when: "in the last 10 laps" }, rain: { name: "Rain", when: "in the rain" },
};
const moved = (v: number) => (Math.abs(v) < 0.005 ? "neither gained nor lost time" : `${v > 0 ? "lost" : "gained"} ${secs(v)} a lap`);
/** At Monaco nobody can get past, so cars drove slowly on purpose to make room for a teammate's stop, and slow cars had queues behind them. */
const SLOW_ON_PURPOSE = " This is not pressure: at Monaco some cars drove slowly on purpose, and others had a queue behind them because they were already slow.";
export function pressureSay(d: Pressure, code: string, kind: PressureKind, year: number, last: Name, monaco = false): string {
  return `No difference between drivers could be shown. ${pressureNumbers(d, code, kind, year, last)}${monaco && kind !== "rain" ? SLOW_ON_PURPOSE : ""}`;
}
function pressureNumbers(d: Pressure, code: string, kind: PressureKind, year: number, last: Name): string {
  const q = d.drivers[code], k: Change = q.kinds[kind], who = last(code), w = PRESSURE[kind].when;
  if (kind === "rain") {
    const here = k.here === null ? `In this race there are too few laps on which both ${who} and the teammate were on tyres for the wet.` : `In this race, ${who} ${moved(k.here)} in the rain, set against the usual gap to the teammate in dry races.`;
    return `${here} ${k.season ? `Over the ${k.races} wet races of ${year}, ${who} ${moved(k.season.change)} on average.` : `${year} had too few wet races for a season figure.`} Teammates mirror each other here: what one gains, the other loses.`;
  }
  const here = k.here === null ? `In this race, ${who} has too few laps ${w}, or too few others, to compare.` : `In this race, ${who} ${moved(k.here)} ${w}, against ${who}'s other laps, with tyres, fuel and traffic taken out.`;
  const field = d.field[kind].here, all = field === null ? "" : ` The average driver ${moved(field)}.`;
  const season = k.season ? ` Over ${k.races} races of ${year} the average was ${secs(k.season.change)} ${k.season.change >= 0 ? "lost" : "gained"} a lap${k.season.low < 0 && k.season.high > 0 ? ", and the range includes no change" : ""}.` : "";
  return `${here}${all}${season}`;
}
