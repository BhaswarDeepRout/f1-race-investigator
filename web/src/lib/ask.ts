/** Ask about a race: finds out what a question is about by its words, and reads the answer from the results of the page it links to. No service and no model. What it does not understand, it says so. */
import { racecraftSay, safetySay, turningSay } from "./chain";
import { limitsSay, mistakeSay, mistakesSay } from "./cases";
import type { Cars, Limits, Mates, Mistakes, Pace, Pits, Perfect, Racecraft, Safety, Turning } from "./data";
import { perfectSay } from "./drivers";
import features from "./features.json";
import grid from "./grid.json";
import type { Page } from "./links";
import names from "./last-names.json";
import { carsSay, list, matesSay, ordinal, paceSay, pitsSay } from "./say";
import { changeSay, reliabilitySay, type Reliability, type Upgrades } from "./season";
import { realRules, standings, type SeasonFile } from "./standings";

export type Kind = "winner" | "podium" | "place" | "grid" | "retired" | "fastest" | "laps" | "stops" | "crew" | "pace" | "mates" | "luck" | "flags" | "passes" | "turning" | "limits" | "change" | "mistakes" | "perfect" | "strengths"
  | "weather" | "standings" | "switch" | "reliability" | "split";
export type Plan = { kind: Kind; race: string; who: string | null };
export type Refusal = { kind: null; why: string };
export type AskCar = { code: string; name: string; place: number | null; end: string | null; why: string | null; grid: number | string | null; first: string | null; stops: [number, string, string][] };
export type ReportFile = {
  record: { title: string; year: number; laps: number; planned: number; podium: { code: string; name: string }[]; fastest: { code: string; name: string; lap: number; time: string } | null; slowed: { kind: string; first: number; last: number }[] };
  cars: AskCar[]; rain: boolean; sentences: Sentence[];
};
export type Sentence = {
  part: string; pattern: string; facts: { file: string; at: string; how: string; v: string }[]; lap: number | null; who: string | null; page?: string; at: number | null; spots: [string, number][]; kind?: string; whole_lap?: boolean;
};
export type Answer = { say: string; page: Page | "replay"; query?: Record<string, string | number>; path: string; who: string | null };

export const ASK_RACES: Record<string, { year: number; name: string; words: string[] }> = {
  "2024-sao-paulo": { year: 2024, name: "São Paulo 2024", words: ["sao paulo", "brazil", "brasil", "brazilian", "interlagos"] },
  "2025-monaco": { year: 2025, name: "Monaco 2025", words: ["monaco", "monte carlo"] },
  "2025-abu-dhabi": { year: 2025, name: "Abu Dhabi 2025", words: ["abu dhabi", "yas marina", "abudhabi"] },
};
const OTHER_RACES = ["bahrain", "sakhir", "jeddah", "saudi", "saudi arabia", "melbourne", "australia", "australian", "suzuka", "japan", "japanese", "shanghai", "china", "chinese", "miami", "imola", "emilia romagna", "montreal", "canada", "canadian",
  "barcelona", "spain", "spanish", "spielberg", "austria", "austrian", "silverstone", "britain", "british", "hungary", "hungarian", "budapest", "hungaroring", "spa", "belgium", "belgian", "zandvoort", "dutch", "netherlands", "monza", "italy", "italian",
  "baku", "azerbaijan", "singapore", "austin", "texas", "united states", "mexico", "mexican", "las vegas", "vegas", "qatar", "lusail", "madrid", "portimao", "portugal", "istanbul", "turkey", "sochi", "russia", "france", "german", "germany", "hockenheim"];
const TEAMS: Record<string, string[]> = {
  McLaren: ["mclaren", "mclarens"], Ferrari: ["ferrari", "ferraris", "scuderia"], Mercedes: ["mercedes", "merc", "silver arrows"], "Red Bull Racing": ["red bull racing", "red bull", "redbull", "red bulls"], "Aston Martin": ["aston martin", "aston martins", "aston"],
  Alpine: ["alpine", "alpines"], Williams: ["williams"], "Haas F1 Team": ["haas"], "Kick Sauber": ["kick sauber", "sauber", "stake"], RB: ["racing bulls", "visa rb", "rb"], "Racing Bulls": ["racing bulls", "visa rb", "rb"],
};
const plain = (s: string) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const LAST = names as Record<string, string>, PEOPLE = grid as unknown as Record<string, { drivers: Record<string, { name: string; last: string }> }>;
/** Drivers of the past whom people ask about, so that a name is not taken for a spelling mistake. */
const PAST = ["schumacher", "senna", "prost", "lauda", "hunt", "mansell", "rosberg", "button", "webber", "massa", "coulthard", "hakkinen", "montoya", "piquet", "fangio", "clark", "stewart", "hill", "villeneuve", "barrichello", "lindblad", "antonio"];

