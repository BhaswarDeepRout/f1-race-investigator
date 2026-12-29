import grid from "./grid.json";
import names from "./last-names.json";

export type Team = { code: string; main: string; dark: string; accent: string };
export type Person = { name: string; last: string; number: number; with?: Record<string, number> };
type Season = { teams: Record<string, Team>; drivers: Record<string, Person> };
const seasons = grid as Record<string, Season>;

/** Every driver and team comes from one checked file, by season. */
export const teamOf = (year: number, team: string): Team => seasons[year].teams[team];
/** The last name of anyone who raced from 2018 to 2025, also in seasons that the app shows no race of. */
export const lastOf = (year: number, code: string): string => (seasons[year].drivers[code] as Person | undefined)?.last ?? (names as Record<string, string>)[code] ?? code;
/** A stand-in can have another number in another team of the same season. */
export const numberOf = (x: { year: number; code: string; team: string }): number => { const p = personOf(x.year, x.code); return p.with?.[x.team] ?? p.number; };
export const personOf = (year: number, code: string): Person => seasons[year].drivers[code];
