import { useEffect, useRef, type CSSProperties } from "react";
import type { Circuit } from "../lib/data";
import { useSettings } from "../lib/settings";
import { TrackView, type Piece, type Runner, type Way } from "../lib/trackview";

/** What makes the map arrive anew: it plays when `key` changes, and never while someone only points at a corner. */
export type Play = { key: string; way?: Way; ms?: number };

/** The circuit on a canvas, with parts of the lap in colour. */
export function useTrack(circuit: Circuit, pieces: Piece[], strong: Set<string>, room?: [number, number], cars?: Runner[], play?: Play) {
  const canvas = useRef<HTMLCanvasElement>(null), view = useRef<TrackView | null>(null), up = room?.[0], low = room?.[1], { motion } = useSettings();
  useEffect(() => {
    const el = canvas.current!, v = new TrackView(el, circuit.points, circuit.corners, up === undefined ? undefined : [up, low!]), stop = () => v.finish();
    view.current = v;
    // The map is as high as this circuit needs on a phone, not as high as the tallest one.
    const xs = circuit.points.filter((_, i) => i % 2 === 0), ys = circuit.points.filter((_, i) => i % 2 === 1);
    (el.style as CSSProperties & CSSStyleDeclaration).setProperty("--shape", String((Math.max(...ys) - Math.min(...ys)) / (Math.max(...xs) - Math.min(...xs))));
    el.addEventListener("pointerdown", stop);
    return () => { el.removeEventListener("pointerdown", stop); v.destroy(); view.current = null; };
  }, [circuit, up, low]);
  useEffect(() => {
    if (!view.current) return;
    view.current.pieces = pieces;
    view.current.strong = strong;
    if (cars) view.current.runners = () => cars;
    view.current.paint();
  }, [pieces, strong, circuit, up, low, cars]);
  const key = play?.key;
  useEffect(() => {
    if (key === undefined || !view.current) return;
    if (motion) view.current.arrive(play!.way ?? "lap", play!.ms ?? 800);
    else view.current.finish();
  }, [key, circuit, motion]); // eslint-disable-line react-hooks/exhaustive-deps
  return { canvas, view };
}
