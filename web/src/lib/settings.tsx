import { createContext, useContext, useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from "react";

type Choice = "auto" | "on" | "off";
const Context = createContext<{ motion: boolean; setMotion: (v: boolean) => void }>({ motion: true, setMotion: () => {} });

/** Choices of this visit, for browsers that store nothing. */
const visit = new Map<string, string>(), watching = new Set<() => void>();
export function recall(key: string): string | null {
  try {
    return localStorage.getItem(key) ?? visit.get(key) ?? null;
  } catch {
    return visit.get(key) ?? null;
  }
}
export function keep(key: string, value: string) {
  if (recall(key) === value) return;
  visit.set(key, value);
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private window: the choice lasts for this visit */
  }
  watching.forEach((f) => f());
}
/** A kept choice that stays up to date while the page is open. */
export const useKept = (key: string) => useSyncExternalStore((f) => (watching.add(f), () => watching.delete(f)), () => recall(key));

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [choice, choose] = useState<Choice>(() => (recall("motion") as Choice) ?? "auto");
  const [calm, setCalm] = useState(() => matchMedia("(prefers-reduced-motion: reduce)").matches);
  useEffect(() => {
    const m = matchMedia("(prefers-reduced-motion: reduce)"), f = () => setCalm(m.matches);
    m.addEventListener("change", f);
    return () => m.removeEventListener("change", f);
  }, []);
  const motion = choice === "auto" ? !calm : choice === "on";
  document.documentElement.dataset.motion = motion ? "on" : "off";
  const value = useMemo(() => ({ motion, setMotion: (v: boolean) => { keep("motion", v ? "on" : "off"); choose(v ? "on" : "off"); } }), [motion]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export const useSettings = () => useContext(Context);
