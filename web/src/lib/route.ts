import { useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

export const GROUPS = ["incidents", "drivers", "constructors", "races"] as const;
export type Group = (typeof GROUPS)[number];
export type Route = { page: "home"; group: Group | null } | { page: "replay"; race: string; query: URLSearchParams };

export function parse(hash: string): Route {
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?"), [page, race] = path.split("/");
  if (page === "replay" && race) return { page: "replay", race, query: new URLSearchParams(query) };
  return { page: "home", group: GROUPS.find((g) => g === page) ?? null };
}
let current = location.hash;
const listeners = new Set<() => void>();
addEventListener("hashchange", () => {
  const next = location.hash, samePage = parse(next).page === parse(current).page;
  const show = () => {
    current = next;
    listeners.forEach((f) => f());
  };
  if (!samePage && document.startViewTransition && document.documentElement.dataset.motion !== "off") document.startViewTransition(() => flushSync(show));
  else show();
  if (!samePage) scrollTo({ top: 0, behavior: "instant" });
});
export function useRoute(): Route {
  return parse(useSyncExternalStore((f) => (listeners.add(f), () => listeners.delete(f)), () => current));
}
export function replayLink(race: string, q: Record<string, string | number> = {}): string {
  const s = new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)])).toString();
  return `#/replay/${race}${s ? `?${s}` : ""}`;
}
