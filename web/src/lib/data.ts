export type Corner = { name: string; at: number };
export type Circuit = {
  id: string; event: string; year: number; length: number; outline_length: number; points: number[]; corners: Corner[];
  /** `own`: the source has no corner numbers for this circuit, so its bends have our own letters. `turns` is the official number of corners. */
  own?: boolean; turns?: number;
  lap: { driver: string; team: string; second: boolean; number: number; time: number; speed: number[] };
};
export type CalendarRace = { round: number; name: string; place: string; date: string; circuit: string | null };
export type Calendar = { source: string; source_url: string; note: string; races: CalendarRace[] };

export type DriverFile = {
  code: string; name: string; number: string; team: string; start: number; moves: string; until: number;
  laps: { end: number[]; time: (number | null)[]; tyre: string[]; age: (number | null)[] };
  pits: { lap: number; at: number; out: number; kind: string; tyre: string }[];
};
export type Message = { at: number; text: string; kind: string; flag: string | null };
export type RaceFile = {
  /** Only in the small file with the start: the seconds of movements that it holds. */
  part?: number;
  id: string; event: string; year: number; why: string; date: string; total_laps: number; hz: number; unit: number; length: number; moments: number;
  drivers: DriverFile[]; did_not_start: string[]; out_on_lap_1?: string[]; pit_lane?: string[]; also?: Record<string, string>; status: { at: number; status: string }[]; messages: Message[];
  weather: { at: number; air: number; track: number; rain: boolean }[];
};
/** One lap: `first` and `speed` are packed speeds, `gaps` the parts without a real speed reading, `splits` the official times at the end of sectors 1 and 2. */
export type Trace = { lap: number; end: number; time: number; tyre: string; splits: [number, number] | null; speed: string; gaps: [number, number][] };
/** `left_out` holds laps that were faster than the driver's best so far, but have too many missing readings to be compared. */
export type LeftOut = { lap: number; end: number; time: number };
export type Traces = { sectors: [number, number]; laps: Record<string, Trace[]>; left_out: Record<string, LeftOut[]> };
export type GhostLap = Trace & { quicker: LeftOut | null; team: string; age: number | null; air: number; track: number; rain: boolean };
/** Best laps of one race. `quicker` is a faster lap of the same driver that has too many missing readings. */
export type BestLaps = { id: string; event: string; year: number; sectors: [number, number]; laps: Record<string, GhostLap> };
/** This race, and the same circuit in the other season. */
/** `then` is missing for a circuit on which no other season of the data raced. */
export type Ghosts = { now: BestLaps; then: BestLaps | null };

export type Mates = {
  edges: number[]; sectors: [number, number];
  teams: {
    team: string; drivers: [string, string]; laps: number; gap?: number; low?: number; high?: number; faster?: [number, number]; sectors?: [number, number, number]; older?: number;
    corners?: { name: string; gap: number; a: number; b: number }[];
    /** The same pair in true race pace. As in `gap`, plus means that the first driver was faster. */
    pace?: { gap: number; low: number; high: number; laps: [number, number] };
  }[];
};
export type Kind = "slow corners" | "medium corners" | "fast corners" | "straights";
export type Cars = {
  sections: { start: number; end: number; kind: Kind; corners: string[]; speed?: number }[]; share: number[]; field_top: number; least: number; clear: number; removed: Record<string, number>;
  teams: Record<string, { laps: number; clean: number; seconds?: number[]; slowest?: (number | null)[]; top?: number; range?: [number, number][] }>;
};
export type PaceRow = { code: string; laps: number; raw: number; tyre: number; lap: number; traffic: number; pace: number; low: number; high: number };
export type Pace = { drivers: PaceRow[]; too_few: Record<string, number>; least: number; used: number; clean: number; near: [number, number]; traffic: [number, number]; wear: Record<string, number> };

