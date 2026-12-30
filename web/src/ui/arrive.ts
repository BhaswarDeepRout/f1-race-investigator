import { useLayoutEffect, useRef, type RefObject } from "react";
import { useSettings } from "../lib/settings";

/** Bars, lines and rows that grow when they come into view. What is still below the screen waits, so that nobody misses it. */
const MOVING = ".axis, .stints, .ribbon, .past, .trace-in, .wear";
export function useArrivals(page: RefObject<HTMLElement | null>) {
  const { motion } = useSettings(), eye = useRef<IntersectionObserver | null>(null), known = useRef(new WeakSet<Element>());
  useLayoutEffect(() => () => { eye.current?.disconnect(); eye.current = null; }, []);
  useLayoutEffect(() => {
    if (!motion || !("IntersectionObserver" in window)) return;
    eye.current ??= new IntersectionObserver((all) => { for (const e of all) if (e.isIntersecting) { e.target.removeAttribute("data-wait"); eye.current?.unobserve(e.target); } }, { rootMargin: "0px 0px -8% 0px" });
    for (const e of page.current?.querySelectorAll(MOVING) ?? []) {
      if (known.current.has(e)) continue;
      known.current.add(e);
      e.setAttribute("data-wait", "");
      eye.current.observe(e);
    }
  });
}

/** Rows that change places glide to their new one. The heights may differ, so they are measured. */
export function useGlide<T extends HTMLElement>(order: string) {
  const list = useRef<T>(null), tops = useRef(new Map<string, number>()), { motion } = useSettings();
  useLayoutEffect(() => {
    for (const li of list.current?.children ?? []) {
      const key = (li as HTMLElement).dataset.key, at = (li as HTMLElement).offsetTop;
      if (!key) continue;
      const was = tops.current.get(key);
      if (motion && was !== undefined && was !== at) li.animate([{ transform: `translateY(${was - at}px)` }, { transform: "none" }], { duration: 450, easing: "cubic-bezier(0.3, 0.8, 0.3, 1)" });
      tops.current.set(key, at);
    }
  }, [order, motion]);
  return list;
}
