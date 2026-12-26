import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import type { Corner } from "../lib/data";
import { useSettings } from "../lib/settings";
import { Wall, whereabouts, type Lap } from "../lib/wall";

/** A speed wall on a canvas, with its live speed, and its button and keys. */
export function useWall(lap: Lap | null, corners: Corner[], centred = false) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const wall = useRef<Wall | null>(null);
  const speed = useRef<HTMLElement>(null);
  const place = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [words, setWords] = useState("");
  const { motion } = useSettings();
  useEffect(() => {
    if (!canvas.current) return;
    const w = new Wall(canvas.current);
    w.centred = centred;
    wall.current = w;
    return () => { w.destroy(); wall.current = null; };
  }, [centred]);
  useEffect(() => { if (wall.current) wall.current.motion = motion; }, [motion]);
  useEffect(() => {
    if (!lap || !wall.current) return;
    let v = "", at = "";
    // Written straight to the page: it changes with every frame.
    wall.current.onSpeed = (s, p) => {
      const a = String(Math.round(s)), b = `km/h, ${whereabouts(corners, p)}`;
      if (a !== v && speed.current) speed.current.textContent = v = a;
      if (b !== at && place.current) place.current.textContent = at = b;
    };
    wall.current.set(lap);
  }, [lap, corners]);
  const toggle = useCallback(() => setOpen((o) => { wall.current?.unroll(!o); return !o; }), []);
  const keys = (e: KeyboardEvent) => {
    const w = wall.current, way = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!w || !way) return;
    e.preventDefault();
    if (e.shiftKey && !open) w.turn(way * 0.08);
    else w.move((((w.at + way * 0.01) % 1) + 1) % 1);
    setWords(`${Math.round(w.speedAt(w.at))} kilometres an hour, ${whereabouts(corners, w.at)}`);
  };
  const slider = { ref: canvas, tabIndex: 0, role: "slider", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.round((wall.current?.at ?? 0) * 100), "aria-valuetext": words || undefined, onKeyDown: keys } as const;
  return { slider, speed, place, open, toggle };
}
