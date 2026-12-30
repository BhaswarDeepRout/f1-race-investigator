import { ordinal } from "../lib/say";
import { officialOf, reasonSay } from "../lib/official";
import { Helmet, type lineUpOf } from "./bits";

/** After the flag: every car whose official place is not the one it had on the road, and why. */
export function Official({ race, people, last, picked, pick }: { race: string; people: ReturnType<typeof lineUpOf>; last: (c: string) => string; picked: string; pick: (c: string) => void }) {
  const o = officialOf(race);
  if (!o) return null;
  return (
    <section className="official" aria-label="The official result differs">
      <h2>The official result differs</h2>
      <p>The replay shows the order on the road. After the flag, these places changed.</p>
      <ol>
        {o.reasons.map((r) => (
          <li key={r.code}>
            <button aria-pressed={r.code === picked} onClick={() => pick(r.code)}>
              <Helmet who={people.get(r.code)!} number />
              <span className="from"><b>{last(r.code)}</b><span>{ordinal(r.road)} on the road, <strong>{r.official ? `${ordinal(r.official)} officially` : "no official place"}</strong></span></span>
              <span className="why">{reasonSay(r)}</span>
            </button>
          </li>
        ))}
      </ol>
      {o.others.length > 0 && <p className="up"><b>So these cars moved too:</b> {o.others.map((m) => `${last(m.code)} ${m.road} to ${m.official}`).join(", ")}.</p>}
    </section>
  );
}