/** One change of a letter is a small mistake: a letter too many, too few, another one, or two swapped. */
export function mistakes(a: string, b: string): number {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array<number>(b.length).fill(0)]);
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
  }
  return d[a.length][b.length];
}
const allowed = (w: string) => (w.length >= 8 ? 2 : w.length >= 5 ? 1 : 0);

/** What each kind of question sounds like, the most particular first. `d` stands for a driver, `t` for a team, `b` for both drivers of a team. */
const KINDS: [Kind, RegExp][] = [
  ["switch", /\b(switch point|crossover|cross over)\b|\b(right|best|correct) (lap|time|moment) (to|for) .*\b(slicks?|intermediates?|inters|wets?|dry tyres)\b|\bwhen\b.*\b(slicks?|intermediates?|inters|wets?)\b.*\b(quicker|faster)\b/],
  ["split", /\b(driver or (the )?car|car or (the )?driver)\b|\bhow much\b.*\b(is|was|due to|down to)\b.*\bcar\b/],
  ["perfect", /\b(perfect|ideal|theoretical) (best )?lap\b|\bbest sectors?\b/],
  ["limits", /\btrack limits?\b|\bdeleted\b|\b(left|leaving|leave|off) the track\b/],
  ["turning", /\bturning points?\b|\b(race|win|victory) (was |is |got |were )?(decided|won and lost|lost and won|turned|tipped|settled)\b|\b(decisive|key|crucial|deciding) (moment|lap|point)\b|\brace turn(ed)?\b|\b(decided|decide|turned|tipped|settled) the (race|win|victory)\b/],
  ["standings", /\b(champion|champions|championship|title|standings|world champion|points?)\b/],
  ["luck", /\b(un)?(lucky|luck|luckiest|unluckiest)\b|\b(gain|gained|gains|profit|profited|benefit|benefited|benefitted|lose|lost|win|won|help|helped)\b.*\b(safety car|vsc)\b|\b(safety car|vsc)\b.*\b(gain|gained|profit|profited|benefit|benefited|lose|lost|help|helped)\b/],
  ["flags", /\b(safety cars?|vsc|red flags?|red flagged|interrupted|suspended|stopped the race|race (was )?stopped)\b/],
  ["crew", /\bpit ?crews?\b|\b(fastest|quickest|slowest|best|quick|fast) (in the )?pit ?(stops?|lane|work)\b|\b(fastest|quickest|slowest|best|quick|fast)\b.*\b(pits|pit lane|pit ?stops?|in the pits)\b|\bt time in the pit lane\b/],
  ["mistakes", /\b(mistakes?|errors?|lock ?ups?|locked up|slides?|spun|spin)\b/],
  ["change", /\bupgrades?\b|\bupdates?\b|\bnew parts?\b|\bt\b.*\b(get|got|become|became|grow|grew|getting)\b.*\b(slower|quicker|faster|better|worse)\b|\bt\b.*\b(improved?|change[ds]? (its|their|in)? ?pace)\b|\bpace change\b/],
  ["reliability", /\b(reliab\w*|unreliab\w*|break ?downs?|broke down|breaks down|technical (failures?|problems?))\b/],
  ["strengths", /\bt\b.*\b(strong|strengths?|weak|weakness\w*|good|bad|corners?|straights?|win time|lose time|gain time)\b|\b(strong|strengths?|weak|weakness\w*|corners?|straights?)\b.*\bt\b/],
  ["passes", /\b(overtakes?|overtaking|overtook|overtaken|passes|passed|pass|passing)\b/],
  ["mates", /\bb\b|\b(team ?mates?|team-mates?)\b|\bt\b.*\b(drivers|pair|duo)\b|\b(drivers|pair|duo)\b.*\bt\b/],
  ["grid", /\b(grid|pole|starting (position|place|spot|slot)|start position)\b|\bd (started?|starts)( from| in| at)?\b|\b(where|what position|which position|which place)\b.*\bd\b.*\bstart(ed)?\b|\bwho started first\b/],
  ["stops", /\b(pit|pits|pitted|pitting|pit ?stops?|stops?|stopped|box|boxed|tyres?|tires?|stints?|compounds?|softs?|mediums?|hards?)\b/],
  ["podium", /\bpodiums?\b|\btop (three|3)\b/],
  ["retired", /\b(dnfs?|retired?|retirements?|retiring|drop out|dropped out|gave up|out of the race|crashed out|(did not|didnt|didn t|not|never) (finish|finished|see the flag))\b/],
  ["fastest", /\b(fastest|quickest|best) (race )?laps?\b|\blap record\b/],
  ["laps", /\bhow many laps\b|\bnumber of laps\b|\blaps (were|was) (there|driven|raced)\b|\bhow long was the race\b|\brace distance\b/],
  ["pace", /\bpace\b|\b(fastest|quickest)( driver| car)?\b|\breally (fast|quick)\b/],
  ["weather", /\b(rain|rained|raining|rainy|weather|wet|dry)\b/],
  ["place", /\bd\b.*\b(finish|finished|result|place|placed|position|end up|ended|come|came|classified|do|did|get|got|win|won)\b|\b(finish|finished|result|place|placed|position|end up|ended|come|came|classified|did|win|won)\b.*\bd\b|^\W*d( race)?\W*$/],
  ["winner", /\b(winner|won|wins?|winning|victory|victorious|came first|finished first|first place|p1)\b/],
];
const NEEDS_DRIVER: Kind[] = ["place", "stops", "perfect"], NEEDS_TEAM: Kind[] = ["change", "strengths", "reliability"];
/** Words that carry no meaning of their own here. A question with other words is not understood. */
const FILLER = new Set(("a an and are as at be been being both but by can could d did do does during each end ever final first for from full get give gp grand had has have highest how i if in into is it its just kind last lap laps many me more most much my of off on one or out over please " +
  "prix race races racing really round same say season see show so some sort t b team teams tell than that the their them then there these they thing this those time times to total under us use used versus vs want was way we went were what whats when where which while who whos whose with would year you your " +
  "drivers driver car cars many lowest number list all any after before between against compare compared comparison difference gap big faster fastest quicker quickest slower slowest quick fast slow better best worst position positions place places information info about f1 formula sunday circuit track grid started start starts starting " +
  "finish finished happen happened happens made make makes set drove drive driven lost lose losing gained gain gains won win use took take takes come came lead led leader leading out behind ahead front next other others two three result results time s re ve ll amount actually again also only due down whole which " +
  "name list up often lucky unlucky reliable unreliable reliability luck back main important moment everyone someone anyone nobody no not everybody person people something anything ago today day weekend here he she him her his us our mine ok okay hi thanks thank know find look looking give got get getting exactly number maximum minimum total " +
  "average early late earlier later new old used using long short high low close far big small large good bad quite very too so than such still always never sometimes per every each both several few " +
  "stood stand standing pitstop pitstops true virtual score scored scores scoring speed").split(" "));
