import { useSyncExternalStore } from "react";
import { flushSync } from "react-dom";
import { parse, type Route } from "./links";

export * from "./links";
const nameOf = (r: Route) => (r.page === "feature" ? r.feature : r.page === "group" ? r.group : r.page);
let current = location.hash;
const listeners = new Set<() => void>();
addEventListener("hashchange", () => {
  const next = location.hash, samePage = nameOf(parse(next)) === nameOf(parse(current));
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
