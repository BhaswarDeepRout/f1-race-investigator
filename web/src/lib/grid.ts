import grid from "./grid.json";

export type Team = { code: string; main: string; dark: string; accent: string };
export type Person = { name: string; last: string; number: number };
type Season = { teams: Record<string, Team>; drivers: Record<string, Person> };
const seasons = grid as Record<string, Season>;

/** Every driver and team comes from one checked file, by season. */
export const teamOf = (year: number, team: string): Team => seasons[year].teams[team];
/** The last name, or the code of someone who did not race at the events of the app. */
export const lastOf = (year: number, code: string): string => (seasons[year].drivers[code] as Person | undefined)?.last ?? code;
export const personOf = (year: number, code: string): Person => seasons[year].drivers[code];
