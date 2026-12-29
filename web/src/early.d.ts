export type Early = { base: string; files: string[]; routes: Record<string, number[]>; titles: Record<string, string>; races: string[][]; calendar: (string | null)[][] };
export function early(d: Early): void;
