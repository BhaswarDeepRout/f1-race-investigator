import { useEffect, useMemo, useState } from "react";
import { personOf, teamOf } from "../lib/grid";
import { oddSay, raceOf } from "../lib/races";
import { linksSay, span, splitSay, splitWarn, type DriverCar, type Part, type Split } from "../lib/round";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Nothing } from "../ui/Nothing";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "Is it the driver or the car?", LAPS = 10, RED = "#ff3b2e", WHITE = "#f7f5f4";
export default function DriverOrCar({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<DriverCar>(shown && `races/${shown.race.id}-drivercar.json`);
  if (shown && data && !data.drivers.some((d) => d.driver && d.car)) return <Nothing key={shown.race.id} id="driver-or-car" title={TITLE} {...shown} word="Too early in the season." say="The part of the car comes from the dry races of the season before this one, and there were none yet." />;
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}
/** As in timing: a minus is quicker. */
const signed = (v: number) => (Math.abs(v) < 0.005 ? "0.00" : `${v < 0 ? "−" : "+"}${Math.abs(v).toFixed(2)}`);
const val = (p: Part | null) => (p ? `${Math.abs(p[0]).toFixed(2)}%` : "–"), word = (p: Part | null) => (p ? (p[0] < 0 ? "quicker" : "slower") : "");

function Page({ race, circuit, people, data, query }: Shown & { data: DriverCar; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = data.drivers.map((d) => d.code), [code, pick] = useDriver(codes, query.get("d")), me = data.drivers.find((d) => d.code === code)!;
  const [of, list] = useState<"driver" | "car">("driver"), [split, part] = useState(false), { motion } = useSettings();
  useEffect(() => { if (!motion) { part(true); return; } part(false); const k = setTimeout(() => part(true), 900); return () => clearTimeout(k); }, [code, motion]);
  const known = data.drivers.filter((d) => d.driver && d.car), most = Math.max(...known.flatMap((d) => [...d.driver!, ...d.car!, d.driver![0] + d.car![0]].map(Math.abs)));
  // On the real circuit: the lead over a usual driver in the middle car, and what each part gives to it.
  const [cars, pieces] = useMemo(() => {
    if (!me.driver || !me.car) return [[] as Runner[], []];
    const car = (-me.car[0] / 100) * LAPS, own = (-me.driver[0] / 100) * LAPS, base = 0.03 - Math.min(0, car, car + own), a = base + car, b = a + own, who = people.get(code)!, team = teamOf(year, who.team);
    const run: Runner[] = [{ code: "MIDDLE", team, second: false, ghost: true, at: base }, { code, team, second: who.second, ghost: false, from: base, at: b }];
    return [run, [{ from: Math.min(base, a), to: Math.max(base, a), color: WHITE, wide: 11 }, { from: Math.min(a, b), to: Math.max(a, b), color: RED, wide: 6 }]];
  }, [me, people, code, year]);
  const none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: code, ms: 1200 }), sum = me.driver && me.car ? me.driver[0] + me.car[0] : 0, metres = Math.round(((Math.abs(sum) / 100) * LAPS * circuit.length) / 10) * 10;
  const rows: Split[] = of === "driver" ? [...known].sort((a, b) => a.driver![0] - b.driver![0]) : known.filter((d, i) => known.findIndex((x) => x.team === d.team) === i).sort((a, b) => a.car![0] - b.car![0]);
  return (
    <Feature id="driver-or-car" race={race.id} title={TITLE} say={splitSay(data, code, last)} warn={splitWarn(data) ?? oddSay("driver-or-car", raceOf(race.id))}
      facts={[{ value: val(me.driver), label: me.driver ? `${last(code)}'s own part, ${word(me.driver)}` : `${last(code)}: too few races` }, { value: val(me.car), label: me.car ? `The part of the car, ${me.team}: ${word(me.car)}` : "No part for the car" },
        { value: data.links.changed, label: "Drivers who changed teams, which tells driver and car apart" }, { value: `${known.filter((d) => d.apart).length} of ${data.drivers.length}`, label: "Drivers here who can be told apart from a usual driver" }]}
      notes={<details>
        <summary>How driver and car are told apart, and all drivers as a table</summary>
        <div>
          <p>The driver's part comes from qualifying. Every lap time before this race is written as a sum: the driver, the car of that season, how the driver suits that car, how the car's day went, and the rest. Only half of a difference between drivers is believed, because that foretold the gaps between new teammates best. It follows the idea of van Kesteren and Bergkamp (2023), who used finishing places. Ours uses lap times, starts in 2018, and is not a copy.</p>
          <p>{linksSay(data)} Without a driver who changes teams, a quick car and two quick drivers look the same. Not every teammate pair helps: a pair that never meets anyone else says nothing about the rest.</p>
          <p>The ranges are wide, because a season beside a new teammate often turns out differently: {data.checked[0]} of {data.checked[1]} new pairs since 2019 were inside such a range. A driver whose range includes the usual driver "cannot be told apart". A driver needs at least {data.least} dry races.</p>
          <p>The car's part is what is left of its race pace this season, once the parts of its drivers are taken out. The driver's part is the average over all seasons since 2018, so it cannot show someone getting better or worse.</p>
          <table>
            <thead><tr><th scope="col">Driver</th><th scope="col">Driver's part</th><th scope="col">Range</th><th scope="col">Car's part</th><th scope="col">Range</th></tr></thead>
            <tbody>{data.drivers.map((d) => <tr key={d.code}><th scope="row">{last(d.code)}</th>{d.driver && d.car ? <><td>{val(d.driver)} {word(d.driver)}</td><td>{span(d.driver[1], d.driver[2])}</td><td>{val(d.car)} {word(d.car)}</td><td>{span(d.car[1], d.car[2])}</td></> : <td colSpan={4}>{d.races} dry {d.races === 1 ? "race" : "races"}: too few</td>}</tr>)}</tbody>
          </table>
        </div>
      </details>}>
      <div className="chase parted">
        <Pick people={people} year={year} code={code} codes={codes} pick={pick}><div className="zoom" role="group" aria-label="Show"><button aria-pressed={!split} onClick={() => part(false)}>Together</button><button aria-pressed={split} onClick={() => part(true)}>Split</button></div></Pick>
        <div className="diagnose">
          <div className="stays">
            {me.driver && me.car ? <Bars key={code} driver={me.driver} car={me.car} most={most} split={split} apart={me.apart} /> : <p className="none">Too few races to split {last(code)}'s pace.</p>}
            <canvas ref={canvas} className="plan" role="img" aria-label={me.driver ? `The circuit after ${LAPS} laps: ${last(code)} ${metres} metres ${sum < 0 ? "ahead of" : "behind"} a usual driver in the middle car` : "The circuit"} />
            <p className="cap">{me.driver ? `After ${LAPS} laps, ${last(code)} would be about ${metres} metres ${sum < 0 ? "ahead of" : "behind"} a usual driver in the middle car. White is the car's part of that, red the driver's.` : "Nothing to compare on the circuit."}</p>
          </div>
          <div className="pad-top">
            <div className="zoom" role="group" aria-label="List"><button aria-pressed={of === "driver"} onClick={() => list("driver")}>Drivers</button><button aria-pressed={of === "car"} onClick={() => list("car")}>Cars</button></div>
            <p className="ends-of plain"><span>Slower</span><span>Quicker</span></p>
            <ol className="shares apart">{rows.map((d) => { const p = d[of]!, at = (v: number) => 50 - (v / most) * 50; return (
              <li key={of === "driver" ? d.code : d.team}><button aria-pressed={of === "driver" ? d.code === code : d.team === me.team} onClick={() => pick(d.code)} aria-label={`${of === "driver" ? last(d.code) : d.team}: ${val(p)} ${word(p)}, range ${span(p[1], p[2])}`}>
                {of === "driver" ? <span className="hd"><Helmet who={people.get(d.code)!} /><b>{d.code}</b></span> : <Plate year={year} team={d.team} />}
                <span className={of === "car" || d.apart ? "range" : "range vague"}><u style={{ left: "50%" }} /><i style={{ left: `${at(p[2])}%`, width: `${at(p[1]) - at(p[2])}%` }} /><em style={{ left: `${at(p[0])}%` }} /></span><b>{signed(p[0])}</b>
              </button></li>
            ); })}</ol>
            <p className="cap">In percent of a lap time, against the usual {of === "driver" ? "driver" : "car"}. A minus is quicker, a plus is slower. The dot is the best guess, the bar its 95% range.{of === "driver" && known.some((d) => !d.apart) ? " A hollow dot: cannot be told apart from a usual driver." : ""}</p>
          </div>
        </div>
      </div>
    </Feature>
  );
}

/** One result that splits into the driver's part and the car's part. The ranges appear once they are apart. */
function Bars({ driver, car, most, split, apart }: { driver: Part; car: Part; most: number; split: boolean; apart: boolean }) {
  const at = (v: number) => 50 - (v / most) * 50, box = (a: number, b: number) => ({ left: `${Math.min(at(a), at(b))}%`, width: `${Math.abs(at(a) - at(b))}%` }), sum = driver[0] + car[0];
  const range = (p: Part, row: number) => <u key={row} style={{ ...box(p[1], p[2]), top: row * 52 + 31 }} />;
  return (
    <div className={split ? "parting apart" : "parting"} role="img" aria-label={`Together ${val([sum, 0, 0])} ${sum < 0 ? "quicker" : "slower"}. The driver's part: ${span(driver[1], driver[2])}. The car's part: ${span(car[1], car[2])}`}>
      <p className="names" aria-hidden="true"><b>Together</b><b>Driver</b><b>Car</b></p>
      <div className="lanes" aria-hidden="true">
        <s />
        <i className="sum" style={box(0, sum)} />
        <i className="of-car" style={{ ...(split ? box(0, car[0]) : box(0, car[0])), top: split ? 104 : 0 }} />
        <i className="of-driver" style={{ ...(split ? box(0, driver[0]) : box(car[0], sum)), top: split ? 52 : 0 }} />
        {range(driver, 1)}{range(car, 2)}
      </div>
      <p className="names much" aria-hidden="true"><b>{val([sum, 0, 0])}</b><b>{apart ? val(driver) : "unsure"}</b><b>{val(car)}</b></p>
    </div>
  );
}
