import { lazy } from "../lib/lazy";

/** Every feature is a file of its own, loaded when it is opened. */
export const FEATURES = { teammates: lazy(() => import("../pages/Teammates")), strengths: lazy(() => import("../pages/Strengths")), pace: lazy(() => import("../pages/Pace")), ghost: lazy(() => import("../pages/Ghost")),
  tyres: lazy(() => import("../pages/Tyres")), forecast: lazy(() => import("../pages/Forecast")), pits: lazy(() => import("../pages/Pits")), "what-if": lazy(() => import("../pages/WhatIf")), strategist: lazy(() => import("../pages/Strategist")),
  stewards: lazy(() => import("../pages/Stewards")), consistency: lazy(() => import("../pages/Consistency")), slow: lazy(() => import("../pages/WhySlow")), mistakes: lazy(() => import("../pages/Mistakes")), limits: lazy(() => import("../pages/TrackLimits")),
  fingerprint: lazy(() => import("../pages/Fingerprint")), similar: lazy(() => import("../pages/SimilarLaps")), perfect: lazy(() => import("../pages/PerfectLap")), progress: lazy(() => import("../pages/DriverProgress")), pressure: lazy(() => import("../pages/PressureRain")),
  racecraft: lazy(() => import("../pages/RacecraftPage")), overtake: lazy(() => import("../pages/OvertakeChance")), following: lazy(() => import("../pages/FollowingCar")), safety: lazy(() => import("../pages/SafetyCarLuck")), turning: lazy(() => import("../pages/TurningPoints")),
  fit: lazy(() => import("../pages/TrackFit")), upgrades: lazy(() => import("../pages/UpgradeTracker")), development: lazy(() => import("../pages/DevelopmentRace")), setup: lazy(() => import("../pages/SetupGuess")), reliability: lazy(() => import("../pages/ReliabilityPage")),
  "driver-or-car": lazy(() => import("../pages/DriverOrCar")), "rain-switch": lazy(() => import("../pages/RainSwitch")), season: lazy(() => import("../pages/SeasonWhatIf")), ask: lazy(() => import("../pages/AskRace")), report: lazy(() => import("../pages/RaceReport")),
};
