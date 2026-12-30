import left from "./left-out.json";
import list from "./races.json";

/** The races of the app, in the order of the calendar. Written by scripts/150_site_races.py from the data: no page names a race by itself.
 *  `words`: how people call it. `empty`: pages that rightly have nothing to show for it. `slowed`: some cars drove slowly on purpose, so its pace is not a normal one. */
export type Race = { id: string; name: string; place: string; event: string; year: number; round: number; date: string; words: string[]; empty: string[]; wet?: true; slowed?: true };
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
