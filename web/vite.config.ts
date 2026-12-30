/// <reference types="vitest/config" />
import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";
import { early as first } from "./src/early.js";
import { startOf } from "./src/lib/start.js";

const BASE = "/f1-race-investigator/";
/** The title of a page is there before the main code, and the page's own code and data are asked for together with it: a small script in index.html looks at the address. See src/early.js. */
function early(): Plugin {
  return {
    name: "early", apply: "build",
    transformIndexHtml: { order: "post", handler(html, { bundle }) {
      const features = JSON.parse(readFileSync("src/lib/features.json", "utf8")) as Record<string, { path: string }>;
      const file = Object.fromEntries([...readFileSync("src/ui/pages.ts", "utf8").matchAll(/([\w-]+)"?: lazy\(\(\) => import\("\.\.\/pages\/(\w+)"\)\)/g)].map((m) => [m[1], m[2]]));
      const chunks = Object.values(bundle ?? {}).filter((c) => c.type === "chunk"), main = chunks.find((c) => c.isEntry)!.fileName;
      const needs = (name: string, got = new Set<string>()): string[] => {
        const c = chunks.find((x) => x.fileName === name);
        if (!c || name === main || got.has(name)) return [...got];
        got.add(name);
        c.imports.forEach((i) => needs(i, got));
        return [...got];
      };
      const of = (page: string) => {
        const c = chunks.find((x) => x.facadeModuleId?.endsWith(`/pages/${page}.tsx`));
        if (!c) throw new Error(`no file for the page ${page}`);
        return needs(c.fileName);
      };
      const routes: Record<string, string[]> = { home: of("Home"), replay: of("Replay"), "how-well": of("HowWell"), group: of("Group") };
      for (const [id, page] of Object.entries(file)) if (id !== "replay") routes[features[id].path] = of(page);
      const all = [...new Set(Object.values(routes).flat())], map = Object.fromEntries(Object.entries(routes).map(([k, v]) => [k, v.map((f) => all.indexOf(f))]));
      const font = Object.keys(bundle ?? {}).find((f) => /archivo-latin-wdth-normal.*\.woff2$/.test(f));
      const titles = Object.fromEntries(Object.entries(file).filter(([id]) => id !== "replay").map(([id, page]) => {
        const m = readFileSync(`src/pages/${page}.tsx`, "utf8").match(/const TITLE = ("[^"]+")/);
        if (!m) throw new Error(`no title in the page ${page}`);
        return [features[id].path, JSON.parse(m[1]) as string];
      }));
      // The data that a page asks for first, read from its own code. Files that only some races have are left to the page.
      const wants = Object.fromEntries(Object.entries(file).filter(([id]) => id !== "replay").map(([id, page]) => {
        const code = readFileSync(`src/pages/${page}.tsx`, "utf8"), paths = [...code.matchAll(/useData<\w+(?:\[\])?>\([^`"]*[`"]([\w-]+(?:\/\$\{[\w.]+\}(?:-\w+)?)?\.json)[`"]/g)].map((m) => m[1].replace(/\$\{[\w.]*year\}/, "{year}").replace(/\$\{[\w.]*id\}/, "{id}"));
        return [features[id].path, [...new Set(paths)].filter((p) => !p.includes("$") && !p.includes("-before"))];
      }));
      const list = JSON.parse(readFileSync("src/lib/races.json", "utf8")) as { id: string; name: string; place: string; event: string }[], calendar = JSON.parse(readFileSync("public/data/calendar.json", "utf8")).races as { date: string; name: string; circuit: string | null }[];
      const place = (event: string) => list.find((r) => r.event === event)?.place ?? event.replace(" Grand Prix", "");
      const data = { base: BASE, files: all.map((f) => f.replace("assets/", "")), routes: map, wants, titles, races: list.map((r) => [r.id, r.name, r.place]), calendar: calendar.map((r) => [r.date, place(r.name), r.circuit]) };
      return { html, tags: [...(font ? [{ tag: "link", attrs: { rel: "preload", as: "font", type: "font/woff2", crossorigin: "", href: `${BASE}${font}` }, injectTo: "head" as const }] : []),
        { tag: "script", children: `(${first.toString()})(${JSON.stringify(data).replaceAll("<", "\\u003c")})`, injectTo: "body" as const }] };
    } },
  };
}

/** Beside every race, a small file with its first minutes. It is cut here and not saved in the repository, so the race data is there only once. */
function starts(): Plugin {
  const cut = (id: string) => JSON.stringify(startOf(JSON.parse(readFileSync(`public/data/races/${id}.json`, "utf8"))));
  return {
    name: "starts",
    generateBundle() { for (const r of JSON.parse(readFileSync("src/lib/races.json", "utf8")) as { id: string }[]) this.emitFile({ type: "asset", fileName: `data/races/${r.id}-start.json`, source: cut(r.id) }); },
    configureServer(server) { server.middlewares.use((req, res, next) => { const m = req.url?.match(/\/data\/races\/([\w-]+)-start\.json$/); if (m) { res.setHeader("Content-Type", "application/json"); res.end(cut(m[1])); } else next(); }); },
  };
}

export default defineConfig({
  base: BASE,
  plugins: [react(), early(), starts()],
  test: { environment: "node" },
});