const REFUSE: [RegExp, string][] = [
  [/\b(will|going to|gonna|tomorrow|next (race|year|season|week|weekend)|upcoming|predict|prediction|forecast|bet|odds)\b/, "I only know what has happened in the three races of this app, not what will happen."],
  [/^\W*(why|how come)\b|\bwhy\b/, "I can say what happened, but not why. The data does not hold anyone's reasons."],
  [/\b(better|greatest|best) (driver|than)\b|\b(goat|talented|overrated|underrated|deserved?|should|shouldnt|fair|unfair|wrong|biased?|cheat\w*|favourite|favorite|boring|exciting|opinion|think|robbed|stupid|dirty|blame|fault)\b/, "That is a matter of opinion. I only answer from measured results."],
];
const no = (why: string): Refusal => ({ kind: null, why });

export function understand(question: string, open: string): Plan | Refusal {
  const asked = plain(question).replace(/['’`]s\b/g, "").replace(/n['’]t\b/g, " not").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
  if (!asked) return no("Please type a question.");
  for (const [r, why] of REFUSE) if (r.test(asked)) return no(why);
  // years and races
  const years = [...asked.matchAll(/\b(19|20)\d\d\b/g)].map((m) => Number(m[0]));
  let text = ` ${asked.replace(/\b(19|20)\d\d\b/g, " ")} `.replace(/\s+/g, " ");
  if (years.some((y) => y !== 2024 && y !== 2025)) return no(`I only know ${list(Object.values(ASK_RACES).map((r) => r.name))}.`);
  const vocabulary = new Set([...FILLER, ...words(KINDS.map(([, r]) => r.source).join(" "))]);
  const race = findPlace(text, Object.entries(ASK_RACES).map(([id, r]) => [id, r.words])), other = race ? null : findPlace(text, OTHER_RACES.map((w) => [w, [w]]));
  if (other) return no(`This app has no page about that race. I only know ${list(Object.values(ASK_RACES).map((r) => r.name))}.`);
  if (race) text = text.replace(race.said, " ");
  const id = race?.id ?? (years.length && ASK_RACES[open].year !== years[0] ? Object.keys(ASK_RACES).filter((r) => ASK_RACES[r].year === years[0]).at(-1)! : open), year = ASK_RACES[id].year;
  if (race && years.length && years[0] !== year) return no(`I only know ${ASK_RACES[id].name}, not ${years[0]}.`);
  // teams, then drivers
  const team = findPlace(text, Object.entries(TEAMS).filter(([t]) => t in (grid as unknown as Record<string, { teams: object }>)[year].teams));
  if (team) text = text.replace(team.said, " t ");
  const here = PEOPLE[year].drivers, everyone = { ...PEOPLE["2024"].drivers, ...PEOPLE["2025"].drivers }, out: string[] = [], found: string[] = [];
  const first = (c: string) => plain(everyone[c]?.name ?? "").split(" ")[0], tokens = text.trim().split(" ").filter(Boolean);
  let before: string | null = null;
  for (const w of tokens) {
    const known = vocabulary.has(w), lasts = Object.entries(LAST).map(([c, n]) => [c, plain(n).split(" ").at(-1)!] as const);
    const exact = lasts.find(([, n]) => n === w) ?? (w.length === 3 && !known ? Object.keys(LAST).filter((c) => c.toLowerCase() === w).map((c) => [c, w] as const)[0] : undefined);
    if (!exact && PAST.includes(w)) return no(`I did not find ${w[0].toUpperCase()}${w.slice(1)} in this race.`);
    const near = known || exact ? undefined : lasts.map(([c, n]) => ({ c, off: mistakes(w, n), n })).filter((x) => x.off <= allowed(x.n) && w.length >= 4).sort((a, b) => a.off - b.off)[0], last = exact?.[0] ?? near?.c;
    if (last) {
      if (before && first(last) !== before) return no(`I know no driver with that name.`);
      if (!found.includes(last)) found.push(last);
      if (before) out.pop();
      before = null;
      out.push("d");
      continue;
    }
    const firsts = known ? [] : Object.keys(here).filter((c) => first(c) === w || (w.length >= 5 && mistakes(first(c), w) <= 1));
    if (before) { const c = Object.keys(here).find((x) => first(x) === before)!; if (!found.includes(c)) found.push(c); before = null; }
    if (firsts.length === 1) { before = first(firsts[0]); out.push("d"); continue; }
    if (known || /^\d+$/.test(w)) { out.push(w); continue; }
    const like = w.length >= 4 ? [...vocabulary].filter((v) => v.length >= 4 && Math.abs(v.length - w.length) <= 2 && mistakes(v, w) <= Math.max(allowed(v), v.length >= 4 && w.length >= 5 ? 1 : 0)).sort((a, b) => mistakes(a, w) - mistakes(b, w))[0] : undefined;
    out.push(like ?? `?${w}`);
  }
  if (before) { const c = Object.keys(here).find((x) => first(x) === before)!; if (!found.includes(c)) found.push(c); }
  const strange = out.filter((w) => w.startsWith("?"));
  if (strange.length) return no(`I do not understand "${strange[0].slice(1)}".`);
  const gone = found.find((c) => !(c in here));
  if (gone) return no(`${LAST[gone]} did not race in this one.`);
  let said = out.join(" ").replace(/\bd d\b/g, "d");
  const teams = [...new Set(found.map((c) => teamOfDriver(id, c)))];
  if (found.length === 2) { if (teams.length === 1) said = `${said} b`; else return no("I can only compare two drivers of the same team."); }
  if (found.length > 2) return no("Please ask about one driver, or about two teammates.");
  const kind = KINDS.find(([, r]) => r.test(said))?.[0];
  if (!kind) return no("I did not understand what you want to know.");
  if (NEEDS_DRIVER.includes(kind) && !found.length) return no("Please name a driver.");
  if (NEEDS_TEAM.includes(kind) && !team) { if (!found.length) return no("Please name a team."); }
  const squad = team ? (team.id === "RB" || team.id === "Racing Bulls" ? (year === 2024 ? "RB" : "Racing Bulls") : team.id) : found.length ? teams[0] : null;
  if (kind === "mates" && !squad) return no("Please name a team or one of its drivers.");
  const of = ["change", "strengths", "reliability", "mates"].includes(kind) ? squad : ["place", "grid", "stops", "luck", "passes", "mistakes", "perfect", "standings", "split"].includes(kind) ? found[0] ?? null : null;
  return { kind, race: id, who: of };
}
/** Every word that a pattern can match, with and without its optional last letter. */
const words = (source: string) => (source.replace(/\(un\)\?/g, "un").replace(/\\[bwW]\*?/g, " ").match(/[a-z]{3,}\??/g) ?? []).flatMap((w) => (w.endsWith("?") ? [w.slice(0, -1), w.slice(0, -2)] : [w]));
const rosters: Record<string, Record<string, string>> = {};
/** Who drove for which team in a race. Set once, from the same file as the pages. */
export const setRosters = (r: { id: string; teams: Record<string, string> }[]) => r.forEach((x) => { rosters[x.id] = x.teams; });
const teamOfDriver = (race: string, c: string) => rosters[race]?.[c] ?? "";
/** The longest name in the text, allowing small spelling mistakes in long words. */
function findPlace(text: string, all: [string, string[]][]): { id: string; said: string } | null {
  const tokens = text.trim().split(" ");
  let best: { id: string; said: string; size: number } | null = null;
  for (const [id, names] of all) for (const n of names) {
    const k = n.split(" ").length;
    for (let i = 0; i + k <= tokens.length; i++) {
      const w = tokens.slice(i, i + k).join(" "), ok = w === n || (n.length >= 5 && w[0] === n[0] && mistakes(w, n) <= allowed(n) && !FILLER.has(w));
      if (ok && n.length > (best?.size ?? 0)) best = { id, said: w, size: n.length };
    }
  }
  return best;
}

