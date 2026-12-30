import official from "./official.json";
import { list, ordinal } from "./say";

/** Cars whose official place differs from their place on the road, with the reason. Made by scripts/153_official_places.py from the published result, race control and the stewards' documents. */
export type Reason = { code: string; road: number; official: number | null; kind: string; seconds?: number; laps?: number; driven?: number; why?: string };
export type Official = { reasons: Reason[]; others: { code: string; road: number; official: number }[] };
export const officialOf = (race: string): Official | null => (official as unknown as Record<string, Official>)[race] ?? null;
type Name = (code: string) => string;

/** What the stewards or the rules did to one car. */
export function reasonSay(r: Reason): string {
  if (r.kind === "disqualified") return `Disqualified: ${r.why}.`;
  if (r.kind === "lap") return `The stewards took ${r.laps === 1 ? "one of the" : `${r.laps} of the`} ${r.driven} laps away, for ${r.why}.`;
  if (r.kind === "time") return `${r.seconds} seconds were added to the race time, for ${r.why}.`;
  return "The car stopped near the end. The official list puts such cars in another order.";
}

/** The official place of one car, if it is another one than on the road. */
export function officialSay(race: string, code: string, last: Name): string | null {
  const o = officialOf(race), mine = o?.reasons.find((r) => r.code === code), other = o?.others.find((r) => r.code === code);
  if (mine) return `Officially ${last(code)} ${mine.official ? `is ${ordinal(mine.official)}` : "has no place"}. ${reasonSay(mine)}`;
  if (!other) return null;
  const by = o!.reasons.filter((r) => r.road < other.road && (r.official === null || r.official > other.official)).map((r) => last(r.code));
  return `Officially ${last(code)} is ${ordinal(other.official)}, because ${list(by)} ${by.length === 1 ? "was" : "were"} moved back or taken out of the result.`;
}
