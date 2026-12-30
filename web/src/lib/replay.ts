import { bytes, type Message, type RaceFile, type Trace, type Traces } from "./data";

/**
 * The replay shows the race this many seconds behind its clock. Drawing a car smoothly at one moment needs readings up to two seconds after it
 * (two for the curve between readings, and two more for the light smoothing, at two readings a second), so none of them is later than the clock.
 */
export const BEHIND = 2;

export type CarState = "running" | "pit" | "no data" | "out" | "finished";
export type Car = {
  code: string; order: number; done: number; lap: number; state: CarState; tyre: string; age: number | null; stops: number;
  toLeader: number | null; toAhead: number | null; lapsDown: number; last: number | null; best: number | null;
};
export type Snapshot = {
  clock: number; lap: number; started: boolean; over: boolean; status: string; cars: Car[]; messages: Message[]; rain: boolean; trackTemp: number | null;
  fastest: { code: string; time: number; lap: number } | null;
};

/** How many entries of a rising list are at or before x. */
export function countUpTo(list: ArrayLike<number>, x: number, n = list.length): number {
  let lo = 0, hi = n;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (list[m] <= x) lo = m + 1;
    else hi = m;
  }
  return lo;
}

/** Places on the grid are eight metres apart. A car this far ahead of the next one stands at the end of the pit lane. */
const PIT_LANE = 100;
export class Replay {
  readonly file: RaceFile;
  readonly codes: string[];
  /** Laps driven at each reading. Order, gaps and lap ends use this. */
  private done = new Map<string, Float64Array>();
  /** The same, lightly smoothed. Only for drawing. */
  private soft = new Map<string, Float64Array>();
  /** Cars that began in the pit lane, and the reading at which every car from the grid was past them. Until then they are last, although the pit exit is further along the lap. */
  private pitLane = new Map<string, number>();

  private part: number | undefined;

  constructor(file: RaceFile) {
    this.file = file;
    this.codes = file.drivers.map((d) => d.code);
    this.fill(file);
  }

  /** Takes the movements of the cars from a file. A replay that began with the first minutes gets the rest of the race in this way. */
  fill(file: RaceFile) {
    this.part = file.part;
    this.pitLane.clear();
    for (const d of file.drivers) {
      const moves = bytes(d.moves);
      const out = new Float64Array(moves.length + 1);
      let at = d.start;
      out[0] = (at * file.unit) / file.length;
      for (let i = 0; i < moves.length; i++) {
        at += moves[i];
        out[i + 1] = (at * file.unit) / file.length;
      }
      this.done.set(d.code, out);
      const soft = out.slice();
      for (let i = 2; i < out.length - 2; i++) soft[i] = (out[i - 2] + 2 * out[i - 1] + 3 * out[i] + 2 * out[i + 1] + out[i + 2]) / 9;
      this.soft.set(d.code, soft);
    }
    const line = [...this.done].map(([code, a]) => [code, a[0] * file.length] as const).sort((a, b) => a[1] - b[1]), from = line.findIndex(([, m], i) => i > 0 && m - line[i - 1][1] > PIT_LANE);
    const lane = file.pit_lane ?? (from > 0 ? line.slice(from).map(([code]) => code) : []);
    if (lane.length) {
      const grid = line.filter(([code]) => !lane.includes(code)).map(([code]) => this.done.get(code)!);
      for (const code of lane) {
        const a = this.done.get(code)!, past = a.findIndex((v, i) => grid.every((g) => i >= g.length || g[i] >= v));
        this.pitLane.set(code, past < 0 ? Infinity : past);
      }
    }
  }

  /** Last moment of the replay in seconds. */
  get end(): number {
    return (this.file.moments - 1) / this.file.hz + BEHIND;
  }

  /** Up to this moment the movements are there. */
  get ready(): number {
    return this.part ? Math.min(this.end, this.part - BEHIND) : this.end;
  }

  /** Laps driven by a car, from readings at or before the clock. */
  laps(code: string, clock: number): number {
    const a = this.done.get(code)!;
    const x = Math.max(0, clock - BEHIND) * this.file.hz;
    const i = Math.min(Math.floor(x), a.length - 1);
    const next = i + 1 < a.length && (i + 1) / this.file.hz <= clock ? a[i + 1] : a[i];
    return a[i] + (next - a[i]) * Math.min(1, x - i);
  }

  /** Where to draw a car: a smooth curve through the smoothed readings, so that it does not surge between them. */
  drawn(code: string, clock: number): number {
    const a = this.soft.get(code)!, x = Math.max(0, clock - BEHIND) * this.file.hz, i = Math.min(Math.floor(x), a.length - 1), f = Math.min(1, x - i);
    const p1 = a[i], p2 = a[i + 1] ?? p1, p0 = a[i - 1] ?? p1, p3 = a[i + 2] ?? p2, f2 = f * f, f3 = f2 * f;
    // The slopes are held back near a stop, so that the curve never swings past a reading and a car never rolls backwards.
    const m1 = Math.min((p2 - p0) / 2, 3 * Math.min(p1 - p0, p2 - p1)), m2 = Math.min((p3 - p1) / 2, 3 * Math.min(p2 - p1, p3 - p2));
    return (2 * f3 - 3 * f2 + 1) * p1 + (f3 - 2 * f2 + f) * m1 + (3 * f2 - 2 * f3) * p2 + (f3 - f2) * m2;
  }