// --- Answers ---
/** The files an answer needs, beside the report of the race. */
export function files(p: Plan): string[] {
  const one = (k: string) => [`races/${p.race}-${k}.json`];
  switch (p.kind) {
    case "crew": return one("pits");
    case "pace": case "mates": case "limits": case "mistakes": case "perfect": case "turning": case "reliability": return one(p.kind);
    case "luck": return one("safety");
    case "passes": return one("racecraft");
    case "change": return one("upgrades");
    case "strengths": return one("cars");
    case "standings": return [`seasons/${ASK_RACES[p.race].year}.json`];
    case "switch": return ["rain.json"];
    case "split": return one("drivercar");
    default: return [];
  }
}
const lastOf = (c: string) => LAST[c] ?? c, TYRE: Record<string, string> = { S: "soft", M: "medium", H: "hard", I: "intermediate", W: "full wet" };
const PAGE: Record<Kind, Page | "replay"> = {
  winner: "report", podium: "report", place: "report", grid: "report", retired: "report", fastest: "report", laps: "report", flags: "report", weather: "replay", stops: "replay", crew: "pits", pace: "pace", mates: "teammates", luck: "safety", passes: "racecraft",
  turning: "turning", limits: "limits", change: "upgrades", mistakes: "mistakes", perfect: "perfect", strengths: "strengths", standings: "season", switch: "rain-switch", reliability: "reliability", split: "driver-or-car",
};
export const KIND_COUNT = Object.keys(PAGE).length;
export const pageOf = (k: Kind) => PAGE[k];
export const nameOfPage = (p: Page | "replay") => (features as Record<string, { name: string; state: string }>)[p];

