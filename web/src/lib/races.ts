import left from "./left-out.json";
import list from "./races.json";

/** The races of the app, in the order of the calendar. Written by scripts/150_site_races.py from the data: no page names a race by itself.
 *  `words`: how people call it. `empty`: pages that rightly have nothing to show for it. `slowed`: some cars drove slowly on purpose, so its pace is not a normal one.
 *  `circuit` and `land`: where it was run, if not on the usual circuit. `own`: its corners have our own letters. `untimed`: no table of official qualifying times for its season.
 *  `odd`: races of its season, with their rounds, in which far more laps than usual were slow on a clear, dry track. */
export type Race = { id: string; name: string; place: string; event: string; year: number; round: number; date: string; words: string[]; empty: string[]; wet?: true; slowed?: true; circuit?: string; land?: string; own?: true; untimed?: true; odd?: [string, number][] };
/** Races whose data failed the checks, with the reason. */
export const LEFT_OUT = left as { id: string; place: string; event: string; year: number; round: number; words: string[]; why: string }[];
export const LIST = list as Race[];
export const RACES: [string, string][] = LIST.map((r) => [r.id, r.name]);
export const LATEST = LIST[LIST.length - 1].id;
const BY = new Map(LIST.map((r) => [r.id, r]));
export const raceOf = (id: string | null | undefined) => BY.get(id ?? "");
export const nameOfRace = (id: string) => BY.get(id)?.name;
/** "Britain" for the British Grand Prix. */
export const placeOf = (event: string) => LIST.find((r) => r.event === event)?.place ?? event.replace(" Grand Prix", "");
/** Where a race was run that left its usual circuit, and why its corners have letters. */
export function awaySay(r: Race | undefined): string | null {
  if (!r?.circuit) return null;
  return `The ${r.event} of ${r.year} was run at ${r.circuit}${r.land ? ` in ${r.land}` : ""}, and this is that circuit.${r.own ? " Our source has no corner numbers for it, so the corners have our own letters." : ""}`;
}
/** What a page does without the official qualifying times that it uses in other seasons. */
const UNTIMED: Record<string, string> = {
  fit: "So the expected pace comes from the races of this season alone.", development: "So recent form comes from the races alone, and there is no trend in qualifying.",
  upgrades: "So the comparison in qualifying is missing.", "driver-or-car": "So a driver's own part comes from the qualifyings of the seasons before, and nothing of it from this season.",
};
export function untimedSay(page: string, id: string, list = LIST): string | null {
  const r = list.find((x) => x.id === id), last = Math.max(...list.filter((x) => !x.untimed).map((x) => x.year));
  return r?.untimed && UNTIMED[page] ? `This page reads official qualifying times from ready-made tables, and in our source those end with ${last}. ${UNTIMED[page]}` : null;
}
/** Slow races behind the figures of a page: of the whole season, or only of the part before this race. */
export function oddSay(page: string, r: Race | undefined): string | undefined {
  const of = (r?.odd ?? []).filter(([, round]) => page === "upgrades" || page === "development" || round < r!.round).map(([place]) => place);
  return of.length ? `In ${of.join(" and in ")} ${r!.year}, far more laps than usual were slow on a clear, dry track. ${of.length > 1 ? "Both races count" : "That race counts"} in these figures, so their pace is not a normal one.` : undefined;
}
export const isSlowed = (id: string) => !!BY.get(id)?.slowed;
/** Pages that rightly have nothing to show for a race: no dry race pace, no safety car, too few laps. */
export const nothingFor = (page: string, id: string) => !!BY.get(id)?.empty.includes(page);
/** The race with the nearest date that has something to show on a page: one of the same season if there is any. */
export function seeOne(page: string, id: string, list = LIST): Race | undefined {
  const here = list.find((r) => r.id === id), days = (r: Race) => Math.abs(Date.parse(r.date) - Date.parse(here!.date));
  const some = here ? list.filter((r) => !r.empty.includes(page)) : [], near = some.filter((r) => r.year === here!.year);
  return (near.length ? near : some).sort((a, b) => days(a) - days(b))[0];
}
/** The race to open with when the visitor has chosen none: another one every day. */
export const raceOfDay = (day = Math.floor(Date.now() / 864e5)) => LIST[(day * 7) % LIST.length].id;

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** Races whose name, circuit, country, year or round holds every typed word. */
export const matching = <T extends Pick<Race, "event" | "place" | "words" | "year">>(typed: string, list: T[]) => {
  const want = plain(typed).split(/\s+/).filter(Boolean);
  return list.filter((r) => { const has = `${plain(`${r.event} ${r.place} ${r.words.join(" ")}`)} ${r.year}`.split(/\s+/); return want.every((w) => has.some((x) => x.startsWith(w))); });
};
