/** Runs inside index.html before any other code has arrived: writes the title of the page, and asks at once for the files that the page will need. React takes the place of it.
 *  It is copied into the page as text by vite.config.ts, so it may use nothing from outside. */
export function early(d) {
  const [path, asked = ""] = location.hash.replace(/^#\/?/, "").split("?"), [page, second, third] = path.split("/"), groups = ["incidents", "drivers", "constructors", "races"], base = d.base;
  let kept = null;
  try { kept = localStorage.getItem("race"); } catch { /* nothing is stored in this browser */ }
  const known = (id) => d.races.find((r) => r[0] === id), day = d.races[(Math.floor(Date.now() / 864e5) * 7) % d.races.length];
  const feature = d.routes[`${page}/${second}`], group = !feature && groups.includes(page), race = known(feature ? third : page === "replay" || group ? second : null) ?? known(kept) ?? day;
  const kind = feature ? `${page}/${second}` : group ? "group" : page === "replay" && second ? "replay" : page === "how-well" ? "how-well" : "home";
  const ask = (href, as, rel = "preload") => { const l = document.createElement("link"); l.rel = rel; if (as) l.as = as; l.crossOrigin = ""; l.href = base + href; document.head.append(l); };
  for (const i of d.routes[kind] ?? []) ask(`assets/${d.files[i]}`, "", "modulepreload");
  const now = new Date(), two = (n) => String(n).padStart(2, "0"), today = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`, next = kind === "home" ? d.calendar.find((r) => r[0] >= today) : null;
  if (kind !== "how-well") { ask(`data/circuits/${(kind === "home" && next?.[2]) || race[0]}.json`, "fetch"); if (kind !== "replay") ask(`data/home/${race[0]}.json`, "fetch"); }
  if (kind === "home") ask("data/calendar.json", "fetch");
  for (const f of d.wants[kind] ?? []) ask(`data/${f.replace("{id}", race[0]).replace("{year}", race[0].slice(0, 4))}`, "fetch");
  if (kind === "group" && page === "races") ask(`data/races/${race[0]}-start.json`, "fetch");
  if (kind === "replay") ask(`data/races/${race[0]}${/(^|&)(lap|t)=/.test(asked) ? "" : "-start"}.json`, "fetch");
  const title = feature ? d.titles[kind] : group ? page[0].toUpperCase() + page.slice(1) : kind === "how-well" ? "How well does it work?" : kind === "replay" ? (known(second)?.[1] ?? "") : next?.[2] ? next[1] : race[2], h = document.createElement("h1");
  h.textContent = title;
  if (kind === "home" && title.length > 9) h.className = "long";
  if (feature || kind === "replay") h.className = "title";
  const red = group || kind === "how-well", main = red ? `<header class="banner${group ? "" : " works"}"><div class="in"><div>${h.outerHTML}</div></div></header>`
    : kind === "home" ? `<header class="hero"><div class="in"><p class="d">&nbsp;</p>${h.outerHTML}<p class="d">&nbsp;</p></div></header>` : `<div class="in page${feature ? " feature" : ""}"><div class="head">${h.outerHTML}</div><div class="wait">Loading</div></div>`;
  window.__first = main;
  document.getElementById("root").innerHTML = `<nav class="nav${red ? " on-red" : ""}"><div class="in"><a class="brand" href="#/"><i></i>Race Investigator</a></div></nav><main>${main}</main>`;
}