/** Who drove for whom in a race of the app. */
export type Roster = { id: string; year: number; teams: Record<string, string> };
export type HomeRace = {
  also?: Record<string, string>;
  id: string; event: string; year: number; why: string; teams: Record<string, string>;
  /** Two cars that race control noted together. Not every race has such a case. */
  incident: null | { cars: string[]; turn: number; at: number; noted: number; place: number; outcome: string; penalty: boolean; offence: string; who?: string; reason?: string };
  close: [string, string];
  pair: { code: string; lap: number; time: number; tyre: string; speed: number[] }[];
  stops: { code: string; team: string; lap: number; seconds: number; at: number }[];
  climb: { code: string; start: number; end: number; positions: number[] };
};

export type Stint = { kind: string; first: number; last: number; age: number };
/** The tyres of a race. `laps` holds lap, kind, age and the seconds lost against new tyres of that kind, without fuel, track and traffic. Only stints when it rained. */
export type Tyres = {
  dry: boolean; total: number; stints: Record<string, Stint[]>; wear?: Record<string, number>; used?: Record<string, number>; fuel?: number;
  laps?: Record<string, [number, string, number, number][]>; own?: Record<string, { kind: string; start: number; laps: number; more: number; low: number; high: number }[]>;
};
export type Made = { last: number; kind: string; age: number; change: number[]; line: [number, number] };
export type Forecast = { dry: boolean; far: number; first: number; fuel?: number; range?: [number, number][]; times?: Record<string, Record<string, number>>; made?: Record<string, Record<string, Made>> };
export type Pits = {
  middle: number | null; least: number; crews: Record<string, { stops: number; over?: number; plain?: number; low?: number; high?: number }>;
  stops: { code: string; team: string; lap: number; seconds: number | null; over: number | null; why: string; at: number }[];
};