export function answer(p: Plan, report: ReportFile, file: unknown): Answer {
  const { record: r, cars } = report, where = ASK_RACES[p.race].name, page = PAGE[p.kind], car = cars.find((c) => c.code === p.who), at = `in ${where}`;
  const done = (say: string, query?: Answer["query"], who: string | null = null): Answer => ({ say, page, query, path: p.race, who: who ?? (query?.d as string | undefined) ?? car?.code ?? null });
  const placed = (c: AskCar) => (c.place ? `finished ${ordinal(c.place)}` : c.end === "DSQ" ? `was disqualified (${c.why})` : c.end === "DNS" ? `did not start (${c.why})` : `did not finish (${c.why})`);
  switch (p.kind) {
    case "winner": return done(`${r.podium[0].name} won ${where}.`, undefined, r.podium[0].code);
    case "podium": return done(`${r.podium[0].name} won ${where}, ahead of ${r.podium[1].name} and ${r.podium[2].name}.`, undefined, r.podium[0].code);
    case "place": return done(`${car!.name} ${placed(car!)} ${at}.`);
    case "grid": {
      const c = car ?? cars.find((x) => x.grid === 1)!;
      return done(`${c.name} ${c.grid === null ? "has no starting place" : c.grid === "pit lane" ? "started from the pit lane" : `started ${ordinal(c.grid as number)}`} ${at}.`, undefined, c.code);
    }
    case "retired": {
      const out = cars.filter((c) => c.end === "DNF" || (c.place !== null && c.why)), not = cars.filter((c) => c.end === "DNS" || c.end === "DSQ");
      return done(`${out.length ? `${list(out.map((c) => `${c.name} (${c.why})`))} stopped before the end ${at}.` : `Every car that started drove to the end ${at}.`}${not.map((c) => ` ${c.name} ${placed(c)}.`).join("")}`);
    }
    case "fastest": return done(`${r.fastest!.name} drove the fastest lap ${at}: ${r.fastest!.time}, on lap ${r.fastest!.lap}.`, undefined, r.fastest!.code);
    case "laps": return done(`${where} had ${r.laps} laps.${r.laps < r.planned ? ` ${r.planned} were planned.` : ""}`);
    case "flags": {
      const said = r.slowed.map((s) => `${s.kind === "red flag" ? "a red flag" : `a ${s.kind}`} ${s.first === s.last ? `on lap ${s.first}` : `from lap ${s.first} to lap ${s.last}`}`);
      return done(`${where}: ${said.length ? list(said) : "no safety car, no virtual safety car and no red flag"}.`.replace(/: (.)/, (_, c: string) => `: ${c}`).replace(`${where}: no safety car`, `No safety car`).replace(/red flag\.$/, (m) => (said.length ? m : `red flag ${at}.`)));
    }
    case "weather": return done(report.rain ? `It rained ${at}: the weather station measured rain during the race.` : `It stayed dry ${at}.`);
    case "stops": {
      const c = car!, real = c.stops.filter(([, k]) => k === "stop" || k === "no tyre change"), red = c.stops.filter(([, k]) => k === "red flag");
      const each = real.map(([lap, k, t]) => `on lap ${lap}${k === "stop" ? ` for ${TYRE[t] ?? "unknown"} tyres` : " without new tyres"}`);
      return done(`${c.name} ${c.first ? `started on ${TYRE[c.first]} tyres and ` : ""}${real.length ? `made ${real.length} pit ${real.length === 1 ? "stop" : "stops"} ${at}: ${list(each)}.` : `made no pit stop while the race was running ${at}.`}${red.map(([lap, , t]) => ` While the race was stopped on lap ${lap}, the car got ${TYRE[t] ?? "unknown"} tyres.`).join("")}`, { d: c.code });
    }
    case "crew": return done(pitsSay(file as Pits, lastOf));
    case "pace": return done(paceSay(file as Pace, lastOf));
    case "mates": { const t = (file as Mates).teams.find((x) => x.team === p.who); return t ? done(matesSay(t, lastOf), { t: t.team }) : done(`${p.who} did not have two drivers with laps to compare ${at}.`); }
    case "luck": {
      const d = file as Safety, all = d.periods.flatMap((q, k) => q.cars.map((c) => ({ c, k }))), mine = p.who ? all.filter((x) => x.c.drv === p.who) : all;
      if (!mine.length) return done(d.periods.length ? `${lastOf(p.who!)} was not running at both ends of a safety car period ${at}.` : `There was no safety car period ${at} that can be measured.`);
      const best = [...mine].sort((a, b) => (p.who ? Math.abs(b.c.places) - Math.abs(a.c.places) : b.c.places - a.c.places))[0];
      return done(safetySay(d, best.k, best.c.drv, lastOf), { d: best.c.drv });
    }
    case "passes": {
      const d = file as Racecraft;
      if (p.who) return done(racecraftSay(d, p.who, lastOf), { d: p.who });
      const most = Math.max(...Object.values(d.drivers).map((x) => x.made)), who = Object.keys(d.drivers).filter((c) => d.drivers[c].made === most);
      return done(`${list(who.map(lastOf))} made the most overtakes on the track ${at}: ${most}${who.length > 1 ? " each" : ""}.`, { d: who[0] });
    }
    case "turning": {
      const d = file as Turning, marked = new Set(d.turns.map(([l, c]) => `${l}${c}`)), all = d.points.filter((x) => marked.has(`${x.lap}${x.code}`)).sort((a, b) => Math.abs(b.after - b.before) - Math.abs(a.after - a.before));
      if (!all.length) return done(`No lap ${at} moved the chances to win enough to be called a turning point.`);
      const rest = [...new Set(all.map((x) => x.lap))].filter((l) => l !== all[0].lap).sort((a, b) => a - b);
      return done(`The largest swing came on lap ${all[0].lap}. ${turningSay(d, all[0].lap, lastOf)}${rest.length ? ` ${rest.length === 1 ? `There was also a turning point on lap ${rest[0]}` : `There were also turning points on laps ${list(rest.map(String))}`}.` : ""}`, { lap: all[0].lap }, all[0].code);
    }
    case "limits": return done(limitsSay(file as Limits, null, lastOf));
    case "change": return done(changeSay(file as Upgrades, p.who!), { t: p.who! });
    case "mistakes": {
      const d = file as Mistakes;
      if (!p.who) return done(mistakesSay(d));
      const mine = d.laps.filter((m) => m.code === p.who);
      return done(mine.length ? `${lastOf(p.who)} has ${mine.length} possible ${mine.length === 1 ? "mistake" : "mistakes"} ${at}. ${mistakeSay([...mine].sort((a, b) => b.lost - a.lost)[0], lastOf)} The data cannot see a locked wheel.` : `No lap of ${lastOf(p.who)} stands out as a possible mistake ${at}.`, { d: p.who });
    }
    case "perfect": { const b = (file as Perfect).sessions.Race.find((x) => x.code === p.who); return b ? done(perfectSay(b, "Race", lastOf), { d: p.who! }) : done(`${lastOf(p.who!)} has no complete lap to work with ${at}.`); }
    case "strengths": return done(carsSay(p.who!, file as Cars), { t: p.who! });
    case "reliability": return done(reliabilitySay(file as Reliability, p.who!, lastOf), { t: p.who! });
    case "standings": {
      const s = file as SeasonFile, all = standings(s, realRules(s.year), "drivers"), me = p.who ? all.find((x) => s.drivers[x.id].code === p.who) : all[0], name = (x: { id: string }) => s.drivers[x.id].name;
      return done(me === all[0] ? `${name(all[0])} became champion in ${s.year} with ${all[0].points} points, ahead of ${name(all[1])} with ${all[1].points}.` : `${name(me!)} finished ${ordinal(me!.place)} in the ${s.year} season with ${me!.points} points. ${name(all[0])} became champion with ${all[0].points}.`);
    }
    case "switch": return done(switchSay((file as Rain).app[p.race]));
    case "split": return done(splitSay(file as DriverCar, p.who, lastOf), p.who ? { d: p.who } : undefined);
  }
}
import { splitSay, switchSay, type DriverCar, type Rain } from "./round";
