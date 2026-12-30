import { useState, useSyncExternalStore } from "react";
import { opening } from "../lib/opening";

const wide = matchMedia("(min-width: 701px)"), listen = (f: () => void) => (wide.addEventListener("change", f), () => wide.removeEventListener("change", f));
/** True on anything wider than a phone. */
export const useWide = () => useSyncExternalStore(listen, () => wide.matches);
/** A long text. On a phone its first sentences are there, and the rest comes with a tap. */
export function Longer({ text, about }: { text: string; about: string }) {
  const [open, set] = useState(false), whole = useWide(), [first, rest] = opening(text);
  return whole || !rest ? <>{text}</> : <>{open ? text : first} <button className="more" aria-expanded={open} onClick={() => set(!open)}>{open ? "Less" : "Read on"}<span className="hide"> about: {about}</span></button></>;
}
