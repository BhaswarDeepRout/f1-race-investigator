import { useEffect } from "react";
import { GROUPS, groupLink, replayLink } from "../lib/route";
import { nameOfRace, raceOf, raceOfDay } from "../lib/races";
import { recall } from "../lib/settings";
import { Outline } from "../ui/bits";
import { RacePicker } from "../ui/RacePicker";

const WHAT: Record<string, string> = { incidents: "Penalties, slow laps and mistakes", drivers: "Pace, tyres, and who was faster", constructors: "Cars, pit stops and upgrades", races: "Replays, strategy and the season" };
/** For an address that does not exist, or a race that is not in the app. */
export default function Lost() {
  const race = raceOf(recall("race"))?.id ?? raceOfDay();
  useEffect(() => { document.title = "Not found | Race Investigator"; }, []);
  return (
    <div className="in page lost-page">
      <div className="head"><h1 className="title">Off the track</h1></div>
      <p className="lead said">There is no page at this address, or its race is not in the app. Nothing is broken: choose a race, or one of these.</p>
      <div className="lost-race"><RacePicker chosen={race} choose={(id) => { location.hash = groupLink("races", id); }} /><a className="b" href={replayLink(race)}>Watch {nameOfRace(race)}</a></div>
      <ul>{GROUPS.map((g) => <li key={g}><a href={groupLink(g)}><b>{g[0].toUpperCase() + g.slice(1)}</b><span>{WHAT[g]}</span></a></li>)}<li><a href="#/how-well"><b>How well does it work?</b><span>Every check, passed or failed</span></a></li></ul>
      <Outline id={race} />
    </div>
  );
}
