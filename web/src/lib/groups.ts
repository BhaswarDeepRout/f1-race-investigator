import features from "./features.json";
import { GROUPS, type Group, type Page } from "./links";

/** The races of the app, in the order in which the visitor sees them. */
export const RACES: [string, string][] = [["2024-sao-paulo", "São Paulo 2024"], ["2025-abu-dhabi", "Abu Dhabi 2025"], ["2025-monaco", "Monaco 2025"]];
export type Id = Page | "replay";
export type Result = "passed" | "failed" | "few" | "artificial";
export type Tests = { before: string; locked: string; said: string; line: string };
export type Entry = { n: number; name: string; group: string; path: string; question: string; related: string[]; state: string; result: Result; brief: string; limit: string; fan: string; tests?: Tests };
export const ENTRIES = features as unknown as Record<Id, Entry>;
export const ALL = (Object.keys(ENTRIES) as Id[]).sort((a, b) => ENTRIES[a].n - ENTRIES[b].n);
export const nameOf = (g: Group) => g[0].toUpperCase() + g.slice(1);
export const featuresOf = (g: Group) => ALL.filter((id) => ENTRIES[id].group === nameOf(g));

/** Pages that rightly have nothing to show for a race: no dry race pace, no safety car, too few laps. */
export const EMPTY: Partial<Record<Id, string[]>> = { forecast: ["2024-sao-paulo"], following: ["2024-sao-paulo"], setup: ["2024-sao-paulo"], safety: ["2025-abu-dhabi", "2025-monaco"] };

/** The features of a group in the order for one race. The first one opens the group's page, the next ones are its questions.
 *  Every race starts one feature later than the race before, so none becomes the main one. Those with nothing to show come last. */
export function turn(g: Group, race: string): Id[] {
  const all = featuresOf(g), from = Math.max(0, RACES.findIndex(([id]) => id === race)) % all.length, order = [...all.slice(from), ...all.slice(0, from)], none = (id: Id) => !!EMPTY[id]?.includes(race);
  return [...order.filter((id) => !none(id)), ...order.filter(none)];
}

/** What the feature that opens a group page shows: whose laps now, and whose it could show. */
export type Shows = { now: string[]; able: string[] };
/** A group page is about one driver: the chosen one, or the one of the feature when it has nothing for the chosen one. */
export const oneDriver = (asked: string, shows: Shows | null) => (!shows?.now.length || shows.now.includes(asked) ? asked : shows.now[0]);

/** The question a fan would ask, about the chosen driver, team and race. */
export function fan(id: Id, who: { driver?: string; team?: string; place?: string }): string {
  return ENTRIES[id].fan.replace("{driver}", who.driver ?? "this driver").replace("{team}", who.team ?? "this team").replace("{place}", who.place ?? "this race");
}

const WORDS = "no one two three four five six seven eight nine ten eleven".split(" ");
export const word = (n: number) => WORDS[n] ?? String(n);
export const count = (r: Result) => ALL.filter((id) => ENTRIES[id].result === r).length;
/** What became of the features that had passed before 2026 was opened. */
export function afterTheTest() {
  const had = ALL.filter((id) => { const t = ENTRIES[id].tests; return t?.before === "passed" && !t.locked.startsWith("no verdict"); }), of = (w: string) => had.filter((id) => ENTRIES[id].tests!.locked.startsWith(w)).length;
  return { had: had.length, held: of("passed"), failed: of("failed"), few: of("too few"), others: ALL.filter((id) => ENTRIES[id].result === "passed" && !had.includes(id)).length };
}
export { GROUPS };
