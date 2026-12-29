import { createContext, useContext, useEffect } from "react";
import type { Shows } from "../lib/groups";
import type { Shown } from "./Feature";

/** Set by a group page: the feature that opens it says whose laps it shows, so that the whole page is about one driver. */
export const Tell = createContext<((s: Shows) => void) | null>(null);
/** `now`: the drivers this feature shows. `able`: all those it could show for this race. */
export function useShows(now: (string | null | undefined)[], able: (string | null | undefined)[]) {
  const tell = useContext(Tell), key = JSON.stringify([now, [...new Set(able)]].map((l) => l.filter(Boolean)));
  useEffect(() => { if (tell) { const [a, b] = JSON.parse(key) as string[][]; tell({ now: a, able: b }); } }, [tell, key]);
}
/** The drivers of some teams. */
export const crewOf = (people: Shown["people"], teams: string[]) => [...people.values()].filter((p) => teams.includes(p.team)).map((p) => p.code);
