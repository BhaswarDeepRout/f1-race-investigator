import { useEffect, useMemo, useState } from "react";
import type { RaceFile } from "../lib/data";
import { Replay as Engine } from "../lib/replay";
import { START } from "../lib/start";
import { useData } from "./bits";

/** The replay of a race. If it begins at the start, its first minutes come first and the rest of the race follows. `whole` tells when all of it is there. */
export function useRace(id: string | null, begin: number | null) {
  const early = begin !== null && begin < START / 2, [first] = useState(early), part = useData<RaceFile>(id && first ? `races/${id}-start.json` : null);
  const all = useData<RaceFile>(id && (!first || part) ? `races/${id}.json` : null), file = part ?? all;
  const engine = useMemo(() => file && new Engine(file), [file]), [filled, fill] = useState<Engine | null>(null);
  useEffect(() => {
    if (!engine || !all) return;
    if (all !== file) engine.fill(all);
    fill(engine);
  }, [engine, all, file]);
  return { file, engine, whole: !!engine && filled === engine };
}
