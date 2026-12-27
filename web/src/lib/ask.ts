/** Ask about a race: finds out what a question is about by its words, and reads the answer from the results of the page it links to. No service and no model. What it does not understand, it says so. */
import { racecraftSay, safetySay, turningSay } from "./chain";
import { limitsSay, mistakeSay, mistakesSay } from "./cases";
import type { Cars, Limits, Mates, Mistakes, Pace, Pits, Perfect, Racecraft, Safety, Turning } from "./data";
import { perfectSay } from "./drivers";
import features from "./features.json";
import grid from "./grid.json";
import type { Page } from "./links";
import realWords from "./real-words.json";
import names from "./last-names.json";
import { carsSay, list, matesSay, ordinal, paceSay, pitsSay } from "./say";
import { changeSay, reliabilitySay, type Reliability, type Upgrades } from "./season";
import { realRules, standings, type SeasonFile } from "./standings";

export type Kind = "winner" | "podium" | "place" | "grid" | "retired" | "fastest" | "laps" | "stops" | "crew" | "pace" | "mates" | "luck" | "flags" | "passes" | "turning" | "limits" | "change" | "mistakes" | "perfect" | "strengths"
  | "weather" | "standings" | "switch" | "reliability" | "split"
  // answers added after the outside questions of 27 December 2026
  | "finisher" | "last" | "gained" | "led" | "leader" | "lead" | "points" | "wins" | "own-lap" | "slowest-stop" | "overtaken" | "all-passes" | "teams" | "start" | "order" | "team-place";
/** `n` is a place or a lap that was asked for. `both` means that it was not said whether the race or the season is meant. */
export type Plan = { kind: Kind; race: string; who: string | null; also?: string; n?: number; both?: boolean };
export type Refusal = { kind: null; why: string };
export type AskCar = { code: string; name: string; place: number | null; end: string | null; why: string | null; grid: number | string | null; first: string | null; stops: [number, string, string][] };
export type ReportFile = {
  record: { title: string; year: number; laps: number; planned: number; podium: { code: string; name: string }[]; fastest: { code: string; name: string; lap: number; time: string } | null; slowed: { kind: string; first: number; last: number }[];
    event: string; leader: (string | null)[]; led: { code: string; name: string; laps: number }[]; changes: { lap: number; code: string; name: string; old: string; old_name: string; why: string | null }[] };
  cars: AskCar[]; rain: boolean; sentences: Sentence[];
};
export type Sentence = {
  part: string; pattern: string; facts: { file: string; at: string; how: string; v: string }[]; lap: number | null; who: string | null; page?: string; at: number | null; spots: [string, number][]; kind?: string; whole_lap?: boolean;
};
export type Answer = { say: string; page: Page | "replay"; query?: Record<string, string | number>; path: string; who: string | null };

