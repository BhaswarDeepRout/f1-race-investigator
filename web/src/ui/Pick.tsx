import { useEffect, useState, type ReactNode } from "react";
import { personOf } from "../lib/grid";
import { keep, recall } from "../lib/settings";
import { Helmet, Plate } from "./bits";
import type { Shown } from "./Feature";
import { useShows } from "./shows";

/** The driver of a page: from the link, else the one chosen before, else the first that has data. */
export function useDriver(codes: string[], asked: string | null): [string, (c: string) => void] {
  const [code, set] = useState(() => [asked, recall("driver"), codes[0]].find((c) => c && codes.includes(c))!);
  useShows([code], codes);
  // A driver from a link stays chosen on the next page, like one that was picked.
  useEffect(() => { if (asked && asked === code) keep("driver", code); }, [asked, code]);
  return [code, (c) => { set(c); keep("driver", c); }];
}
/** The case to open a page with: one of the chosen driver, else the page's own first choice. */
export function firstOf<T>(list: T[], codes: (x: T) => (string | null)[], good: (x: T) => boolean = () => true): number {
  const d = recall("driver"), mine = list.findIndex((x) => d && codes(x).includes(d) && good(x));
  return Math.max(0, mine >= 0 ? mine : list.findIndex(good));
}
export function Pick({ people, year, code, codes, pick, children }: { people: Shown["people"]; year: number; code: string; codes: string[]; pick: (c: string) => void; children?: ReactNode }) {
  const who = people.get(code)!;
  return (
    <div className="who picker">
      <span className="duo"><Helmet who={who} number /><span><b>{personOf(year, code).last}</b><br /><Plate year={year} team={who.team} /></span></span>
      <div className="choose">
        <label className="versus"><span>Driver</span><select value={code} onChange={(e) => pick(e.target.value)}>{codes.map((c) => <option key={c} value={c}>{personOf(year, c).last}</option>)}</select></label>
        {children}
      </div>
    </div>
  );
}
