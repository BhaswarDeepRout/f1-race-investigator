import type { Page } from "../lib/route";
import type { Shown } from "./Feature";
import { Nothing } from "./Nothing";
import simulated from "../lib/simulated.json";
import more from "../lib/simulated-more.json";
import type { Doubt } from "../lib/plans";
import { nameOfRace } from "../lib/races";
import { Helmet, type lineUp } from "./bits";

type What = "what_if" | "game";
type Row = { cars: number; outside: string[]; too_wide: string[] };
const row = (kind: What, race: string) => (simulated[kind] as Record<string, Row>)[race] ?? (more as Record<string, Partial<Record<What, Row>>>)[race]?.[kind] ?? { cars: 0, outside: [], too_wide: [] };
/** Whether the simulation fails for a car in this race. Worked out beforehand with the same code, by tools/check-strategy.mjs. */
export const cannot = (kind: What, race: string, code: string): Doubt | null => (row(kind, race).outside.includes(code) ? "outside" : row(kind, race).too_wide.includes(code) ? "wide" : null);
/** The first car that can be simulated, to open the page with. */
export const startWith = (kind: What, race: string, cars: string[]) => cars.find((c) => !cannot(kind, race, c)) ?? cars[0];

/** Shown in place of a result: which cars can be simulated here. */
export function Simulated({ kind, race, cars, people, last, pick }: { kind: What; race: string; cars: string[]; people: ReturnType<typeof lineUp>; last: (c: string) => string; pick: (code: string) => void }) {
  const can = cars.filter((c) => !cannot(kind, race, c)).sort((a, b) => last(a).localeCompare(last(b)));
  return (
    <div className="cannot">
      <p>{can.length} of {cars.length} cars that reached the flag can be simulated at {nameOfRace(race)}. Choose one:</p>
      <ul>{can.map((c) => <li key={c}><button onClick={() => pick(c)}><Helmet who={people.get(c)!} />{last(c)}</button></li>)}</ul>
    </div>
  );
}

/** A race on both dry-weather and wet-weather tyres: the check never covered one, so no plan is offered. */
export const NoPlan = (p: Pick<Shown, "race" | "circuit"> & { id: Page; title: string }) => (
  <Nothing {...p} say="Tyres for the dry and for the wet were both used in this race. Then the track decides who is quick, so no other plan can be simulated." word="No plan to try in changing weather." />
);