  /** When a car had driven this many laps, looking only at readings up to the clock. */
  private reached(code: string, laps: number, clock: number): number {
    const a = this.done.get(code)!;
    const n = Math.min(a.length, Math.floor(clock * this.file.hz) + 1);
    const i = countUpTo(a, laps, n);
    if (i === 0) return 0;
    if (i >= n) return clock;
    return (i - 1 + (laps - a[i - 1]) / Math.max(a[i] - a[i - 1], 1e-12)) / this.file.hz;
  }

  at(clock: number): Snapshot {
    const f = this.file, now = Math.max(0, clock - BEHIND);
    let winnerAt = Infinity;
    for (const d of f.drivers) {
      const n = countUpTo(d.laps.end, now);
      if (n >= f.total_laps) winnerAt = Math.min(winnerAt, d.laps.end[n - 1]);
    }
    const over = winnerAt < Infinity;
    const rows = f.drivers.map((d) => {
      const n = countUpTo(d.laps.end, now);
      const stopped = d.until <= now;
      const finished = over && stopped && d.laps.end[n - 1] >= winnerAt;
      const lapTime = n > 1 ? d.laps.end[n - 1] - d.laps.end[n - 2] : 100;
      const pit = d.pits.find((p) => p.at <= now && !(p.out <= now));
      const gone = d.pits.filter((p) => p.at <= now);
      const waiting = gone.length > 0 && !(gone[gone.length - 1].out <= now);
      const k = Math.min(n, d.laps.tyre.length - 1);
      const on = waiting && k > 0 && gone[gone.length - 1].lap === n ? k - 1 : k;
      let best: number | null = null;
      for (let i = 0; i < n; i++) {
        const v = d.laps.time[i];
        if (v !== null && (best === null || v < best)) best = v;
      }
      const state: CarState = finished ? "finished" : stopped ? (now - d.until > 1.5 * Math.min(lapTime, 200) ? "out" : "no data") : pit ? "pit" : "running";
      return {
        code: d.code, done: finished || stopped ? n : this.laps(d.code, clock), crossed: n ? d.laps.end[n - 1] : 0, lap: n, state, tyre: d.laps.tyre[on] ?? "?", age: d.laps.age[on] ?? null,
        stops: d.pits.filter((p) => p.kind === "stop" && p.out <= now).length, last: n ? d.laps.time[n - 1] : null, best,
      };
    });
    const gone = (s: CarState) => (s === "out" ? 1 : 0), waits = (r: { code: string; lap: number }) => (r.lap === 0 && now * f.hz < (this.pitLane.get(r.code) ?? 0) ? 1 : 0);
    rows.sort((a, b) => gone(a.state) - gone(b.state) || waits(a) - waits(b) || b.done - a.done || a.crossed - b.crossed);
    const lead = rows[0];
    const status = f.status[countUpTo(f.status.map((s) => s.at), now) - 1]?.status ?? "clear";
    const stoppedRace = status === "red flag";
    const gap = (car: (typeof rows)[number], ahead: (typeof rows)[number]): number | null => {
      if (stoppedRace || clock <= BEHIND || car.state === "out" || car.state === "no data") return null;
      if (car.state === "finished" && ahead.state === "finished" && car.lap === ahead.lap) return car.crossed - ahead.crossed;
      if (ahead.done - car.done >= 1) return null;
      return Math.max(0, now - this.reached(ahead.code, car.done, now));
    };
    let fastest: Snapshot["fastest"] = null;
    for (const d of f.drivers) {
      const n = countUpTo(d.laps.end, now);
      for (let i = 0; i < n; i++) {
        const v = d.laps.time[i];
        if (v !== null && (!fastest || v < fastest.time)) fastest = { code: d.code, time: v, lap: i + 1 };
      }
    }
    const w = f.weather[countUpTo(f.weather.map((x) => x.at), now) - 1];
    return {
      clock, started: clock > 0, over, lap: Math.min(f.total_laps, Math.max(1, lead.lap + (over ? 0 : 1))), status, rain: w?.rain ?? false, trackTemp: w?.track ?? null, fastest,
      messages: f.messages.slice(0, countUpTo(f.messages.map((m) => m.at), now)),
      cars: rows.map((c, i) => ({
        code: c.code, order: i + 1, done: c.done, lap: c.lap, state: c.state, tyre: c.tyre, age: c.age, stops: c.stops, last: c.last, best: c.best,
        toLeader: i ? gap(c, lead) : 0, toAhead: i ? gap(c, rows[i - 1]) : 0, lapsDown: Math.max(0, Math.floor(lead.done - c.done)),
      })),
    };
  }

  /** Bands for the timeline, in seconds of the race: only what has already happened. */
  flagsSoFar(clock: number): { from: number; to: number; status: string }[] {
    const now = Math.max(0, clock - BEHIND), past = this.file.status.filter((s) => s.at <= now);
    return past.map((s, i) => ({ from: s.at, to: past[i + 1]?.at ?? now, status: s.status })).filter((b) => b.status !== "clear");
  }

  /** Where to jump when the visitor asks for a lap. This is a control, so it may look ahead; nothing it finds is shown. */
  startOfLap(lap: number): number {
    if (lap <= 1) return 0;
    const ends = this.file.drivers.map((d) => d.laps.end[lap - 2]).filter((x) => x !== undefined);
    return Math.min(this.end, Math.min(...ends) + BEHIND);
  }

  /** The best lap each driver had set by now, quickest first. */
  bestSoFar(traces: Traces, clock: number): { code: string; trace: Trace }[] {
    const now = Math.max(0, clock - BEHIND);
    return this.codes
      .flatMap((code) => {
        const trace = (traces.laps[code] ?? []).filter((t) => t.end <= now).at(-1);
        return trace ? [{ code, trace }] : [];
      })
      .sort((x, y) => x.trace.time - y.trace.time);
  }
}
