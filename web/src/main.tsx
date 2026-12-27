import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";
import { GROUPS, useRoute } from "./lib/route";
import { keep, recall, SettingsProvider, useSettings } from "./lib/settings";
import { Home } from "./pages/Home";
import { Moves, Still } from "./ui/bits";

const Replay = lazy(() => import("./pages/Replay"));
const FEATURES = { teammates: lazy(() => import("./pages/Teammates")), strengths: lazy(() => import("./pages/Strengths")), pace: lazy(() => import("./pages/Pace")), ghost: lazy(() => import("./pages/Ghost")),
  tyres: lazy(() => import("./pages/Tyres")), forecast: lazy(() => import("./pages/Forecast")), pits: lazy(() => import("./pages/Pits")), "what-if": lazy(() => import("./pages/WhatIf")), strategist: lazy(() => import("./pages/Strategist")),
  stewards: lazy(() => import("./pages/Stewards")), consistency: lazy(() => import("./pages/Consistency")), slow: lazy(() => import("./pages/WhySlow")), mistakes: lazy(() => import("./pages/Mistakes")), limits: lazy(() => import("./pages/TrackLimits")),
  fingerprint: lazy(() => import("./pages/Fingerprint")), similar: lazy(() => import("./pages/SimilarLaps")), perfect: lazy(() => import("./pages/PerfectLap")), progress: lazy(() => import("./pages/DriverProgress")), pressure: lazy(() => import("./pages/PressureRain")),
  racecraft: lazy(() => import("./pages/RacecraftPage")), overtake: lazy(() => import("./pages/OvertakeChance")), following: lazy(() => import("./pages/FollowingCar")), safety: lazy(() => import("./pages/SafetyCarLuck")), turning: lazy(() => import("./pages/TurningPoints")),
  fit: lazy(() => import("./pages/TrackFit")), upgrades: lazy(() => import("./pages/UpgradeTracker")), development: lazy(() => import("./pages/DevelopmentRace")), setup: lazy(() => import("./pages/SetupGuess")), reliability: lazy(() => import("./pages/ReliabilityPage")),
  "driver-or-car": lazy(() => import("./pages/DriverOrCar")), "rain-switch": lazy(() => import("./pages/RainSwitch")), season: lazy(() => import("./pages/SeasonWhatIf")), ask: lazy(() => import("./pages/AskRace")), report: lazy(() => import("./pages/RaceReport")),
};

function App() {
  const route = useRoute(), { motion, setMotion } = useSettings();
  const here = route.page === "replay" ? "races" : route.group, One = route.page === "feature" ? FEATURES[route.feature] : null;
  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to the content</a>
      <nav className="nav" aria-label="Pages">
        <div className="in">
          <a className="brand" href="#/"><i />Race Investigator</a>
          <div className="links">
            {GROUPS.map((g) => <a key={g} href={`#/${g}`} aria-current={here === g ? "true" : undefined}>{g[0].toUpperCase() + g.slice(1)}</a>)}
          </div>
          <button className="motion" onClick={() => setMotion(!motion)} aria-pressed={motion} aria-label="Motion">{motion ? <Moves /> : <Still />}<span>Motion {motion ? "on" : "off"}</span></button>
        </div>
      </nav>
      <main id="main" tabIndex={-1} style={{ outline: "none" }}>
        {route.page === "home" ? <Home group={route.group} />
          : <Suspense fallback={<div className="wait">Loading</div>}>
            {route.page === "replay" ? <Replay key={route.race} race={route.race} query={route.query} /> : One && <One key={`${route.feature} ${route.race}`} race={route.race} query={route.query} />}
          </Suspense>}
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

createRoot(document.getElementById("root")!).render(<StrictMode><SettingsProvider><App /></SettingsProvider></StrictMode>);