const cache = new Map<string, Promise<unknown>>();
export function load<T>(path: string): Promise<T> {
  let p = cache.get(path);
  if (!p) {
    p = fetch(`${import.meta.env.BASE_URL}data/${path}`).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return p as Promise<T>;
}

export function bytes(text: string): Uint8Array {
  const s = atob(text);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}
export type Car = { n: number; code: string | null };
/** `who`: the cars that got the penalty, when the source shows it. Empty when it does not. Missing without a penalty. */
export type Outcome = { penalty: boolean; outcome: string; who?: Car[]; link?: string; official?: boolean };
export type PastCase = Outcome & { year: number; event: string; session: string; lap: number | null; turn: string | null; cars: Car[]; seen: boolean };
export type Facts = { closest: number | null; swapped: number | null; gap: number | null; faster: number | null };
export type StewardCase = Outcome & {
  id: string; session: string; lap: number | null; turn: string | null; at: number | null; cars: Car[]; offence: string; chance: number; known: number; known_penalties: number;
  older: number; older_penalties: number; facts: Facts | null; t: number | null; similar: PastCase[];
};
export type Stewards = { first: number; before: number; average: number; past: number; hold: number; unsure: [number, number]; nearest: number; cases: StewardCase[] };
export type Limits = { laps: { session: string; code: string; turn: string | null; time: number | null }[]; since: number; years: Record<string, Record<string, number>> };
export type Mistake = { code: string; lap: number; corner: string; at: number; lost: number; loss: number; next: number; slowest: number; way_out: number; later: number; kind: "in" | "out" | "early" | "time"; clear: number; yellow: boolean; compound: string; now: (number | null)[]; usual: (number | null)[] };
export type Mistakes = { searched: number; step: number; before: number; after: number; together: number; cars: number; limits: { lost: number; times: number }; known: { noted: number; found: number; other_laps: number; others_picked: number }; laps: Mistake[] };
export type SlowLap = { code: string; lap: number; loss: number; x: number[]; can: number[]; facts: string[]; out: number[]; where: number[] | null };
export type Slow = { slow: number; checks: Record<string, number>; causes: string[]; opening: number; laps: SlowLap[] };
/** One answer: lap, number of the corner, then three times a driver and the chance given to them, and the chance given to the one who really drove. */
export type Answer = [number, number, string, number, string, number, string, number, number];
export type CornerTrace = { lap: number; speed: number[]; throttle: number[]; brake: number[] };
/** `silent`: a season on which the network was no better than guessing. It names nobody there, and the file holds the corners only. */
export type Prints = {
  silent?: true;
  learned: number[]; drivers: string[]; before: number; step: number; corners: { name: string; at: number; start: number; end: number }[];
  answers: Record<string, Answer[]>; traces: Record<string, Record<string, CornerTrace>>; new: string[];
};
export type Alike = { around: number; laps: Record<string, Record<string, { usual: number; of: number; near: [string, number, number][] }>> };
export type Best = { code: string; sectors: number[]; laps: number[]; perfect: number; real: number; real_lap: number; real_sectors: number[]; deleted: boolean[] };
export type Perfect = { sectors: [number, number]; sessions: Record<"Qualifying" | "Race", Best[]> };
export type Season = { year: number; gap: number; low: number; high: number; races: number; mates: string[]; said: number | null };
export type Progress = { least: number; used: number; drivers: Record<string, { seasons: Season[]; here: { mate: string; gap_s: number; gap: number; laps: number; before: number | null }[] }> };
export type PressureKind = "behind" | "last" | "rain";
export type Change = { here: number | null; laps: number; races: number; season: { change: number; low: number; high: number } | null };
export type Pressure = {
  close: number; last: number; such: number; races: number; rainy: number; field: Record<"behind" | "last", { here: number | null; season: number }>;
  drivers: Record<string, { mate: string | null; kinds: Record<PressureKind, Change>; close: [number, string, number, number][] }>;
};
export type Pass = { lap: number; by: string; on: string; gap: number; after: number; at: number | null };
export type Tally = { made: number; lost: number; defending: { laps: number; held: number }; attacking: { laps: number; passed: number } };
export type Racecraft = { starts: Record<string, { grid: number; after: number; won: number }>; not_on_grid: string[]; passes: Pass[]; not_counted: Record<string, number>; drivers: Record<string, Tally> };
export type Push = Record<"usual" | "pace" | "gap" | "tyres" | "queue", number>;
export type Duel = {
  lap: number; front: string; back: string; gap: number; edge: number | null; front_age: number | null; back_age: number | null; front_kind: string; back_kind: string; queue: boolean;
  chance: number; usual: number; passed: boolean; push: Push;
};
export type Overtake = { learned: [number, number]; close: number; laps: Duel[] };
export type Loss = { lost: number; held: number; laps: number; cars: number };
export type Speeds = { laps: number; change: number[] };
export type Following = {
  least: { such: number; clear: number }; earlier: { close: number; near: number }; teams: Record<string, { close?: Loss; near?: Loss }>; kinds: Kind[]; sections: Cars["sections"]; around: number;
  speeds: Record<string, Speeds>; all: Speeds | null;
};
export type Lucky = { drv: string; before: number; after: number; places: number; gap_before: number; gap_after: number; stopped: boolean; on_last_lap: boolean; free: boolean; just_before: boolean };
export type Safety = { just: number; lap_time: number; periods: { first: number; last: number; end: number; kinds: string[]; stops: number; cars: Lucky[] }[]; usual_stop: { stops: number; places: number | null } };
export type TurnFact = { what: "stop" | "out" | "lead" | "stopped before"; who: string } | { what: "ahead"; who: string; on: string } | { what: "state"; to: string; was: string };
export type Turn = { lap: number; code: string; before: number; after: number; facts: TurnFact[] };
export type Turning = { learned: [number, number]; swing: number; back: number; turns: [number, string][]; undone: [number, string][]; total: number; winner: string; chance: Record<string, (number | null)[]>; order: string[][]; gaps: number[][]; states: string; points: Turn[]; lap_times: number[] };
