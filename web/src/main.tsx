import { startTransition, StrictMode, Suspense, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";
import { lazy } from "./lib/lazy";
import { GROUPS, parse, useRoute } from "./lib/route";
import { keep, recall, SettingsProvider, useSettings } from "./lib/settings";
import { Moves, Still } from "./ui/bits";
import { FEATURES } from "./ui/pages";

const Home = lazy(() => import("./pages/Home")), Replay = lazy(() => import("./pages/Replay")), GroupPage = lazy(() => import("./pages/Group")), HowWell = lazy(() => import("./pages/HowWell")), Lost = lazy(() => import("./pages/Lost"));

/** What index.html wrote stays until the first page is there. After that a page that is still on its way says so. */
let first: string | null = (window as { __first?: string }).__first ?? null;
function Waiting() {
  useEffect(() => () => { first = null; }, []);
  return first ? <div dangerouslySetInnerHTML={{ __html: first }} /> : <div className="wait">Loading</div>;
}
function App() {
  const route = useRoute(), { motion, setMotion } = useSettings();
  const here = route.page === "replay" ? "races" : route.page === "group" || route.page === "feature" ? route.group : null, One = route.page === "feature" ? FEATURES[route.feature] : null;
  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to the content</a>
      <nav className={route.page === "group" || route.page === "works" ? "nav on-red" : "nav"} aria-label="Pages">
        <div className="in">
          <a className="brand" href="#/"><i />Race Investigator</a>
          <div className="links">
            {GROUPS.map((g) => <a key={g} href={`#/${g}`} aria-current={here === g ? "true" : undefined}>{g[0].toUpperCase() + g.slice(1)}</a>)}
            <a href="#/how-well" aria-current={route.page === "works" ? "true" : undefined}>How well?</a>
          </div>
          <button className="motion" onClick={() => setMotion(!motion)} aria-pressed={motion} aria-label="Motion">{motion ? <Moves /> : <Still />}<span>Motion {motion ? "on" : "off"}</span></button>
        </div>
      </nav>
      <main id="main" tabIndex={-1} style={{ outline: "none" }}>
        <Suspense fallback={<Waiting />}>
            {route.page === "home" ? <Home /> : route.page === "lost" ? <Lost /> : route.page === "group" ? <GroupPage key={route.group} group={route.group} race={route.race} /> : route.page === "works" ? <HowWell query={route.query} />
              : route.page === "replay" ? <Replay key={route.race} race={route.race} query={route.query} /> : One && <One key={`${route.feature} ${route.race}`} race={route.race} query={route.query} />}
        </Suspense>
      </main>
      <footer className="foot">
        <div className="in">
          <p>Unofficial and non-commercial. Not connected to Formula 1, the FIA or any team. Helmets, cars and team plates are original artwork, not real designs.</p>
          <p>Data: <a href="https://github.com/TracingInsights">TracingInsights</a>, under the MIT and Apache 2.0 licences. Results of seasons: <a href="https://github.com/f1db/f1db">F1DB</a>, under CC BY 4.0. Typeface: Archivo, under the SIL Open Font License. Code: <a href="https://github.com/BhaswarDeepRout/f1-race-investigator">GitHub</a>.</p>
        </div>
      </footer>
    </>
  );
}

// A tab that was open while the site was updated asks for files that are gone. Load the new version, but never more than once a minute.
addEventListener("vite:preloadError", (e) => {
  if (Date.now() - Number(recall("reloaded") ?? 0) < 60_000) return;
  e.preventDefault();
  keep("reloaded", String(Date.now()));
  location.reload();
});

// The first page is drawn when its code is there. Until then the title that index.html wrote stays: a waiting screen would be kept by React for a third of a second.
const to = parse(location.hash), page = to.page === "home" ? Home : to.page === "lost" ? Lost : to.page === "group" ? GroupPage : to.page === "works" ? HowWell : to.page === "replay" ? Replay : FEATURES[to.feature];
const root = createRoot(document.getElementById("root")!);
page.load().catch(() => {}).then(() => startTransition(() => root.render(<StrictMode><SettingsProvider><App /></SettingsProvider></StrictMode>)));
