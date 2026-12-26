import { useEffect, useRef } from "react";
import type { Circuit } from "../lib/data";
import { TrackView, type Piece, type Runner } from "../lib/trackview";

/** The circuit on a canvas, with parts of the lap in colour. */
export function useTrack(circuit: Circuit, pieces: Piece[], strong: Set<string>, room?: [number, number], cars?: Runner[]) {
  const canvas = useRef<HTMLCanvasElement>(null), view = useRef<TrackView | null>(null), up = room?.[0], low = room?.[1];
  useEffect(() => {
    const v = new TrackView(canvas.current!, circuit.points, circuit.corners, up === undefined ? undefined : [up, low!]);
    view.current = v;
    return () => { v.destroy(); view.current = null; };
  }, [circuit, up, low]);
  useEffect(() => {
    if (!view.current) return;
    view.current.pieces = pieces;
    view.current.strong = strong;
    if (cars) view.current.runners = () => cars;
    view.current.paint();
  }, [pieces, strong, circuit, up, low, cars]);
  return { canvas, view };
}
