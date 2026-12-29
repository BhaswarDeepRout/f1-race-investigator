/// <reference types="vitest/config" />
import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** A page's own code is asked for together with the main code, not after it has run: a small script in index.html looks at the address and says which files the page will need. */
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
      const routes: Record<string, string[]> = { replay: of("Replay"), "how-well": of("HowWell"), group: of("Group") };
      for (const [id, page] of Object.entries(file)) if (id !== "replay") routes[features[id].path] = of(page);
      const all = [...new Set(Object.values(routes).flat())], map = Object.fromEntries(Object.entries(routes).map(([k, v]) => [k, v.map((f) => all.indexOf(f))]));
      const font = Object.keys(bundle ?? {}).find((f) => /archivo-latin-wdth-normal.*\.woff2$/.test(f));
      const say = `(()=>{const f=${JSON.stringify(all.map((f) => f.replace("assets/", "")))},r=${JSON.stringify(map)},p=location.hash.replace(/^#\\/?/,"").split("?")[0].split("/");for(const i of r[p[0]+"/"+p[1]]||r[p[0]]||(/^(incidents|drivers|constructors|races)$/.test(p[0])?r.group:[])){const l=document.createElement("link");l.rel="modulepreload";l.crossOrigin="";l.href="/f1-race-investigator/assets/"+f[i];document.head.append(l)}})()`;
      return { html, tags: [...(font ? [{ tag: "link", attrs: { rel: "preload", as: "font", type: "font/woff2", crossorigin: "", href: `/f1-race-investigator/${font}` }, injectTo: "head" as const }] : []), { tag: "script", children: say, injectTo: "head" as const }] };
    } },
  };
}

export default defineConfig({
  base: "/f1-race-investigator/",
  plugins: [react(), early()],
  test: { environment: "node" },
});
