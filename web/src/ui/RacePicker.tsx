import { useEffect, useMemo, useRef, useState } from "react";
import { featureLink, type Page } from "../lib/route";
import { awaySay, LEFT_OUT, LIST, nameOfRace, raceOf, seeOne, type Race } from "../lib/races";
import { Outline, useData } from "./bits";

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** Races whose name, circuit, country, year or round holds every typed word. */
export const matching = <T extends Pick<Race, "event" | "place" | "words" | "year">>(typed: string, list: T[]) => {
  const want = plain(typed).split(/\s+/).filter(Boolean);
  return list.filter((r) => { const has = `${plain(`${r.event} ${r.place} ${r.words.join(" ")}`)} ${r.year}`.split(/\s+/); return want.every((w) => has.some((x) => x.startsWith(w))); });
};
const SEASONS = [...new Set(LIST.map((r) => r.year))].sort((a, b) => b - a);

/** True after a choice: the page of the new race puts the focus back on this button. */
let back = false;
/** The chosen race, and behind it all races: the season first, then its circuits in the order of the calendar. */
export function RacePicker({ chosen, choose }: { chosen: string; choose: (id: string) => void }) {
  const box = useRef<HTMLDialogElement>(null), [open, set] = useState(false), it = raceOf(chosen), away = awaySay(it), now = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (back) { back = false; now.current!.focus({ preventScroll: true }); } }, [chosen]);
  // With a mouse and a keyboard, typing searches at once. On a touch screen the keyboard would cover the circuits, so there the heading gets the focus.
  useEffect(() => {
    if (!open) return;
    box.current!.showModal();
    box.current!.querySelector<HTMLElement>(matchMedia("(pointer: coarse)").matches ? "h2" : "input")?.focus();
  }, [open]);
  return (
    <>
      <button ref={now} className="race-now" onClick={() => set(true)} aria-haspopup="dialog"><Outline id={chosen} /><span><b>{it?.name ?? "Choose a race"}</b><small>Change race</small></span></button>
      {away && <p className="away">{away}</p>}
      <dialog ref={box} className="races" aria-label="Choose a race" onClose={() => set(false)} onClick={(e) => { if (e.target === box.current) box.current!.close(); }}>
        {open && <Races chosen={chosen} choose={(id) => { box.current!.close(); if (id !== chosen) { back = true; choose(id); } }} close={() => box.current!.close()} />}
      </dialog>
    </>
  );
}

function Races({ chosen, choose, close }: { chosen: string; choose: (id: string) => void; close: () => void }) {
  const lines = useData<Record<string, string>>("outlines.json"), [year, go] = useState(raceOf(chosen)?.year ?? SEASONS[0]), [typed, type] = useState(""), list = useRef<HTMLUListElement>(null);
  const found = useMemo(() => (typed.trim() ? matching(typed, LIST) : LIST.filter((r) => r.year === year)), [typed, year]);
  const gone = typed.trim() ? matching(typed, LEFT_OUT) : LEFT_OUT.filter((r) => r.year === year);
  /** The arrow keys go to the nearest circuit in that direction, as it stands on the screen. */
  const move = (e: React.KeyboardEvent) => {
    const all = [...list.current!.querySelectorAll("button")], at = all.indexOf(document.activeElement as HTMLButtonElement), way = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && !(way && at >= 0)) return;
    e.preventDefault();
    if (at < 0) return void all[0]?.focus();
    if (way) return void all[at + way]?.focus();
    const a = all[at].getBoundingClientRect(), down = e.key === "ArrowDown", rows = all.filter((b) => (down ? b.getBoundingClientRect().top > a.top + 5 : b.getBoundingClientRect().top < a.top - 5));
    const near = rows.sort((p, q) => { const x = p.getBoundingClientRect(), y = q.getBoundingClientRect(); return Math.abs(x.top - a.top) - Math.abs(y.top - a.top) || Math.abs(x.left - a.left) - Math.abs(y.left - a.left); })[0];
    if (near) near.focus(); else if (!down) (e.currentTarget.querySelector("input") as HTMLInputElement).focus();
  };
  return (
    <div className="inner" onKeyDown={move}>
      <div className="top">
        <h2 tabIndex={-1}>Choose a race</h2>
        <button className="b dark" onClick={close}>Close</button>
        <form onSubmit={(e) => { e.preventDefault(); if (typed.trim() && found.length) choose(found[0].id); }}>
          <label><span className="hide">Search by circuit, country or year</span><input type="search" value={typed} onChange={(e) => type(e.target.value)} placeholder="Type a circuit or country" autoComplete="off" enterKeyHint="go" /></label>
        </form>
        <div className="zoom" role="group" aria-label="Season">{SEASONS.map((y) => <button key={y} aria-pressed={!typed.trim() && y === year} onClick={() => { go(y); type(""); }}>{y}<small>{word(LIST.filter((r) => r.year === y).length)}</small></button>)}</div>
      </div>
      <p className="hide" role="status">{found.length} {found.length === 1 ? "race" : "races"}</p>
      <ul ref={list}>{found.map((r) => <li key={r.id}><button aria-current={r.id === chosen || undefined} onClick={() => choose(r.id)}>
        <svg viewBox="0 0 260 112" aria-hidden="true">{lines?.[r.id] && <path d={lines[r.id]} />}</svg><b>{typed.trim() ? r.name : r.place}</b><small>Round {r.round}{r.circuit && `, at ${r.circuit}`}</small></button></li>)}</ul>
      {!found.length && !gone.length && <p className="none">No race for "{typed.trim()}". Try a country, a city or a circuit.</p>}
      {gone.length > 0 && <p className={found.length ? "gone" : "none"}>Left out: {gone.map((r) => `${r.place} ${r.year}, because ${r.why}`).join("; ")}.</p>}
    </div>
  );
}
const word = (n: number) => `${n} ${n === 1 ? "race" : "races"}`;

/** On a page with nothing to show: the nearest race that has something. */
export function SeeOne({ page, race }: { page: Page; race: string }) {
  const it = seeOne(page, race);
  return it ? <>The nearest race with something to show is <a href={featureLink(page, it.id)}>{nameOfRace(it.id)}</a>.</> : null;
}
