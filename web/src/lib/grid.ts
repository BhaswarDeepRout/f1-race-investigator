import grid from "./grid.json";

export type Team = { code: string; main: string; dark: string; accent: string };
export type Person = { name: string; last: string; number: number };
type Season = { teams: Record<string, Team>; drivers: Record<string, Person> };
const seasons = grid as Record<string, Season>;

/** Every driver and team comes from one checked file, by season. */
export const teamOf = (year: number, team: string): Team => seasons[year].teams[team];
export const personOf = (year: number, code: string): Person => seasons[year].drivers[code];
