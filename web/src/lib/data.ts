export type Corner = { name: string; at: number };
export type Circuit = {
  id: string; event: string; year: number; length: number; outline_length: number; points: number[]; corners: Corner[];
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
  id: string; event: string; year: number; why: string; date: string; total_laps: number; hz: number; unit: number; length: number; moments: number;
  drivers: DriverFile[]; did_not_start: string[]; status: { at: number; status: string }[]; messages: Message[];
  weather: { at: number; air: number; track: number; rain: boolean }[];
};
/** One lap: `first` and `speed` are packed speeds, `gaps` the parts without a real speed reading, `splits` the official times at the end of sectors 1 and 2. */
export type Trace = { lap: number; end: number; time: number; tyre: string; splits: [number, number] | null; speed: string; gaps: [number, number][] };
export type Traces = { sectors: [number, number]; laps: Record<string, Trace[]> };

export type HomeRace = {
  id: string; event: string; year: number; why: string; teams: Record<string, string>;
  incident: { cars: string[]; turn: number; at: number; noted: number; place: number; outcome: string; penalty: boolean; offence: string; who?: string; reason?: string };
  close: [string, string];
  pair: { code: string; lap: number; time: number; tyre: string; speed: number[] }[];
  stops: { code: string; team: string; lap: number; seconds: number; at: number }[];
  climb: { code: string; start: number; end: number; positions: number[] };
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
