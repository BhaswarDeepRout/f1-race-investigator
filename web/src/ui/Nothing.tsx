import { useMemo } from "react";
import { nameOfRace } from "../lib/races";
import type { Page } from "../lib/route";
import { Feature, type Shown } from "./Feature";
import { SeeOne } from "./RacePicker";
import { useTrack } from "./useTrack";

const NONE = new Set<string>();
/** A page that has nothing to show for this race: why, its circuit, and the nearest race that has something. */
export function Nothing({ id, title, race, circuit, say, word }: Pick<Shown, "race" | "circuit"> & { id: Page; title: string; say: string; word: string }) {
  const nothing = useMemo(() => [], []), { canvas } = useTrack(circuit, nothing, NONE, [40, 40]);
  return (
    <Feature id={id} race={race.id} title={title} say={say}>
      <div className="chase no-plan">
        <canvas ref={canvas} className="plan" role="img" aria-label={`The circuit of ${nameOfRace(race.id)}`} />
        <div className="none-here"><p className="none">{word}</p><p className="cap"><SeeOne page={id} race={race.id} /></p></div>
      </div>
    </Feature>
  );
}
