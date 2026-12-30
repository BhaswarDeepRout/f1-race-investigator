import { lazy as later, type ComponentType, type LazyExoticComponent } from "react";

/** Like React's own `lazy`, but the code can also be asked for before the page is drawn: `load()`. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function lazy<T extends ComponentType<any>>(get: () => Promise<{ default: T }>): LazyExoticComponent<T> & { load: () => Promise<unknown> } {
  let it: Promise<{ default: T }> | null = null;
  const load = () => (it ??= get().catch((e) => { it = null; throw e; }));
  return Object.assign(later(load), { load });
}
