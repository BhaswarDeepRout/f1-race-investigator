import features from "./features.json";
import { raceOf } from "./races";

export const GROUPS = ["incidents", "drivers", "constructors", "races"] as const;
export type Group = (typeof GROUPS)[number];
export const PAGES = ["teammates", "pace", "ghost", "strengths", "tyres", "forecast", "pits", "what-if", "strategist", "stewards", "consistency", "slow", "mistakes", "limits", "fingerprint", "similar", "perfect", "progress", "pressure", "racecraft", "overtake", "following", "safety", "turning", "fit", "upgrades", "development", "setup", "reliability", "driver-or-car", "rain-switch", "season", "ask", "report"] as const;
export type Page = (typeof PAGES)[number];
export type Route = { page: "home" } | { page: "lost" } | { page: "works"; query: URLSearchParams } | { page: "group"; group: Group; race: string | null } | { page: "replay"; race: string; query: URLSearchParams } | { page: "feature"; group: Group; feature: Page; race: string | null; query: URLSearchParams };

export function parse(hash: string): Route {
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?"), [page, race, third] = path.split("/");
  if (page === "replay" && race && raceOf(race)) return { page: "replay", race, query: new URLSearchParams(query) };
  const group = GROUPS.find((g) => g === page) ?? null, feature = PAGES.find((p) => p === race && (features[p].path as string) === `${page}/${p}`);
  // A race or a page that is not in the app is said to be missing, and not answered with another one.
  if ((group && race && !feature && !raceOf(race)) || (feature && third && !raceOf(third))) return { page: "lost" };
  if (group && feature) return { page: "feature", group, feature, race: third || null, query: new URLSearchParams(query) };
  if (page === "how-well") return { page: "works", query: new URLSearchParams(query) };
  return group ? { page: "group", group, race: /^\d{4}-/.test(race ?? "") ? race : null } : page ? { page: "lost" } : { page: "home" };
}
export function replayLink(race: string, q: Record<string, string | number> = {}): string {
  const s = new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)])).toString();
  return `#/replay/${race}${s ? `?${s}` : ""}`;
}
export const groupLink = (group: Group, race?: string) => `#/${group}${race ? `/${race}` : ""}`;
/** The link to any finished feature, keeping the race. */
export function featureLink(id: string, race: string, q: Record<string, string | number> = {}): string {
  if (id === "replay") return replayLink(race, q);
  const s = new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)])).toString();
  return `#/${features[id as Page].path}/${race}${s ? `?${s}` : ""}`;
}