export const ASK_RACES: Record<string, { year: number; name: string; wet?: true; words: string[] }> = {
  "2024-sao-paulo": { year: 2024, name: "São Paulo 2024", wet: true, words: ["sao paulo", "brazil", "brasil", "brazilian", "interlagos"] },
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

/** Words that only hold a sentence together. A word that changes what is asked must never be in this list. */
const GRAMMAR = "a an the this that these those there here it its i me my we you he she him his her they them their of in at on for to from by with into around over and or is was were are be been did do does had has have as s";
const WHO = "who which what driver drivers car cars", RACE = "race grand prix gp", YEAR = "season year", COUNT = "how many number", PIT = "pit pits pitted pitting pitstop pitstops stop stops stopped lane", TYRES = "tyre tyres tire tires", SAFETY = "safety car cars virtual vsc", MADE = "make made get got";
type Named = "nobody" | "driver" | "team" | "two" | "pair" | "any driver";
/** One way to ask for an answer: what it has to sound like, every word that it uses, and who has to be named. `#` is a place such as "third" or "P3", and `0` is another number. */
type Way = { kind: Kind; like: RegExp; words: Set<string>; named: Named; season?: true };
const way = (kind: Kind, named: Named, like: RegExp, ...words: string[]): Way => ({ kind, like, named, words: new Set(words.join(" ").split(" ").filter(Boolean)) });
const inSeason = (w: Way): Way => ({ ...w, season: true });
/** Two teammates are compared if a word says so, or if there is nothing but their names. */
const COMPARE = /^((and|or|the) ?)*$|\b(compared?|comparison|faster|quicker|slower|gap|difference|against|versus|vs)\b/;
/** The most particular first. A way only counts if every word of the question is grammar or one of its own words. */
const WAYS: Way[] = [
  way("switch", "nobody", /\b(switch point|crossover|cross over)\b|\b(right|best|correct) (lap|time|moment)\b.*\b(slicks?|intermediates?|inters|wets?|dry)\b|\bwhen\b.*\b(slicks?|intermediates?|inters|wets?)\b.*\b(quicker|faster)\b/,
    "when what which lap time moment switch point crossover cross change slick slicks intermediate intermediates inters wet wets dry right best correct quicker faster become became", TYRES, RACE),
  way("split", "any driver", /\bdriver\b.*\bcar\b|\bcar\b.*\bdriver\b|\bhow much\b.*\b(pace|speed)\b.*\bcar\b/, "driver car how much due down pace speed is what", RACE),
  way("perfect", "driver", /\b(perfect|ideal|theoretical) (best )?lap\b|\bbest sectors?\b/, "perfect ideal theoretical best lap sector sectors what which time", RACE),
  way("limits", "nobody", /\btrack limits?\b|\bdeleted\b|\b(left|leaving|leave|off) the track\b/, "track limit limits deleted lap laps time times most often whose lost left leave leaving off corner turn where", WHO, COUNT),
  way("turning", "nobody", /\bturning points?\b|\b(decided|decide|turned|turn|tipped|settled)\b|\b(decisive|key|crucial|deciding) (moment|lap|point)\b/, "turning point points decided decide turned turn tipped settled decisive key crucial deciding moment lap win victory when where what which won lost", RACE),
  // the season
  inSeason(way("teams", "nobody", /\b(constructors?|teams?)\b.*\b(champions?|championship|title|standings)\b|\b(champions?|championship|title|standings)\b.*\b(constructors?|teams?)\b/, "who which what won win became become finished came was constructor constructors team teams champion champions championship title standings world place # position", YEAR)),
  inSeason(way("teams", "team", /\b(champions?|championship|title|standings)\b|\bpoints?\b.*\bseason\b|\bseason\b.*\bpoints?\b|\b(finish|finished|place|position|end|ended|come|came)\b.*\bseason\b/, "where which what how many points point score scored get got earn earned total number constructor constructors team teams champion champions championship title standings world place # position win won become finish finished end ended up come came", YEAR)),
  inSeason(way("standings", "nobody", /\b(champions?|championship|title|standings)\b/, "who which what driver drivers won win became become finished came was champion champions championship title standings world place # position", YEAR)),
  inSeason(way("standings", "driver", /\b(champions?|championship|title|standings)\b|\bpoints?\b.*\bseason\b|\bseason\b.*\bpoints?\b|\b(finish|finished|place|position|end|ended|come|came)\b.*\bseason\b/,
    "where which what how many points point score scored get got earn earned total number driver drivers champion champions championship title standings world place # position win won become finish finished end ended up come came", YEAR)),
  way("points", "driver", /\bpoints?\b/, "what points point score scored get got earn earned take took", COUNT, RACE), way("points", "team", /\bpoints?\b/, "what points point score scored get got earn earned take took", COUNT, RACE),
  ...(["nobody", "driver", "team"] as Named[]).map((x) => inSeason(way("wins", x, x === "nobody" ? /\bmost\b.*\b(wins|races|victories)\b|\b(wins|races|victories)\b.*\bmost\b/ : /\b(wins|victories)\b|\b(how many|number)\b.*\b(races|times)\b.*\b(win|won)\b|\b(win|won)\b.*\b(races|times)\b/,
    "wins win won victories races times most take took get got", x === "nobody" ? WHO : "", COUNT, YEAR))),
  // the race
  way("luck", "nobody", /\b(lucky|luck|luckiest)\b|\b(gain|gained|profit|profited|benefit|benefited|benefitted|helped)\b.*\b(safety car|vsc)\b/, "lucky luck luckiest gain gained profit profited benefit benefited benefitted helped most under during places", WHO, SAFETY, RACE),
  way("luck", "driver", /\b(un)?(lucky|luck)\b|\b(gain|gained|profit|profited|benefit|benefited|benefitted|lose|lost|help|helped)\b.*\b(safety car|vsc)\b|\b(safety car|vsc)\b.*\b(gain|gained|profit|profited|benefit|benefited|benefitted|lose|lost|help|helped)\b/,
    "lucky unlucky luck gain gained profit profited benefit benefited benefitted lose lost help helped under during place places", COUNT, SAFETY, RACE),
  way("flags", "nobody", /\b(safety cars?|vsc|red flags?|red flagged|interrupted|suspended|race (was |get |got )?stopped)\b/, "get got red flag flags flagged any when which what lap laps interrupted suspended stopped behind out", COUNT, SAFETY, RACE), way("flags", "nobody", /\bhow long\b.*\b(safety car|vsc|red flag)\b/, "how long red flag out last", SAFETY, RACE),
  way("slowest-stop", "nobody", /\b(slowest|longest)\b.*\b(stops?|pits?|pit ?stops?|pit lane)\b/, "slowest longest time", WHO, PIT, RACE),
  way("crew", "nobody", /\b(pit )?crews?\b/, "crew crews fastest quickest slowest best team teams was", WHO, PIT, RACE), way("crew", "nobody", /\b(fastest|quickest|best)\b.*\b(pits?|stops?|pitstops?)\b/, "fastest quickest best team teams", WHO, PIT, RACE),
  way("crew", "nobody", /\bteams?\b.*\bslowest\b.*\b(pits?|stops?|pitstops?)\b|\bslowest\b.*\b(pits?|stops?|pitstops?)\b.*\bteams?\b/, "slowest team teams which what", PIT),
  way("mistakes", "nobody", /\b(mistakes?|errors?|lock ?ups?|locked up|slides?|spun|spin)\b/, "mistake mistakes error errors lock ups up lockup lockups locked slide slides spin spun", MADE, WHO, COUNT, RACE),
  way("mistakes", "driver", /\b(mistakes?|errors?|lock ?ups?|locked up|slides?|spun|spin)\b/, "what which where mistake mistakes error errors lock ups up lockup lockups locked slide slides spin spun", MADE, COUNT, RACE),
  way("change", "team", /\b(upgrades?|updates?|parts?|improved?)\b|\b(become|became|grow|grew|get|got|getting)\b.*\b(slower|quicker|faster|better|worse)\b|\bchange[ds]?\b.*\bpace\b|\bpace\b.*\bchange[ds]?\b/, "upgrade upgrades update updates new part parts bring brought become became grow grew getting slower quicker faster better worse improve improved change changed changes pace car cars what which during", MADE, YEAR),
  way("reliability", "team", /\b(reliab\w*|unreliab\w*|break ?downs?|broke down|breaks down|break down|technical (failures?|problems?))\b/, "how often reliable unreliable reliability unreliability break breaks broke breakdown breakdowns down technical failure failures problem problems car cars", COUNT, YEAR),
  way("strengths", "team", /\b(strong|strengths?|weak|weakness\w*|good|bad|corners?|straights?|win time|lose time|gain time)\b/, "where which what strong strength strengths weak weakness weaknesses good bad corner corners straight straights win lose gain time car cars", RACE),
  way("start", "nobody", /\b(won|win|best|gained|gain)\b.*(\bstart\b|# lap\b|\blap 0\b|\bopening lap\b)/, "won win best gained gain start # lap 0 opening most places place", WHO, MADE, RACE), way("start", "driver", /\b(gain|gained|lose|lost)\b.*(\bstart\b|# lap\b|\blap 0\b|\bopening lap\b)(?!.*\bfinish)/, "gain gained lose lost start # lap 0 opening places place", COUNT, RACE),
  way("gained", "nobody", /\b(gained|gain|climbed|climb|climber|won|up)\b.*\b(places|positions)\b|\bbiggest (climb|climber)\b/, "gained gain climbed climb climber biggest made up won most places positions start finish", WHO, RACE),
  way("gained", "driver", /\b(gain|gained|lose|lost|climb|climbed|make up|made up|win|won)\b.*\b(places?|positions?)\b|\b(places|positions)\b.*\b(gain|gained|lose|lost|climb|climbed|make up|made up|win|won)\b/, "gain gained lose lost climb climbed make made up win won place places position positions start finish", COUNT, RACE),
  way("leader", "nobody", /\b(led|leading|leader|lead|front)\b.*\blap 0\b|\blap 0\b.*\b(led|leading|leader|lead|front)\b/, "led leading leader lead front lap 0 after end", WHO, RACE),
  way("lead", "driver", /\b(take|took|taken|get|got)\b.*\blead\b/, "when which what lap take took taken get got lead", RACE), way("lead", "nobody", /\blead(er)? changes?\b|\b(lead|leader)\b.*\bchanged?\b/, "lead leader change changes changed when which what lap laps times", COUNT, RACE),
  way("led", "driver", /\b(led|lead|leading|leader|front)\b/, "led lead leading front laps lap", COUNT, RACE), way("led", "nobody", /\b(led|lead|leaders)\b/, "led lead leaders most laps", WHO, RACE),
  way("overtaken", "nobody", /\bmost\b.*\b(overtaken|passed)\b|\b(was|were|been|got) (overtaken|passed)\b/, "overtaken passed most often times got", WHO, RACE),
  way("all-passes", "nobody", /\b(how many|number|total|all)\b.*\b(overtakes?|passes|overtaking)\b|\b(overtakes?|passes)\b.*\btotal\b/, "total all overtakes overtake overtaking passes track", COUNT, RACE),
  way("passes", "nobody", /\bmost\b.*\b(overtakes?|passes|overtook|passed)\b|\b(overtook|passed)\b.*\bmost\b/, "most overtakes overtake overtaking overtook passes passed track", MADE, WHO, RACE),
  way("passes", "driver", /\b(overtakes?|overtaking|overtook|overtaken|passes|passed|pass)\b/, "overtakes overtake overtaking overtook overtaken passes passed pass car cars times track", MADE, COUNT, RACE),
  way("order", "two", /\b(ahead|behind|beat|beaten|before|higher|after)\b/, "finish finished end ended come came ahead behind beat beaten before after higher than who which what driver", RACE),
  way("mates", "pair", COMPARE, "compare compared comparison faster quicker slower gap difference how big between against versus vs than pace speed better team mate mates teammate teammates", WHO, RACE),
  way("mates", "team", /^(?=.*\b(drivers|pair|duo|team ?mates?)\b).*\b(compared?|comparison|faster|quicker|slower|gap|difference|between)\b/, "compare compared comparison faster quicker slower gap difference how big between pace speed team mate mates teammate teammates pair duo", WHO, RACE),
  way("mates", "driver", COMPARE, "compare compared comparison faster quicker slower gap difference how big much between against versus vs than pace speed team mate mates teammate", RACE),
  way("grid", "nobody", /\b(grid|pole|starting|started|starts|start)\b/, "grid pole position place spot slot starting started starts start # won took got", WHO, RACE),
  way("grid", "driver", /\b(grid|pole|starting|started|starts|start)\b/, "where which what grid pole position place spot slot starting started starts start # get got", RACE),
  way("stops", "driver", /\b(pit|pits|pitted|pitting|pit ?stops?|stops?|stopped|box|boxed|tyres?|tires?|stints?|compounds?|softs?|mediums?|hards?|intermediates?|inters|wets?)\b/,
    "when what which lap laps box boxed change changed changes use used run ran start started stint stints compound compounds soft softs medium mediums hard hards intermediate intermediates inters wets times", PIT, TYRES, COUNT, MADE, RACE),
  way("podium", "nobody", /\bpodiums?\b(?!.*0)|\btop three\b/, "podium podiums top three stood stand standing name list finish finished finishers", WHO, MADE, RACE),
  way("team-place", "team", /\b(finish|finished|result|results|place|places|placed|position|positions|podium|end|ended|come|came|win|won)\b/, "where which what how finish finished result results place places placed position positions podium podiums end ended up come came win won # driver drivers car cars", MADE, RACE),
  way("retired", "nobody", /\b(dnfs?|retired?|retirements?|retiring|drop out|dropped out|gave up|out|not (finish|finished))\b/, "dnf dnfs retire retired retirement retirements retiring drop dropped gave up out not finish finished list", WHO, COUNT, RACE),
  way("fastest", "nobody", /\b(fastest|quickest|best) laps?\b/, "fastest quickest best lap laps time set drove did when", WHO, RACE),
  way("own-lap", "driver", /\b(fastest|quickest|best)\b.*\blaps?\b/, "fastest quickest best lap time what which when set drive drove", RACE),
  way("laps", "nobody", /\b(how many|number)\b.*\blaps\b|\brace distance\b/, "laps distance driven raced what", COUNT, RACE),
  way("pace", "nobody", /\bpace\b|\b(fastest|quickest) (driver|car)\b|\bwho (really )?was( really)? (the )?(fastest|quickest)\b/, "pace best true real really fastest quickest", WHO, RACE),
  way("weather", "nobody", /\b(rain|rained|raining|rainy|weather|wet|dry)\b/, "rain rained raining rainy weather wet dry what like any track during", RACE),
  way("finisher", "nobody", /#/, "# place position finish finished finisher come came take took get got end ended up", WHO, RACE), way("last", "nobody", /\blast\b/, "last place position finish finished finisher come came end ended up", WHO, RACE),
  way("place", "driver", /^(?!.*\b(which|what) (race|grand|gp)\b)/, "where which what how # finish finished result results place placed position end ended up come came classified get got win won podium retire retired not dnf last", RACE),
  way("winner", "nobody", /\b(winner|won|wins?|winning|victory|victorious)\b/, "winner won win wins winning victory victorious take took get got", WHO, RACE),
];
const VOCABULARY = new Set([GRAMMAR, ...WAYS.map((w) => [...w.words].join(" "))].join(" ").split(" ")), HARMLESS = new Set(GRAMMAR.split(" "));
/** Real words that look like a spelling mistake of a word above. They are never corrected, because they mean something else. */
const REAL = new Set(realWords);
const ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"];
const REFUSE: [RegExp, string][] = [
  [/\b(will|going to|gonna|tomorrow|next (race|year|season|week|weekend)|upcoming|predict|prediction|forecast|bet|odds)\b/, "I only know what has happened in the three races of this app, not what will happen."],
  [/\b(last|previous) (race|year|season|week|weekend|time)\b/, "I only know the three races of this app. Please name the race."],
  [/^\W*(why|how come)\b|\bwhy\b/, "I can say what happened, but not why. The data does not hold anyone's reasons."],
  [/\b(better|greatest|best) (driver|than)\b|\b(goat|talented|overrated|underrated|deserved?|should|shouldnt|fair|unfair|wrong|biased?|cheat\w*|favourite|favorite|boring|exciting|opinion|think|robbed|stupid|dirty|blame|fault)\b/, "That is a matter of opinion. I only answer from measured results."],
];
const no = (why: string): Refusal => ({ kind: null, why });

export function understand(question: string, open: string): Plan | Refusal {
  const asked = plain(question).replace(/['’`]s\b/g, "").replace(/n['’]t\b/g, " not").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim().replace(/^((please|can you|could you|tell me|show me|give me|do you know) )+/, "");
  if (!asked) return no("Please type a question.");
  for (const [r, why] of REFUSE) if (r.test(asked)) return no(why);
  // years and races
  const years = [...asked.matchAll(/\b(19|20)\d\d\b/g)].map((m) => Number(m[0])), known = list(Object.values(ASK_RACES).map((r) => r.name));
  let text = ` ${asked.replace(/\b(19|20)\d\d\b/g, " ").replace(/\btop 3\b/, "top three")} `.replace(/\s+/g, " ");
  if (years.some((y) => y !== 2024 && y !== 2025)) return no(`I only know ${known}.`);
  if (new Set(years).size > 1) return no("Please ask about one season at a time.");
  const race = findPlace(text, Object.entries(ASK_RACES).map(([id, r]) => [id, r.words])), rest = race ? text.replace(race.said, " ") : text;
  if (findPlace(rest, OTHER_RACES.map((w) => [w, [w]]))) return no(`This app has no page about that race. I only know ${known}.`);
  if (race && findPlace(rest, Object.entries(ASK_RACES).filter(([id]) => id !== race.id).map(([id, r]) => [id, r.words]))) return no("Please ask about one race at a time.");
  text = rest;
  const id = race?.id ?? (years.length && ASK_RACES[open].year !== years[0] ? Object.keys(ASK_RACES).filter((r) => ASK_RACES[r].year === years[0]).at(-1)! : open), year = ASK_RACES[id].year;
  if (race && years.length && years[0] !== year) return no(`I only know ${ASK_RACES[id].name}, not ${years[0]}.`);
  // "in the rain" only describes a race that was wet
  if (ASK_RACES[id].wet) text = text.replace(/\b(the race )?(with|in) (all )?the rain\b/, " ");
  // teams, then drivers
  const squads = Object.entries(TEAMS).filter(([t]) => t in (grid as unknown as Record<string, { teams: object }>)[year].teams), team = findPlace(text, squads);
  if (team) text = text.replace(team.said, " ~t ");
  if (team && findPlace(text, squads.filter(([t]) => t !== team.id))) return no("Please ask about one team at a time.");
  const here = PEOPLE[year].drivers, everyone = { ...PEOPLE["2024"].drivers, ...PEOPLE["2025"].drivers }, out: string[] = [], found: string[] = [], first = (c: string) => plain(everyone[c]?.name ?? "").split(" ")[0];
  let before: string | null = null, n: number | undefined;
  const take = () => { if (before) { const c = Object.keys(here).find((x) => first(x) === before)!; if (!found.includes(c)) found.push(c); before = null; } };
  for (const w of text.trim().split(" ").filter(Boolean)) {
    if (w === "~t") { take(); continue; }
    const nth = ORDINALS.indexOf(w) + 1 || Number(/^p?(\d+)(st|nd|rd|th)?$/.exec(w)?.[1] ?? 0), word = VOCABULARY.has(w), lasts = Object.entries(LAST).map(([c, x]) => [c, plain(x).split(" ").at(-1)!] as const);
    if (nth) { take(); if (n !== undefined) return no("Please ask about one place or one lap at a time."); n = nth; out.push(/^\d+$/.test(w) && !/^(place|position|p)$/.test(out.at(-1) ?? "") ? "0" : "#"); continue; }
    const exact = lasts.find(([, x]) => x === w) ?? (w.length === 3 && !word ? Object.keys(LAST).filter((c) => c.toLowerCase() === w).map((c) => [c, w] as const)[0] : undefined);
    if (!exact && PAST.includes(w)) return no(`I did not find ${w[0].toUpperCase()}${w.slice(1)} in this race.`);
    const near = word || exact || REAL.has(w) ? undefined : lasts.map(([c, x]) => ({ c, off: mistakes(w, x), x })).filter((x) => x.off <= allowed(x.x) && w.length >= 4).sort((a, b) => a.off - b.off)[0], last = exact?.[0] ?? near?.c;
    if (last) {
      if (before && first(last) !== before) return no("I know no driver with that name.");
      if (!found.includes(last)) found.push(last);
      before = null;
      continue;
    }
    take();
    const firsts = word || REAL.has(w) ? [] : Object.keys(here).filter((c) => first(c) === w || (w.length >= 5 && mistakes(first(c), w) <= 1));
    if (firsts.length === 1) { before = first(firsts[0]); continue; }
    const like = !word && !REAL.has(w) && w.length >= 4 ? [...VOCABULARY].filter((v) => v.length >= 4 && Math.abs(v.length - w.length) <= 2 && mistakes(v, w) <= Math.max(allowed(v), w.length >= 5 ? 1 : 0)).sort((a, b) => mistakes(a, w) - mistakes(b, w))[0] : undefined;
    if (!word && !like) return no(`I do not know what "${w}" means here, so I do not guess.`);
    out.push(like ?? w);
  }
  take();
  const gone = found.find((c) => !(c in here));
  if (gone) return no(`${LAST[gone]} did not race in this one.`);
  if (found.length > 2) return no("Please ask about one driver, or about two.");
  const teams = [...new Set(found.map((c) => teamOfDriver(id, c)))], squad = team ? (["RB", "Racing Bulls"].includes(team.id) ? (year === 2024 ? "RB" : "Racing Bulls") : team.id) : null;
  if (squad && found.length && teams.some((t) => t !== squad)) return no(`${LAST[found.find((c) => teamOfDriver(id, c) !== squad)!]} did not drive for ${squad} in this race.`);
  // A driver together with the right team means the driver.
  const said = out.join(" "), named: Named[] = found.length === 2 ? (teams.length === 1 ? ["two", "pair"] : ["two"]) : found.length ? ["driver", "any driver"] : squad ? ["team"] : ["nobody", "any driver"];
  const sounds = WAYS.filter((w) => named.includes(w.named) && w.like.test(said)), left = (w: Way) => out.filter((x) => !HARMLESS.has(x) && !w.words.has(x)), fits = sounds.find((w) => !left(w).length);
  if (!fits) {
    if (found.length === 2 && teams.length === 2) return no("I can only say which of two drivers finished ahead. The pace I only compare between teammates.");
    const close = sounds.map(left).sort((a, b) => a.length - b.length)[0]?.[0];
    if (close) return no(close === "#" || close === "0" ? "I do not know what the number means here, so I do not guess." : `I have no answer that fits the word "${close}" here, so I do not guess.`);
    const open = (x: Named) => WAYS.some((w) => w.named === x && w.like.test(said) && !left(w).length);
    return no(open("driver") ? "Please name a driver." : open("team") ? "Please name a team." : "I did not understand what you want to know.");
  }
  const yearly = !!fits.season;
  if (yearly && race) return no("I only have the standings at the end of a season, not after one race.");
  if (!yearly && years.length && !race && fits.kind !== "change" && fits.kind !== "reliability") {
    if (fits.kind !== "points") return no(`Please name the race in ${years[0]} too.`);
    return { kind: squad && !found.length ? "teams" : "standings", race: id, who: found[0] ?? squad };
  }
  if (fits.kind === "finisher" && n === 1) return { kind: "winner", race: id, who: null };
  const who = fits.kind === "mates" ? squad ?? teams[0] : found[0] ?? squad;
  return { kind: fits.kind, race: id, who: who ?? null, ...(fits.kind === "order" ? { also: found[1] } : {}), ...(n !== undefined && !(fits.kind === "podium") ? { n } : {}), ...(fits.kind === "points" && !race && !out.includes("race") ? { both: true } : {}) };
}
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
      const w = tokens.slice(i, i + k).join(" "), ok = w === n || (n.length >= 5 && w[0] === n[0] && mistakes(w, n) <= allowed(n) && !VOCABULARY.has(w) && !REAL.has(w));
      if (ok && n.length > (best?.size ?? 0)) best = { id, said: w, size: n.length };
    }
  }
  return best;
}

// --- Answers ---
const season = (p: Plan) => `seasons/${ASK_RACES[p.race].year}.json`;
/** The files an answer needs, beside the report of the race. */
export function files(p: Plan): string[] {
  const one = (k: string) => [`races/${p.race}-${k}.json`];
  switch (p.kind) {
    case "crew": return one("pits");
    case "pace": case "mates": case "limits": case "mistakes": case "perfect": case "turning": case "reliability": return one(p.kind);
    case "own-lap": return one("perfect");
    case "slowest-stop": return one("pits");
    case "luck": return one("safety");
    case "passes": case "overtaken": case "all-passes": case "start": return one("racecraft");
    case "change": return one("upgrades");
    case "strengths": return one("cars");
    case "standings": case "teams": case "points": case "wins": return [season(p)];
    case "switch": return ["rain.json"];
    case "split": return one("drivercar");
    default: return [];
  }
}
const lastOf = (c: string) => LAST[c] ?? c, TYRE: Record<string, string> = { S: "soft", M: "medium", H: "hard", I: "intermediate", W: "full wet" };
const PAGE: Record<Kind, Page | "replay"> = {
  winner: "report", podium: "report", place: "report", grid: "report", retired: "report", fastest: "report", laps: "report", flags: "report", weather: "replay", stops: "replay", crew: "pits", pace: "pace", mates: "teammates", luck: "safety", passes: "racecraft",
  turning: "turning", limits: "limits", change: "upgrades", mistakes: "mistakes", perfect: "perfect", strengths: "strengths", standings: "season", switch: "rain-switch", reliability: "reliability", split: "driver-or-car",
  finisher: "report", last: "report", gained: "report", led: "report", leader: "report", lead: "report", order: "report", "team-place": "report", points: "season", wins: "season", teams: "season", "own-lap": "perfect", "slowest-stop": "pits", overtaken: "racecraft", "all-passes": "racecraft", start: "racecraft",
};
export const KIND_COUNT = Object.keys(PAGE).length;
export const pageOf = (k: Kind) => PAGE[k];
export const nameOfPage = (p: Page | "replay") => (features as Record<string, { name: string; state: string }>)[p];

export function answer(p: Plan, report: ReportFile, file: unknown): Answer {
  const { record: r, cars } = report, where = ASK_RACES[p.race].name, page = PAGE[p.kind], car = cars.find((c) => c.code === p.who), at = `in ${where}`;
  const done = (say: string, query?: Answer["query"], who: string | null = null): Answer => ({ say, page, query, path: p.race, who: who ?? (query?.d as string | undefined) ?? car?.code ?? null });
  const placed = (c: AskCar) => (c.place ? `finished ${ordinal(c.place)}` : c.end === "DSQ" ? `was disqualified (${c.why})` : c.end === "DNS" ? `did not start (${c.why})` : `did not finish (${c.why})`);
  const laps = (n: number) => `${n} ${n === 1 ? "lap" : "laps"}`, places = (n: number) => `${n} ${n === 1 ? "place" : "places"}`, stood = cars.filter((c) => c.place).sort((a, b) => a.place! - b.place!);
  const beyond = (n: number, size: number, what: string) => done(`Only ${size} ${what} ${at}, so there is no ${ordinal(n)}.`);
  switch (p.kind) {
    case "finisher": { const c = stood[p.n! - 1]; return c ? done(`${c.name} finished ${ordinal(p.n!)} ${at}.`, undefined, c.code) : beyond(p.n!, stood.length, "cars were classified"); }
    case "last": {
      const c = stood.at(-1)!, not = cars.filter((x) => !x.place);
      return done(`${c.name} was the last of the ${stood.length} classified cars ${at}, in ${ordinal(c.place!)} place.${not.map((x) => ` ${x.name} ${placed(x)}.`).join("")}`, undefined, c.code);
    }
    case "order": {
      const [a, b] = [car!, cars.find((c) => c.code === p.also)!].sort((x, y) => (x.place ?? 99) - (y.place ?? 99));
      return done(!a.place ? `Neither was classified ${at}: ${a.name} ${placed(a)}, and ${b.name} ${placed(b)}.` : `${a.name} finished ahead of ${b.name} ${at}: ${a.name} ${placed(a)}, and ${b.name} ${placed(b)}.`, undefined, a.code);
    }
    case "team-place": { const own = cars.filter((c) => teamOfDriver(p.race, c.code) === p.who); return done(`${p.who} ${at}: ${list(own.map((c) => `${c.name} ${placed(c)}`))}.`, undefined, own[0].code); }
    case "gained": {
      const from = (c: AskCar) => (c.grid === "pit lane" ? "from the pit lane" : `${ordinal(c.grid as number)}`);
      if (car) {
        if (!car.place || typeof car.grid !== "number") return done(`${car.name} ${car.place ? `started ${from(car)} and finished ${ordinal(car.place)}` : placed(car)} ${at}, so there are no places to count from start to finish.`);
        const up = car.grid - car.place;
        return done(`${car.name} ${up ? `${up > 0 ? "gained" : "lost"} ${places(Math.abs(up))}` : "neither gained nor lost a place"} ${at}: started ${from(car)} and finished ${ordinal(car.place)}.`);
      }
      const all = stood.filter((c) => typeof c.grid === "number"), most = Math.max(...all.map((c) => (c.grid as number) - c.place!)), who = all.filter((c) => (c.grid as number) - c.place! === most);
      return done(`${list(who.map((c) => c.name))} gained the most places ${at}: ${most}${who.length > 1 ? " each" : ""}. ${who.map((c) => `${c.name} started ${from(c)} and finished ${ordinal(c.place!)}.`).join(" ")}`, undefined, who[0].code);
    }
    case "led": {
      const mine = r.led.find((x) => x.code === p.who);
      if (car) return done(mine ? `${car.name} led ${mine.laps} of ${laps(r.laps)} ${at}.` : `${car.name} did not lead at the end of any lap ${at}.`);
      return done(`${r.led[0].name} led the most laps ${at}: ${r.led[0].laps} of ${r.laps}.${r.led.length > 1 ? ` ${list(r.led.slice(1).map((x) => `${x.name} led ${x.laps}`))}.` : ""}`, undefined, r.led[0].code);
    }
    case "leader": {
      const c = cars.find((x) => x.code === r.leader[p.n! - 1]);
      return p.n! > r.laps ? done(`${where} had ${r.laps} laps, so there was no lap ${p.n}.`) : c ? done(`${c.name} was in the lead at the end of lap ${p.n} ${at}.`, undefined, c.code) : done(`The timing data does not say who was in the lead on lap ${p.n} ${at}.`);
    }
    case "lead": {
      const how = (x: { why: string | null; old_name: string }) => (x.why === "pit stop" ? `when ${x.old_name} made a pit stop` : `from ${x.old_name}`);
      if (car) {
        const mine = r.changes.filter((x) => x.code === car.code), begin = r.leader[0] === car.code;
        return done(!mine.length && !begin ? `${car.name} did not take the lead ${at}.` : `${car.name} ${begin ? "was in the lead at the end of lap 1" : ""}${begin && mine.length ? ", and " : ""}${mine.length ? `took the lead on ${list(mine.map((x) => `lap ${x.lap} ${how(x)}`))}` : ""} ${at}.`);
      }
      return done(r.changes.length ? `The lead changed ${r.changes.length === 1 ? "once" : `${r.changes.length} times`} ${at}: ${list(r.changes.map((x) => `to ${x.name} on lap ${x.lap}`))}. Only the ends of laps are counted.` : `The lead never changed at the end of a lap ${at}.`);
    }
    case "winner": return done(`${r.podium[0].name} won ${where}.`, undefined, r.podium[0].code);
    case "podium": return done(`${r.podium[0].name} won ${where}, ahead of ${r.podium[1].name} and ${r.podium[2].name}.`, undefined, r.podium[0].code);
    case "place": return done(`${car!.name} ${placed(car!)} ${at}.`);
    case "grid": {
      const c = car ?? cars.find((x) => x.grid === (p.n ?? 1));
      if (!c) return done(`Nobody has ${ordinal(p.n!)} as a starting place ${at}.`);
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
    case "own-lap": {
      const b = (file as Perfect).sessions.Race.find((x) => x.code === p.who), f = r.fastest!;
      const time = (t: number) => `${Math.floor(Math.round(t * 1000) / 60000)}:${((Math.round(t * 1000) % 60000) / 1000).toFixed(3).padStart(6, "0")}`;
      return done(b ? `The best race lap of ${car!.name} ${at} was ${time(b.real)}, on lap ${b.real_lap}. ${f.code === p.who ? "It was the fastest lap of the race." : `The fastest lap of the race was ${f.time}, by ${f.name}.`}` : `${car!.name} has no complete lap to work with ${at}.`, { d: p.who! });
    }
    case "slowest-stop": {
      const all = (file as Pits).stops.filter((s) => s.seconds !== null).sort((a, b) => b.seconds! - a.seconds!), top = all[0], normal = all.find((s) => !s.why), say = (s: Pits["stops"][number]) => `${lastOf(s.code)}'s on lap ${s.lap}, with ${s.seconds!.toFixed(1)} s from pit entry to pit exit`;
      return top ? done(`The slowest pit stop ${at} was ${say(top)}${top.why ? ` (${top.why})` : ""}.${top.why && normal ? ` Without a penalty, a repair or a teammate in the way, it was ${say(normal)}.` : ""}`, undefined, top.code) : done(`There is no pit stop with a time ${at}.`);
    }
    case "overtaken": {
      const d = (file as Racecraft).drivers, most = Math.max(...Object.values(d).map((x) => x.lost)), who = Object.keys(d).filter((c) => d[c].lost === most);
      return done(`${list(who.map(lastOf))} ${who.length > 1 ? "were" : "was"} overtaken most often on the track ${at}: ${most} times${who.length > 1 ? " each" : ""}.`, { d: who[0] });
    }
    case "all-passes": { const n = (file as Racecraft).passes.length; return done(`There ${n === 1 ? "was 1 overtake" : `were ${n} overtakes`} on the track ${at}. Places won on lap 1 or through pit stops are not counted.`); }
    case "start": {
      const d = file as Racecraft;
      if (p.n !== undefined && p.n !== 1) return done("I can only say who gained places on the first lap.");
      if (p.who) return done(racecraftSay(d, p.who, lastOf), { d: p.who });
      const most = Math.max(...Object.values(d.starts).map((x) => x.won)), who = Object.keys(d.starts).filter((c) => d.starts[c].won === most);
      return done(`${list(who.map(lastOf))} gained the most places on the first lap ${at}: ${most}${who.length > 1 ? " each" : ""}.`, { d: who[0] });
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
    case "standings": case "teams": {
      const s = file as SeasonFile, team = p.kind === "teams", all = standings(s, realRules(s.year), team ? "teams" : "drivers"), name = (x: { id: string }) => (team ? s.teams[x.id] : s.drivers[x.id].name), code = (x: { id: string }) => (team ? null : s.drivers[x.id].code), won = team ? "won the teams' championship" : "became champion";
      const me = p.who ? all.find((x) => (team ? s.teams[x.id] : s.drivers[x.id].code) === p.who)! : all[(p.n ?? 1) - 1];
      if (!me) return done(`Only ${all.length} ${team ? "teams" : "drivers"} are in the standings of ${s.year}.`);
      return done(me === all[0] ? `${name(all[0])} ${won} in ${s.year} with ${all[0].points} points, ahead of ${name(all[1])} with ${all[1].points}.`
        : `${name(me)} finished ${ordinal(me.place)} in the ${s.year} ${team ? "teams' championship" : "season"} with ${me.points} points. ${name(all[0])} ${won} with ${all[0].points}.`, undefined, code(me));
    }
    case "wins": {
      const s = file as SeasonFile, team = !!p.who && !car, all = standings(s, realRules(s.year), team ? "teams" : "drivers"), wins = (n: number) => `${n} ${n === 1 ? "Grand Prix" : "Grands Prix"}`;
      if (p.who) { const me = all.find((x) => (team ? s.teams[x.id] : s.drivers[x.id].code) === p.who); return done(`${team ? p.who : lastOf(p.who)} won ${me?.places[0] ? wins(me.places[0]) : "no Grand Prix"} in ${s.year}.`); }
      const most = Math.max(...all.map((x) => x.places[0])), who = all.filter((x) => x.places[0] === most);
      return done(`${list(who.map((x) => s.drivers[x.id].name))} won the most Grands Prix in ${s.year}: ${most}${who.length > 1 ? " each" : ""}.`, undefined, s.drivers[who[0].id].code);
    }
    case "points": {
      const s = file as SeasonFile, race = s.races.find((x) => x.event === r.event)!, rules = realRules(s.year), one = standings({ ...s, races: [{ ...race, sprint: [] }], taken: [], excluded: [] }, rules, car ? "drivers" : "teams"), all = standings(s, rules, car ? "drivers" : "teams");
      const mine = (rows: typeof all) => rows.find((x) => (car ? s.drivers[x.id].code : s.teams[x.id]) === p.who)?.points ?? 0, points = (n: number) => `${n} ${n === 1 ? "point" : "points"}`;
      return done(`${car ? car.name : p.who} scored ${mine(one) ? points(mine(one)) : "no points"} ${at}${race.sprint.length ? ", without the sprint" : ""}${p.both ? `, and ${points(mine(all))} in the whole ${s.year} season` : ""}.`);
    }
    case "switch": return done(switchSay((file as Rain).app[p.race]));
    case "split": return done(splitSay(file as DriverCar, p.who, lastOf), p.who ? { d: p.who } : undefined);
  }
}
import { splitSay, switchSay, type DriverCar, type Rain } from "./round";
