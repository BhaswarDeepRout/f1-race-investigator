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
import { LIST, type Race } from "./races";
import { changeSay, reliabilitySay, type Development, type Reliability, type Upgrades } from "./season";
import { realRules, standings, type SeasonFile } from "./standings";

export type Kind = "winner" | "podium" | "place" | "grid" | "retired" | "fastest" | "laps" | "stops" | "crew" | "pace" | "mates" | "luck" | "flags" | "passes" | "turning" | "limits" | "change" | "mistakes" | "perfect" | "strengths"
  | "weather" | "standings" | "switch" | "reliability" | "split"
  // answers added after the outside questions of 27 December 2026
  | "finisher" | "last" | "gained" | "led" | "leader" | "lead" | "points" | "wins" | "own-lap" | "slowest-stop" | "overtaken" | "all-passes" | "teams" | "start" | "order" | "team-place"
  // answers added after the second set of outside questions
  | "journey" | "passed-by" | "passed-who" | "last-stop" | "last-tyre" | "stop-count" | "last-pitter" | "users" | "lost" | "podiums" | "most-points" | "after-flag"
  // answers added after the third set of outside questions
  | "behind" | "ahead" | "spells" | "starters" | "tyre-age" | "first-pitter" | "all-stops" | "nth-lap" | "crashed" | "entries" | "improved";
type Rubber = "S" | "M" | "H" | "I" | "W";
/** `n` is a place or a lap that was asked for, and `half` the lap at half distance. `both` means that it was not said whether the race or the season is meant. */
export type Plan = { kind: Kind; race: string; who: string | null; also?: string; n?: number; both?: boolean; tyre?: Rubber; half?: boolean };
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

type Known = Pick<Race, "id" | "name" | "place" | "year" | "words" | "wet">;
let races: Known[] = LIST;
/** Fewer races, for the questions that were written when the app had three. */
export const setRaces = (list: Known[]) => { races = list; };
export const askRaces = () => races;
const raceBy = (id: string) => races.find((r) => r.id === id)!;
/** Every circuit once, with the words for it: a circuit can have a race in more than one year. */
const places = (): [string, string[]][] => [...new Set(races.map((r) => r.place))].map((p) => [p, [...new Set(races.filter((r) => r.place === p).flatMap((r) => r.words))]]);
/** The races of a place that go by this word: "Sakhir" is Bahrain 2025, but not Bahrain 2026, which was run at Sepang. */
const have = (p: { id: string; name: string }) => races.filter((r) => r.place === p.id && r.words.includes(p.name));
/** Of races on one circuit, the open one, then the one of the same season, then the latest. */
const nearest = (list: Known[], open: string) => list.find((r) => r.id === open) ?? list.find((r) => r.year === races.find((x) => x.id === open)?.year) ?? list.at(-1)!;
/** Such as "São Paulo 2024 and 24 races of 2025". */
export function knownRaces(): string {
  const years = [...new Set(races.map((r) => r.year))].map((y) => races.filter((r) => r.year === y));
  return list(years.flatMap((q) => (q.length > 4 ? [`${q.length} races of ${q[0].year}`] : q.map((r) => r.name))));
}
const others = () => { const mine = new Set(races.flatMap((r) => r.words)); return OTHER_RACES.filter((w) => !mine.has(w)); };
const OTHER_RACES = ["bahrain", "sakhir", "jeddah", "saudi", "saudi arabia", "melbourne", "australia", "australian", "suzuka", "japan", "japanese", "shanghai", "china", "chinese", "miami", "imola", "emilia romagna", "montreal", "canada", "canadian",
  "barcelona", "spain", "spanish", "spielberg", "austria", "austrian", "silverstone", "britain", "british", "hungary", "hungarian", "budapest", "hungaroring", "spa", "belgium", "belgian", "zandvoort", "dutch", "netherlands", "monza", "italy", "italian",
  "baku", "azerbaijan", "singapore", "austin", "texas", "united states", "mexico", "mexican", "las vegas", "vegas", "qatar", "lusail", "madrid", "portimao", "portugal", "istanbul", "turkey", "sochi", "russia", "france", "german", "germany", "hockenheim"];
const TEAMS: Record<string, string[]> = {
  McLaren: ["mclaren", "mclarens"], Ferrari: ["ferrari", "ferraris", "scuderia"], Mercedes: ["mercedes", "merc", "silver arrows"], "Red Bull Racing": ["red bull racing", "red bull", "redbull", "red bulls"], "Aston Martin": ["aston martin", "aston martins", "aston"],
  Alpine: ["alpine", "alpines"], Williams: ["williams"], "Haas F1 Team": ["haas"], "Kick Sauber": ["kick sauber", "sauber", "stake"], RB: ["racing bulls", "visa rb", "rb"], "Racing Bulls": ["racing bulls", "visa rb", "rb"],
  Audi: ["audi", "audis"], Cadillac: ["cadillac", "cadillacs", "caddy"],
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
type Way = { kind: Kind; like: RegExp; words: Set<string>; named: Named; season?: true; shape?: RegExp };
const way = (kind: Kind, named: Named, like: RegExp, ...words: string[]): Way => ({ kind, like, named, words: new Set(words.join(" ").split(" ").filter(Boolean)) });
/** Who did it to whom is only in the order of the words. `~d` is where the driver is named. */
const shaped = (shape: RegExp, w: Way): Way => ({ ...w, shape });
const inSeason = (w: Way): Way => ({ ...w, season: true });
/** Two teammates are compared if a word says so, or if there is nothing but their two names. */
const NOTHING = /^((and|or|the) ?)*$/, COMPARE = /\b(compared?|comparison|faster|quicker|slower|gap|difference|against|versus|vs)\b/;
/** The most particular first. A way only counts if every word of the question is grammar or one of its own words. */
const WAYS: Way[] = [
  way("switch", "nobody", /\b(switch point|crossover|cross over)\b|\b(right|best|correct) (lap|time|moment)\b.*\b(slicks?|intermediates?|inters|wets?|dry)\b|\bwhen\b.*\b(slicks?|intermediates?|inters|wets?)\b.*\b(quicker|faster)\b/,
    "when what which lap time moment switch point crossover cross change slick slicks intermediate intermediates inters wet wets dry right best correct quicker faster become became", TYRES, RACE),
  way("split", "any driver", /\bdriver\b.*\bcar\b|\bcar\b.*\bdriver\b|\bhow much\b.*\b(pace|speed)\b.*\bcar\b/, "driver car how much due down pace speed is what", RACE),
  way("perfect", "driver", /\b(perfect|ideal|theoretical) (best )?lap\b|\bbest sectors?\b/, "perfect ideal theoretical best lap sector sectors what which time", RACE),
  way("limits", "nobody", /\btrack limits?\b|\bdeleted\b|\b(left|leaving|leave|off) the track\b/, "track limit limits deleted lap laps time times most often whose lost left leave leaving off corner turn where", WHO, COUNT),
  way("limits", "driver", /\btrack limits?\b|\bdeleted\b/, "track limit limits deleted exceed exceeded exceeding lap laps time times lost any", COUNT, MADE, RACE),
  way("turning", "nobody", /\bturning points?\b|\b(decided|decide|turned|turn|tipped|settled)\b|\b(decisive|key|crucial|deciding) (moment|lap|point)\b/, "turning point points decided decide turned turn tipped settled decisive key crucial deciding moment lap win victory when where what which won lost", RACE),
  shaped(/^who (finished|came|ended up|end up|was|crossed the line)( just| right| directly)? (behind|after) ~d$/, way("behind", "driver", /\b(behind|after)\b/, "who finished came ended up crossed line behind after just right directly", RACE)),
  shaped(/^who (finished|came|ended up|end up|was|crossed the line)( just| right| directly)? (ahead of|before|in front of) ~d$/, way("ahead", "driver", /\b(ahead|before|front)\b/, "who finished came ended up crossed line ahead before front just right directly", RACE)),
  way("starters", "nobody", /\b(start|started|starting)\b.*\b(softs?|mediums?|hards?|intermediates?|inters|wets?)\b/, "start started starting soft softs medium mediums hard hards intermediate intermediates inters full wet wets", WHO, COUNT, TYRES, RACE),
  way("tyre-age", "driver", /\bhow old\b.*\b(tyres?|tires?)\b/, "how old end finish", TYRES, RACE), way("tyre-age", "driver", /\b(tyres?|tires?)\b.*\bhow old\b/, "how old end finish", TYRES, RACE),
  way("nth-lap", "nobody", /# (fastest|quickest|best) lap\b/, "# fastest quickest best lap time set drove did", WHO, RACE),
  way("crashed", "nobody", /\bcrash(ed|es)?\b/, "crash crashed crashes any", WHO, COUNT, MADE, RACE),
  way("entries", "nobody", /\bhow many\b.*\b(cars|drivers)\b.*\b(start|started|raced|took part)\b/, "start started raced took part cars drivers", COUNT, RACE),
  // the season
  inSeason(way("improved", "nobody", /\bteams?\b.*\b(improved?|developed)\b.*\bmost\b|\bmost improved team\b/, "which what who team teams improve improved developed most car during", YEAR)),
  inSeason(way("teams", "nobody", /\bteams?\b.*\bmost\b.*\bpoints\b.*\b(season|year)\b/, "which what team teams most points score scored earn earned take took", MADE, YEAR)),
  inSeason(way("standings", "nobody", /\bmost\b.*\bpoints\b.*\bseason\b/, "most points score scored get got earn earned", WHO, YEAR)),
  ...(["nobody", "driver", "team"] as Named[]).map((x) => inSeason(way("podiums", x, x === "nobody" ? /\bmost\b.*\bpodiums?\b/ : /\bpodiums\b|\b(how many|number)\b.*\bpodium\b/, "podiums podium finishes take took", x === "nobody" ? `most ${WHO}` : "", COUNT, MADE, YEAR))),
  inSeason(way("teams", "nobody", /\b(constructors?|teams?)\b.*\b(champions?|championship|title|standings)\b|\b(champions?|championship|title|standings)\b.*\b(constructors?|teams?)\b/, "who which what won win became become finished came was constructor constructors team teams champion champions championship title standings world place # position", YEAR)),
  inSeason(way("teams", "team", /\b(champions?|championship|title|standings)\b|\bpoints?\b.*\bseason\b|\bseason\b.*\bpoints?\b|\b(finish|finished|place|position|end|ended|come|came)\b.*\bseason\b/, "where which what how many points point score scored get got earn earned total number constructor constructors team teams champion champions championship title standings world place # position win won become finish finished end ended up come came", YEAR)),
  inSeason(way("standings", "nobody", /\b(champions?|championship|title|standings)\b/, "who which what driver drivers won win became become finished came was champion champions championship title standings world place # position", YEAR)),
  inSeason(way("standings", "driver", /\b(champions?|championship|title|standings)\b|\bpoints?\b.*\bseason\b|\bseason\b.*\bpoints?\b|\b(finish|finished|place|position|end|ended|come|came)\b.*\bseason\b/,
    "where which what how many points point score scored get got earn earned total number driver drivers champion champions championship title standings world place # position win won become finish finished end ended up come came", YEAR)),
  way("most-points", "nobody", /\bmost\b.*\bpoints\b/, "most points score scored earn earned take took", WHO, MADE, RACE),
  ...(["driver", "team"] as Named[]).map((x) => way("points", x, /\bwhat\b.*\bscored?\b(?!.*\bpoints?\b)/, "what score scored", RACE)),
  way("points", "driver", /\bpoints?\b/, "what points point score scored get got earn earned take took", COUNT, RACE), way("points", "team", /\bpoints?\b/, "what points point score scored get got earn earned take took", COUNT, RACE),
  ...(["nobody", "driver", "team"] as Named[]).map((x) => inSeason(way("wins", x, x === "nobody" ? /\bmost\b.*\b(wins|races|victories)\b|\b(wins|races|victories)\b.*\bmost\b/ : /\b(wins|victories)\b|\b(how many|number)\b.*\b(races|times)\b.*\b(win|won)\b|\b(win|won)\b.*\b(races|times)\b/,
    "wins win won victories races times most take took get got", x === "nobody" ? WHO : "", COUNT, YEAR))),
  // the race
  way("after-flag", "nobody", /\b(led|lead|leading|leader|front)\b.*\bafter\b.*\bred flag\b/, "led lead leading leader front after red flag", WHO, RACE),
  way("luck", "nobody", /\b(lucky|luck|luckiest)\b|\b(gain|gained|profit|profited|benefit|benefited|benefitted|helped)\b.*\b(safety car|vsc)\b/, "lucky luck luckiest gain gained profit profited benefit benefited benefitted helped most under during places", WHO, SAFETY, RACE),
  way("luck", "driver", /\b(un)?(lucky|luck)\b|\b(gain|gained|profit|profited|benefit|benefited|benefitted|lose|lost|help|helped)\b.*\b(safety car|vsc)\b|\b(safety car|vsc)\b.*\b(gain|gained|profit|profited|benefit|benefited|benefitted|lose|lost|help|helped)\b/,
    "lucky unlucky luck gain gained profit profited benefit benefited benefitted lose lost help helped under during place places", COUNT, SAFETY, RACE),
  way("flags", "nobody", /\b(safety cars?|vsc|red flags?|red flagged|interrupted|suspended|race (was |get |got )?stopped)\b/, "get got red flag flags flagged any when which what lap laps interrupted suspended stopped behind out", COUNT, SAFETY, RACE), way("flags", "nobody", /\bhow long\b.*\b(safety car|vsc|red flag)\b/, "how long red flag out last", SAFETY, RACE),
  way("stop-count", "nobody", /\b0 (pit )?(stops?|pitstops?)\b/, "0", WHO, COUNT, PIT, MADE, RACE),
  way("first-pitter", "nobody", /#.*\b(pit|pits|pitted|box|boxed|pitstop|stop)\b|\b(pit|pitted|boxed|stop|stopped)\b.*#/, "# box boxed when lap", WHO, PIT, MADE, RACE),
  way("all-stops", "nobody", /\b(how many|number|total)\b.*\b(stops|pitstops)\b/, "total altogether all", COUNT, PIT, MADE, RACE),
  way("last-pitter", "nobody", /\b(last|final)\b.*\b(pit|pits|pitted|box|boxed|pitstop|stop)\b|\b(pitted|boxed)\b.*\blast\b/, "last final box boxed", WHO, PIT, MADE, RACE),
  way("last-stop", "driver", /\b(last|final)\b.*\b(pit|pits|pitted|box|boxed|pitstop|stop)\b/, "when what which lap last final box boxed", PIT, MADE, RACE),
  way("last-tyre", "driver", /^(?=.*\b(tyres?|tires?|compound|softs?|mediums?|hards?|intermediates?|inters|wets?)\b).*\b(finish|finished|end|ended)\b/,
    "what which compound finish finished end ended up use used soft softs medium mediums hard hards intermediate intermediates inters full wet wets", TYRES, RACE),
  way("users", "nobody", /\b(used|use|ran|run|fitted)\b.*\b(softs?|mediums?|hards?|intermediates?|inters|wets?)\b/, "used use ran run fitted soft softs medium mediums hard hards intermediate intermediates inters full wet wets anyone anybody any", WHO, COUNT, TYRES, RACE),
  way("slowest-stop", "nobody", /\b(slowest|longest)\b.*\b(stops?|pits?|pit ?stops?|pit lane)\b/, "slowest longest time", WHO, PIT, RACE),
  way("crew", "nobody", /\b(pit )?crews?\b/, "crew crews fastest quickest slowest best team teams was", WHO, PIT, RACE), way("crew", "nobody", /\b(fastest|quickest|best)\b.*\b(pits?|stops?|pitstops?)\b/, "fastest quickest best team teams", WHO, PIT, RACE),
  way("crew", "nobody", /\bteams?\b.*\bslowest\b.*\b(pits?|stops?|pitstops?)\b|\bslowest\b.*\b(pits?|stops?|pitstops?)\b.*\bteams?\b/, "slowest team teams which what", PIT),
  way("mistakes", "nobody", /\b(mistakes?|errors?|lock ?ups?|locked up|slides?|spun|spin)\b/, "mistake mistakes error errors lock ups up lockup lockups locked slide slides spin spun", MADE, WHO, COUNT, RACE),
  way("mistakes", "driver", /\b(mistakes?|errors?|lock ?ups?|locked up|slides?|spun|spin)\b/, "what which where mistake mistakes error errors lock ups up lockup lockups locked slide slides spin spun", MADE, COUNT, RACE),
  way("change", "team", /\b(upgrades?|updates?|parts?|improved?)\b|\b(become|became|grow|grew|get|got|getting)\b.*\b(slower|quicker|faster|better|worse)\b|\bchange[ds]?\b.*\bpace\b|\bpace\b.*\bchange[ds]?\b/, "upgrade upgrades update updates new part parts bring brought become became grow grew getting slower quicker faster better worse improve improved change changed changes pace car cars what which during", MADE, YEAR),
  way("reliability", "team", /\b(reliab\w*|unreliab\w*|break ?downs?|broke down|breaks down|break down|technical (failures?|problems?))\b/, "how often reliable unreliable reliability unreliability break breaks broke breakdown breakdowns down technical failure failures problem problems car cars", COUNT, YEAR),
  way("strengths", "team", /\b(strong|strengths?|weak|weakness\w*|good|bad|corners?|straights?|win time|lose time|gain time)\b/, "where which what strong strength strengths weak weakness weaknesses good bad corner corners straight straights win lose gain time car cars", RACE),
  way("start", "nobody", /\b(won|win|best|gained|gain)\b.*(\bstart\b|# lap\b|\blap 0\b|\bopening lap\b)/, "won win best gained gain start # lap 0 opening most places place positions position", WHO, MADE, RACE), way("start", "driver", /\b(gain|gained|lose|lost)\b.*(\bstart\b|# lap\b|\blap 0\b|\bopening lap\b)(?!.*\bfinish)/, "gain gained lose lost start # lap 0 opening places place positions position", COUNT, RACE),
  way("gained", "nobody", /\b(gained|gain|climbed|climb|climber|won|up)\b.*\b(places|positions)\b|\bbiggest (climb|climber)\b/, "gained gain climbed climb climber biggest made up won most places positions start finish", WHO, RACE),
  way("gained", "nobody", /\b(moved|went|came|climbed) up\b.*\bmost\b|\bmost\b.*\b(moved|went|came|climbed) up\b/, "moved went came climbed up most", WHO, RACE), way("lost", "nobody", /\bbiggest losers?\b/, "biggest loser losers", WHO, RACE),
  way("lost", "nobody", /\b(lost|lose|dropped)\b.*\b(places|positions)\b(?!.*\bstart\b(?!.*\bfinish\b))/, "lost lose dropped most places positions start finish", WHO, RACE),
  way("journey", "driver", /\b(start|started|starts|starting|grid)\b.*\b(finish|finished|end|ended)\b|\b(finish|finished|end|ended)\b.*\b(start|started|starts|starting|grid)\b/, "where which what how position place grid start started starts starting finish finished end ended up", RACE),
  way("gained", "driver", /\b(gain|gained|lose|lost|climb|climbed|make up|made up|win|won)\b.*\b(places?|positions?)\b|\b(places|positions)\b.*\b(gain|gained|lose|lost|climb|climbed|make up|made up|win|won)\b/, "gain gained lose lost climb climbed make made up win won place places position positions start finish", COUNT, RACE),
  way("leader", "nobody", /\b(led|leading|leader|lead|front)\b.*\b(half ?way|half distance|half time)\b|\b(half ?way|half distance)\b.*\b(led|leading|leader|lead|front)\b/, "led leading leader lead front half way halfway distance time mark stage point", WHO, RACE),
  way("leader", "nobody", /\b(led|leading|leader|lead|front)\b.*\blap 0\b|\blap 0\b.*\b(led|leading|leader|lead|front)\b/, "led leading leader lead front lap 0 after end", WHO, RACE),
  way("lead", "driver", /\b(take|took|taken|get|got)\b.*\blead\b/, "when which what lap take took taken get got lead", RACE), way("lead", "nobody", /\blead(er)? changes?\b|\b(lead|leader)\b.*\bchanged?\b/, "lead leader change changes changed when which what lap laps times", COUNT, RACE),
  way("spells", "driver", /\bhow many times\b.*\b(led|lead|leading|front)\b/, "times led lead leading front", COUNT, RACE), way("led", "driver", /\b(how many|number)\b.*\blaps\b.*#/, "# laps place", COUNT, RACE),
  way("led", "driver", /\b(led|lead|leading|leader|front)\b/, "led lead leading front laps lap ever", COUNT, RACE), way("led", "nobody", /\b(led|lead|leaders)\b/, "led lead leaders most laps", WHO, RACE),
  way("overtaken", "nobody", /\bmost\b.*\b(overtaken|passed)\b|\b(was|were|been|got) (overtaken|passed)\b/, "overtaken passed most often times got", WHO, RACE),
  way("all-passes", "nobody", /\b(how many|number|total|all|any)\b.*\b(overtakes?|passes|overtaking)\b|\b(overtakes?|passes)\b.*\btotal\b/, "total all any overtakes overtake overtaking passes track", COUNT, RACE),
  shaped(/^(who|which (driver|car)s?|what (driver|car)s?|how many (people|drivers|cars))( has| have| had| did)? (overtook|overtaken|overtake|passed|pass|got past) ~d\b|^(who|whom|by whom|by who) (was|got) ~d (overtaken|passed)\b|^did (anyone|anybody|someone) (overtake|pass|get past) ~d$/,
    way("passed-by", "driver", /\b(overtook|overtaken|overtake|passed|pass|past)\b/, "overtook overtaken overtake passed pass past whom people track anyone anybody someone", COUNT, WHO, MADE, RACE)),
  shaped(/^(who|whom|which (driver|car)s?|what (driver|car)s?) (did|has|had) ~d (overtake|overtook|overtaken|pass|passed|get past|got past)\b|^did ~d (overtake|pass|get past) (anyone|anybody|someone)\b/,
    way("passed-who", "driver", /\b(overtook|overtaken|overtake|passed|pass|past)\b/, "overtook overtaken overtake passed pass past whom track anyone anybody someone", WHO, MADE, RACE)),
  way("passes", "nobody", /\bmost\b.*\b(overtakes?|passes|overtook|passed)\b|\b(overtook|passed)\b.*\bmost\b/, "most overtakes overtake overtaking overtook passes passed track", MADE, WHO, RACE),
  way("passes", "driver", /\b(overtakes?|overtaking|overtook|overtaken|passes|passed|pass)\b/, "overtakes overtake overtaking overtook overtaken passes passed pass car cars times track", MADE, COUNT, RACE),
  way("order", "two", /\b(ahead|behind|beat|beaten|before|higher|after)\b/, "finish finished end ended come came ahead behind beat beaten before after higher than who which what driver", RACE),
  way("mates", "pair", new RegExp(`${NOTHING.source}|${COMPARE.source}`), "compare compared comparison faster quicker slower gap difference how big much between against versus vs than pace speed better team mate mates teammate teammates", WHO, RACE),
  way("mates", "team", /^(?=.*\b(drivers|pair|duo|team ?mates?)\b).*\b(compared?|comparison|faster|quicker|slower|gap|difference|between)\b/, "compare compared comparison faster quicker slower gap difference how big between pace speed team mate mates teammate teammates pair duo", WHO, RACE),
  way("mates", "team", /\bwhich\b.*\b(faster|quicker|slower)\b/, "which driver car faster quicker slower", RACE),
  way("mates", "driver", COMPARE, "compare compared comparison faster quicker slower gap difference how big much between against versus vs than pace speed team mate mates teammate", RACE),
  way("grid", "nobody", /\b(grid|pole|starting|started|starts|start)\b/, "grid pole position place spot slot starting started starts start # won took got", WHO, RACE),
  way("grid", "driver", /\b(grid|pole|starting|started|starts|start)\b/, "where which what grid pole position place spot slot starting started starts start # get got", RACE),
  way("stops", "driver", /\b(pit|pits|pitted|pitting|pit ?stops?|stops?|stopped|box|boxed|tyres?|tires?|stints?|compounds?|softs?|mediums?|hards?|intermediates?|inters|wets?)\b/,
    "when what which lap laps box boxed change changed changes use used run ran start started stint stints compound compounds soft softs medium mediums hard hards intermediate intermediates inters wets times once twice", PIT, TYRES, COUNT, MADE, RACE),
  way("podium", "nobody", /\bpodiums?\b(?!.*0)|\btop three\b/, "podium podiums top three stood stand standing name list finish finished finishers", WHO, MADE, RACE),
  way("team-place", "team", /^$|\b(finish|finished|result|results|place|places|placed|position|positions|podium|end|ended|come|came|win|won)\b/, "where which what how finish finished result results place places placed position positions podium podiums end ended up come came win won # driver drivers car cars both", MADE, RACE),
  way("retired", "nobody", /\b(dnfs?|retired?|retirements?|retiring|drop out|dropped out|gave up|out|not (finish|finished))\b/, "dnf dnfs retire retired retirement retirements retiring drop dropped gave up out not finish finished list", WHO, COUNT, RACE),
  way("fastest", "nobody", /\b(fastest|quickest|best) laps?\b/, "fastest quickest best lap laps time set drove did when", WHO, RACE),
  way("own-lap", "driver", /\b(fastest|quickest|best)\b.*\blaps?\b/, "fastest quickest best lap time what which when set drive drove", RACE), way("own-lap", "driver", /\bhow (quick|fast)\b.*\b(fastest|quickest|best)\b.*\blap\b/, "how quick fast fastest quickest best lap", RACE),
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
  [/\b(will|going to|gonna|tomorrow|next (race|year|season|week|weekend)|upcoming|predict|prediction|forecast|bet|odds)\b/, "I can't look ahead. I only know what happened in the races of this app."],
  [/\b(last|previous) (race|year|season|week|weekend|time)\b/, "I only know the races of this app. Please name the race."],
  [/^\W*(why|how come)\b|\bwhy\b/, "I can tell you what happened, but not why. The data doesn't hold anyone's reasons."],
  [/\b(better|greatest|best) (driver|than)\b|\b(goat|talented|overrated|underrated|deserved?|should|shouldnt|fair|unfair|wrong|biased?|cheat\w*|favourite|favorite|boring|exciting|opinion|think|robbed|stupid|dirty|blame|fault)\b/, "That's a matter of opinion, and I only have measured results."],
];
/** Things people ask about that no answer covers. Only used when nothing matched. */
const NOT_YET: [RegExp, string][] = [
  [/\bold\b.*\b(tyres?|tires?|softs?|mediums?|hards?|inters|rubber)\b|\b(tyres?|tires?|softs?|mediums?|hards?|inters|rubber)\b.*\bold\b/, "I can only tell you how old one driver's tyres were at the end of the race."],
  [/\bpoles\b|\bpole positions\b/, "I only know who started first in the races of this app, not the poles of a whole season."], [/\b(how long|duration)\b.*\b(race|grand prix|take|took|last|lasted)\b/, "I don't know how long the race took, only how many laps it had."],
  [/\b(penalt\w*|penali[sz]ed|investigat\w*|stewards?|reprimand\w*|warnings?)\b/, "I can't tell you about penalties yet."],
  [/\b(temperature|temperatures|degrees|hot|cold|wind|windy|humid\w*)\b/, "I can't tell you how warm or windy it was, only whether it rained."],
  [/\blapped\b/, "I can't tell you yet which cars were lapped."], [/\brookies?\b/, "I don't know which drivers were rookies."], [/\blap record\b/, "I don't know the lap record here, only the fastest lap of this race."],
  [/\b(average|averages|mean)\b/, "I can't work out averages for you yet."], [/\bchances?\b/, "I can't tell you about chances yet."], [/\b(how many corners|how long is|circuit|track length)\b/, "I can't tell you about the circuit itself yet."],
  [/\b(gap|how far|margin|by how much|by much|seconds|close)\b/, "I can't tell you the gaps at the finish yet."], [/\b(qualify|qualifying|qualified|practice|sprint|q[123]|friday|saturday)\b/, "I can only tell you about the race itself, not about qualifying, practice or the sprint."],
  [/\b(radio|engineers?|interview|said|told|tell)\b/, "I don't have the team radio or any interviews."], [/\b(salary|costs?|price|paid|money|married|wife|husband|tall|old|born|weigh\w*|population)\b/, "I only know about the racing, not about people's lives or money."],
];
const stuck = (w: string) => (w.length < 4 || /^(when|what|which|where|many|much)$/.test(w) ? "Sorry, I can't answer that one yet." : `Sorry, I can't answer that yet. I got stuck on the word "${w}".`);
const no = (why: string): Refusal => ({ kind: null, why });

export function understand(question: string, open: string): Plan | Refusal {
  const asked = plain(question).replace(/['’`]s\b/g, "").replace(/n['’]t\b/g, " not").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim().replace(/^((please|can you|could you|tell me about|tell me|show me|give me|do you know) )+/, "");
  const sorry = (why: string) => no(NOT_YET.find(([r]) => r.test(asked))?.[1] ?? why);
  if (!asked) return no("Please type a question.");
  for (const [r, why] of REFUSE) if (r.test(asked)) return no(why);
  // years and races
  const years = [...asked.matchAll(/\b(19|20)\d\d\b/g)].map((m) => Number(m[0])), known = knownRaces();
  let text = ` ${asked.replace(/\b(19|20)\d\d\b/g, " ").replace(/\btop 3\b/, "top three").replace(/\btop (five|ten)\b/, (_, x) => `top ${x === "five" ? 5 : 10}`).replace(/\bthis one\b/, "this race").replace(/^(who|which|what|how many)\b(.*) (stopped|pitted|stop|pit) (?:only |just )?(once|twice)\b(?! or)/, (_, a, b, __, x) => `${a}${b} made ${x === "once" ? 1 : 2} stop`).replace(/\b(one|two|three|four|five)(?= (pit )?(stops?|pitstops?)\b)/, (w) => String(["one", "two", "three", "four", "five"].indexOf(w) + 1))} `.replace(/\s+/g, " ");
  if (years.some((y) => !races.some((r) => r.year === y))) return no(`I only know ${known}.`);
  if (new Set(years).size > 1) return no("Please ask about one season at a time.");
  const race = findPlace(text, places()), rest = race ? text.replace(race.said, " ") : text;
  if (findPlace(rest, others().map((w) => [w, [w]]))) return no(`I don't have that race. I only know ${known}.`);
  if (race && findPlace(rest, places().filter(([place]) => place !== race.id))) return no("Please ask about one race at a time.");
  text = rest;
  // A circuit without a year means the race that is open, else its latest one. A year without a circuit means the last race of it.
  const same = race ? have(race) : races, that = years.length ? same.filter((r) => r.year === years[0]) : same;
  if (race && !that.length) return no(`I only know ${list(same.map((r) => r.name))}, not ${years[0]}.`);
  const id = nearest(that, open).id, year = raceBy(id).year;
  // "in the rain" only describes a race that was wet
  if (raceBy(id).wet) text = text.replace(/\b(the race )?(with|in) (all )?the rain\b/, " ");
  // teams, then drivers
  const squads = Object.entries(TEAMS).filter(([t]) => t in (grid as unknown as Record<string, { teams: object }>)[year].teams), team = findPlace(text, squads);
  if (team) text = text.replace(team.said, " ~t ");
  if (team && findPlace(text, squads.filter(([t]) => t !== team.id))) return no("Please ask about one team at a time.");
  const here = PEOPLE[year].drivers, everyone = Object.assign({}, ...Object.values(PEOPLE).map((s) => s.drivers)) as Record<string, { name: string }>, out: string[] = [], shape: string[] = [], found: string[] = [], first = (c: string) => plain(everyone[c]?.name ?? "").split(" ")[0];
  let before: string | null = null, n: number | undefined, either = false;
  const take = () => { if (before) { const c = Object.keys(here).find((x) => first(x) === before)!; if (!found.includes(c)) found.push(c); shape.push("~d"); before = null; } };
  for (const w of text.trim().split(" ").filter(Boolean)) {
    if (w === "~t") { take(); continue; }
    const nth = ORDINALS.indexOf(w) + 1 || Number(/^p?(\d+)(st|nd|rd|th)?$/.exec(w)?.[1] ?? 0), word = VOCABULARY.has(w), lasts = Object.entries(LAST).map(([c, x]) => [c, plain(x).split(" ").at(-1)!] as const);
    if (nth) { take(); if (n !== undefined && out.at(-1) === "or" && out.at(-2) === "#" && !/^\d+$/.test(w)) { out.splice(-2, 2, "position"); shape.splice(-2, 2, "position"); either = true; n = undefined; continue; } if (n !== undefined || either) return sorry("Please ask about one place or one lap at a time."); n = nth; out.push(/^\d+$/.test(w) && !/^(place|position|p)$/.test(out.at(-1) ?? "") ? "0" : "#"); shape.push(out.at(-1)!); continue; }
    const exact = lasts.find(([, x]) => x === w) ?? (w.length === 3 && !word ? Object.keys(LAST).filter((c) => c.toLowerCase() === w).map((c) => [c, w] as const)[0] : undefined);
    if (!exact && PAST.includes(w)) return no(`${w[0].toUpperCase()}${w.slice(1)} didn't race here.`);
    const near = word || exact || REAL.has(w) ? undefined : lasts.map(([c, x]) => ({ c, off: mistakes(w, x), x })).filter((x) => x.off <= allowed(x.x) && w.length >= 4).sort((a, b) => a.off - b.off)[0], last = exact?.[0] ?? near?.c;
    if (last) {
      if (before && first(last) !== before) return no("I don't know a driver with that name.");
      if (!found.includes(last)) found.push(last);
      shape.push("~d");
      before = null;
      continue;
    }
    take();
    const firsts = word || REAL.has(w) ? [] : Object.keys(here).filter((c) => first(c) === w || (w.length >= 5 && mistakes(first(c), w) <= 1));
    if (firsts.length === 1) { before = first(firsts[0]); continue; }
    const like = !word && !REAL.has(w) && w.length >= 4 ? [...VOCABULARY].filter((v) => v.length >= 4 && Math.abs(v.length - w.length) <= 2 && mistakes(v, w) <= Math.max(allowed(v), w.length >= 5 ? 1 : 0)).sort((a, b) => mistakes(a, w) - mistakes(b, w))[0] : undefined;
    if (!word && !like) return sorry(stuck(w));
    out.push(like ?? w);
    shape.push(like ?? w);
  }
  take();
  const gone = found.find((c) => !(c in here));
  if (gone) return no(`${LAST[gone]} didn't race in this one.`);
  if (found.length > 2) return no("Please ask about one driver, or about two.");
  const teams = [...new Set(found.map((c) => teamOfDriver(id, c)))], squad = team ? (["RB", "Racing Bulls"].includes(team.id) ? (year === 2024 ? "RB" : "Racing Bulls") : team.id) : null;
  if (squad && found.length && teams.some((t) => t !== squad)) return no(`${LAST[found.find((c) => teamOfDriver(id, c) !== squad)!]} didn't drive for ${squad} in this race.`);
  // "Was Piastri second or third?" and "in the top ten" are answered by the real place, but only for one driver.
  if (either && found.length !== 1) return sorry("Please ask about one place or one lap at a time.");
  const top = out.indexOf("top");
  if (found.length === 1 && top >= 0 && /^(three|0)$/.test(out[top + 1] ?? "")) { if (out[top + 1] === "0") n = undefined; out.splice(top, 2, "position"); }
  // A driver together with the right team means the driver.
  const said = out.join(" "), named: Named[] = found.length === 2 ? (teams.length === 1 ? ["two", "pair"] : ["two"]) : found.length ? ["driver", "any driver"] : squad ? ["team"] : ["nobody", "any driver"];
  const sounds = WAYS.filter((w) => named.includes(w.named) && w.like.test(said) && (!w.shape || w.shape.test(shape.join(" ")))), left = (w: Way) => out.filter((x) => !HARMLESS.has(x) && !w.words.has(x)), fits = sounds.find((w) => !left(w).length);
  if (!fits) {
    if (found.length === 2 && teams.length === 2) return no("I can tell you which of the two finished ahead, but I only compare the pace of teammates.");
    const close = sounds.map(left).sort((a, b) => a.length - b.length)[0]?.[0];
    if (close) return sorry(close === "#" || close === "0" ? "Sorry, I got stuck on the number in your question." : stuck(close));
    const open = (x: Named) => WAYS.some((w) => w.named === x && w.like.test(said) && !left(w).length);
    return sorry(open("driver") ? "Which driver do you mean? Please add a name." : open("team") ? "Which team do you mean? Please add its name." : "Sorry, I didn't catch what you want to know.");
  }
  const yearly = !!fits.season;
  if (yearly && race) return no("I only have the totals of a whole season, not the standings after one race.");
  if (!yearly && years.length && !race && fits.kind !== "change" && fits.kind !== "reliability") {
    if (fits.kind !== "points" && fits.kind !== "most-points") return no(`Please name the race in ${years[0]} too.`);
    return { kind: squad && !found.length ? "teams" : "standings", race: id, who: found[0] ?? squad };
  }
  if (fits.kind === "first-pitter" && n !== 1) return no("I can only tell you about the first and the last pit stop of a race.");
  if (fits.kind === "led" && n !== undefined) { if (n !== 1) return no("I only know who was first on each lap."); n = undefined; }
  const kinds = fits.kind === "users" || fits.kind === "starters" ? [...new Set(out.map((w) => RUBBER.find(([r]) => r.test(w))?.[1]).filter((x) => x !== undefined))] : [];
  if (kinds.length > 1) return no("Please ask about one kind of tyre at a time.");
  if (fits.kind === "finisher" && n === 1) return { kind: "winner", race: id, who: null };
  const who = fits.kind === "mates" ? squad ?? teams[0] : found[0] ?? squad;
  return { kind: fits.kind, race: id, who: who ?? null, ...(fits.kind === "order" ? { also: found[1] } : {}), ...(n !== undefined && !(fits.kind === "podium") ? { n } : {}), ...(kinds.length ? { tyre: kinds[0] } : {}), ...(fits.kind === "leader" && n === undefined ? { half: true } : {}), ...((fits.kind === "points" || fits.kind === "most-points") && !race && !out.includes("race") ? { both: true } : {}) };
}
const RUBBER: [RegExp, Rubber][] = [[/^softs?$/, "S"], [/^mediums?$/, "M"], [/^hards?$/, "H"], [/^(inters|intermediates?)$/, "I"], [/^wets?$/, "W"]];
const rosters: Record<string, Record<string, string>> = {};
/** Who drove for which team in a race. Set once, from the same file as the pages. */
export const setRosters = (r: { id: string; teams: Record<string, string> }[]) => r.forEach((x) => { rosters[x.id] = x.teams; });
const teamOfDriver = (race: string, c: string) => rosters[race]?.[c] ?? "";
/** The longest name in the text, allowing small spelling mistakes in long words. */
function findPlace(text: string, all: [string, string[]][]): { id: string; name: string; said: string } | null {
  const tokens = text.trim().split(" ");
  let best: { id: string; name: string; said: string; size: number } | null = null;
  const whole = new Set([...OTHER_RACES, ...all.flatMap(([, x]) => x)]);  // Austin is not a misspelt Austria
  for (const [id, names] of all) for (const n of names) {
    const k = n.split(" ").length;
    for (let i = 0; i + k <= tokens.length; i++) {
      const w = tokens.slice(i, i + k).join(" "), ok = w === n || (!whole.has(w) && n.length >= 5 && w[0] === n[0] && mistakes(w, n) <= allowed(n) && !VOCABULARY.has(w) && !REAL.has(w));
      if (ok && n.length > (best?.size ?? 0)) best = { id, name: n, said: w, size: n.length };
    }
  }
  return best;
}

// --- What to ask instead ---
/** Questions that have an answer, with the words that bring them to mind. `{d}` is a driver and `{t}` a team. */
const DRIVER_ASKS: [string, string][] = [
  ["How did {d} finish?", "finish finished end place position result win won victory race happened crash crashed tell best"], ["Where did {d} start?", "start started grid pole position front back"], ["When did {d} pit?", "pit stop stops pitted box strategy tyres long"],
  ["How many places did {d} gain?", "gain gained lose lost climb places positions back far"], ["Who passed {d}?", "passed overtaken overtook behind people"], ["Who did {d} overtake?", "overtake overtook pass passes ahead"], ["What was {d}'s fastest lap?", "fastest quickest lap time average record speed pace"],
  ["How many points did {d} score?", "points score beat champion title"], ["How many laps did {d} lead?", "lead led leading leader laps lose lost front chance"], ["Did {d} make a mistake?", "mistake error spin corner losing slow lock"], ["Did {d} exceed track limits?", "limits track penalty warning warnings investigated deleted"],
  ["Where did {d} finish in the championship?", "title championship champion standings enough points season"], ["What tyre did {d} finish on?", "tyre tyres compound soft medium hard rubber"], ["Was {d} faster than the teammate?", "faster quicker slower teammate mate versus vs compare pace"], ["What was {d}'s ideal lap?", "ideal perfect potential qualifying sector sectors"], ["How many podiums did {d} get this season?", "podium podiums season year"],
  ["Is it the driver or the car with {d}?", "car driver good talent better"], ["How many places did {d} gain on lap 1?", "opening launch first"],
];
const TEAM_ASKS: [string, string][] = [
  ["Where did {t} finish?", "finish finished place position result win won cars"], ["How many points did {t} score?", "points score leave"], ["Is the {t} good on the straights?", "straights straight corners corner fast quick quicker faster speed car strong weak"],
  ["Where did {t} finish in the championship?", "championship title season champion standings"], ["Did {t} get faster over the season?", "faster upgrade upgrades better improve pace new"], ["Is the {t} reliable?", "reliable broke engine failure retire retired problem"], ["How many races did {t} win this season?", "wins races victories season"],
];
const RACE_ASKS: [string, string][] = [
  ["Who won?", "won win winner victory best race result first"], ["Who was on the podium?", "podium three second third top five"], ["Who had the best race pace?", "pace fastest quickest quicker fast car speed average"], ["Who retired?", "retired retire crash crashed dnf out broke engine happened finished"],
  ["Who was on pole?", "pole grid start started qualifying front"], ["Who set the fastest lap?", "fastest quickest lap laps record time slowest"], ["What was the turning point?", "turning moment decided key lost why chance"], ["Who gained the most places?", "gained places positions climbed benefited"], ["Who lost the most places?", "lost dropped places positions worst"],
  ["Who led the most laps?", "led lead leading leader laps"], ["How many times did the lead change?", "lead change changed"], ["Who made the most overtakes?", "overtakes overtook passes passed fewest"], ["Were there any overtakes?", "overtake overtakes overtaking"], ["Which team had the fastest pit stops?", "team crew pit stops fastest"],
  ["What was the slowest pit stop?", "slowest longest pit stop long"], ["Who was the last driver to pit?", "last pit pitted stop first"], ["Who did two stops?", "stop stops stopped most fewest strategy"], ["Was there a safety car?", "safety car red flag vsc caused behind"], ["Who was lucky with the safety car?", "lucky unlucky benefited luck red flag"], ["Did it rain?", "rain raining rained wet weather temperature hot cold dry wind"],
  ["Whose lap times were deleted?", "limits track penalty penalties investigated warnings stewards deleted"], ["Who had the best start?", "start opening worst"], ["Who got the most points?", "points score rookies"], ["Who won the championship?", "championship title champion season standings"], ["Who made mistakes?", "mistakes mistake errors spin spun"],
  ["Which cars used hard tyres?", "tyres tyre hard soft medium compound rubber"], ["How many laps did the race have?", "laps distance long lapped"],
];
/** The questions with an answer that are closest to this one, for the same driver, team and race. */
export function instead(question: string, open: string, size = 3): string[] {
  const asked = plain(question).replace(/['’`]s\b/g, "").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim(), race = findPlace(` ${asked} `, places()), id = race ? nearest(have(race), open).id : open, year = raceBy(id).year;
  let text = race ? ` ${asked} `.replace(race.said, " ") : ` ${asked} `;
  const other = findPlace(text, others().map((w) => [w, [w]]));
  if (other) text = text.replace(other.said, " ");
  const team = findPlace(text, Object.entries(TEAMS).filter(([t]) => Object.values(rosters[id] ?? {}).includes(t)));
  if (team) text = text.replace(team.said, " ");
  const words = text.trim().split(" ").filter(Boolean), everyone = PEOPLE[year].drivers, here = Object.keys(rosters[id] ?? {}), who: string[] = [];
  for (const w of words) {
    if (VOCABULARY.has(w) || REAL.has(w)) continue;
    const c = here.map((x) => ({ x, off: Math.min(mistakes(w, plain(LAST[x]).split(" ").at(-1)!), mistakes(w, plain(everyone[x]?.name ?? "").split(" ")[0]), w === x.toLowerCase() ? 0 : 9) })).filter((x) => x.off <= (w.length >= 4 ? allowed(w) : 0)).sort((a, b) => a.off - b.off)[0]?.x;
    if (c && !who.includes(c)) who.push(c);
  }
  const content = words.filter((w) => !HARMLESS.has(w)), near = (about: string) => content.filter((w) => about.split(" ").some((a) => a === w || (w.length >= 6 && a.length >= 5 && mistakes(a, w) <= 1))).length;
  const where = id === open ? "" : ` in ${raceBy(id).name}`, fill = (asks: [string, string][], slot: string, name: string) => asks.map(([q, about]) => ({ q: q.replace(slot, name), score: near(about) }));
  const [a, b] = who.map((c) => LAST[c]), all = b ? [{ q: `Did ${a} finish ahead of ${b}?`, score: 9 }, ...fill(DRIVER_ASKS, "{d}", a).flatMap((x, i) => [x, fill(DRIVER_ASKS, "{d}", b)[i]])] : a ? fill(DRIVER_ASKS, "{d}", a) : team ? fill(TEAM_ASKS, "{t}", team.id.replace(" Racing", "").replace(" F1 Team", "")) : fill(RACE_ASKS, "", "");
  // A question about a whole season needs no race.
  return all.map((x, i) => ({ ...x, i, q: where ? (/season|championship/.test(x.q) ? x.q.replace(/( this| in the)? (season|championship)\?/, (m) => `${m.replace(" this season", "").replace("?", "")} in ${year}?`) : x.q.replace("?", `${where}?`)) : x.q }))
    .filter((x) => understand(x.q, open).kind).sort((x, y) => y.score - x.score || x.i - y.i).slice(0, size).map((x) => x.q);
}

// --- Answers ---
const lapTime = (t: number) => `${Math.floor(Math.round(t * 1000) / 60000)}:${((Math.round(t * 1000) % 60000) / 1000).toFixed(3).padStart(6, "0")}`;
const season = (p: Plan) => `seasons/${raceBy(p.race).year}.json`;
/** The files an answer needs, beside the report of the race. */
export function files(p: Plan): string[] {
  const one = (k: string) => [`races/${p.race}-${k}.json`];
  switch (p.kind) {
    case "crew": return one("pits");
    case "pace": case "mates": case "limits": case "mistakes": case "perfect": case "turning": case "reliability": return one(p.kind);
    case "own-lap": case "nth-lap": return one("perfect");
    case "tyre-age": return one("reliability");
    case "improved": return one("development");
    case "slowest-stop": return one("pits");
    case "luck": return one("safety");
    case "passed-by": case "passed-who": case "passes": case "overtaken": case "all-passes": case "start": return one("racecraft");
    case "change": return one("upgrades");
    case "strengths": return one("cars");
    case "standings": case "teams": case "points": case "wins": case "podiums": case "most-points": return [season(p)];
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
  journey: "report", "passed-by": "racecraft", "passed-who": "racecraft", "last-stop": "replay", "last-tyre": "replay", "stop-count": "replay", "last-pitter": "replay", users: "replay", lost: "report", podiums: "season", "most-points": "season", "after-flag": "report",
  behind: "report", ahead: "report", spells: "report", starters: "replay", "tyre-age": "replay", "first-pitter": "replay", "all-stops": "replay", "nth-lap": "perfect", crashed: "report", entries: "report", improved: "development",
};
/** Answers about what a driver did in the race. */
const AFTER_THE_START = new Set<Kind>(["behind", "ahead", "spells", "tyre-age", "grid", "journey", "stops", "last-stop", "last-tyre", "own-lap", "perfect", "gained", "led", "lead", "luck", "passes", "passed-by", "passed-who", "start", "mistakes"]);
export const KIND_COUNT = Object.keys(PAGE).length;
export const pageOf = (k: Kind) => PAGE[k];
export const nameOfPage = (p: Page | "replay") => (features as Record<string, { name: string; state: string }>)[p];

export function answer(p: Plan, report: ReportFile, file: unknown): Answer {
  const { record: r, cars } = report, where = raceBy(p.race).name, page = PAGE[p.kind], car = cars.find((c) => c.code === p.who), at = `in ${where}`;
  const done = (say: string, query?: Answer["query"], who: string | null = null): Answer => ({ say, page, query, path: p.race, who: who ?? (query?.d as string | undefined) ?? car?.code ?? null });
  const placed = (c: AskCar) => (c.place ? `finished ${ordinal(c.place)}` : c.end === "DSQ" ? `was disqualified (${c.why})` : c.end === "DNS" ? `did not start (${c.why})` : `did not finish (${c.why})`);
  const laps = (n: number) => `${n} ${n === 1 ? "lap" : "laps"}`, places = (n: number) => `${n} ${n === 1 ? "place" : "places"}`, stood = cars.filter((c) => c.place).sort((a, b) => a.place! - b.place!);
  const beyond = (n: number, size: number, what: string) => done(`Only ${size} ${what} ${at}, so there is no ${ordinal(n)}.`);
  const real = (c: AskCar) => c.stops.filter(([, k]) => k === "stop" || k === "no tyre change"), rubber = (t: string | null) => TYRE[t ?? ""] ?? "unknown";
  // Who never started has no start, no stop and no lap to report.
  if (car?.end === "DNS" && AFTER_THE_START.has(p.kind)) return done(`${car.name} did not start ${at} (${car.why}), so there is ${p.kind === "grid" ? "no start" : "nothing"} to report.`);
  switch (p.kind) {
    case "journey": return done(`${car!.name} ${car!.grid === "pit lane" ? "started from the pit lane" : `started ${ordinal(car!.grid as number)}`} and ${placed(car!)} ${at}.`);
    case "behind": case "ahead": {
      if (!car!.place) return done(`${car!.name} ${placed(car!)} ${at}, so nobody finished right ${p.kind === "behind" ? "behind" : "ahead"}.`);
      const by = p.kind === "behind" ? 1 : -1, c = stood[car!.place - 1 + by], others = by === 1 ? stood.length - car!.place : car!.place - 1, side = by === 1 ? "behind" : "ahead of";
      return done(c ? `${c.name} finished directly ${side} ${car!.name} ${at}: ${c.name} was ${ordinal(c.place!)} and ${car!.name} ${ordinal(car!.place)}.${others > 1 ? ` In all, ${others} classified cars finished ${side} ${car!.name}.` : ""}` : `Nobody finished ${side} ${car!.name} ${at}: ${car!.name} was ${by === 1 ? "the last classified car" : "the winner"}.`, undefined, c?.code ?? car!.code);
    }
    case "spells": {
      const spells: [number, number][] = [];
      r.leader.forEach((c, i) => { if (c !== p.who) return; const s = spells.at(-1); if (s && s[1] === i) s[1] = i + 1; else spells.push([i + 1, i + 1]); });
      return done(spells.length ? `${car!.name} was in the lead ${spells.length === 1 ? "once" : spells.length === 2 ? "twice" : `${spells.length} times`} ${at}: ${list(spells.map(([a, b]) => (a === b ? `on lap ${a}` : `from lap ${a} to lap ${b}`)))}. Only the ends of laps are counted.` : `${car!.name} did not lead at the end of any lap ${at}.`);
    }
    case "starters": {
      const who = cars.filter((c) => c.end !== "DNS" && c.first === p.tyre), all = cars.filter((c) => c.end !== "DNS").length;
      return done(who.length === all ? `Every car started on ${TYRE[p.tyre!]} tyres ${at}.` : who.length ? `${who.length} of ${all} cars started on ${TYRE[p.tyre!]} tyres ${at}: ${list(who.map((c) => c.name))}.` : `No car started on ${TYRE[p.tyre!]} tyres ${at}.`, undefined, who[0]?.code ?? null);
    }
    case "tyre-age": {
      const laps_ = (file as Reliability).cars.find((c) => c.drv === p.who)?.laps, s = car!.stops.filter(([, , t]) => t).at(-1);
      if (!laps_) return done(`The saved results do not say how many laps ${car!.name} drove ${at}.`, { d: car!.code });
      return done(`${s ? `${car!.name} got the last set of tyres on lap ${s[0]} ${at}` : `${car!.name} never changed tyres ${at}`} and drove ${laps(laps_)}, so the ${rubber(s?.[2] ?? car!.first)} tyres had done ${laps(laps_ - (s?.[0] ?? 0))} of this race at the end. Laps from before the race are not counted.`, { d: car!.code });
    }
    case "first-pitter": {
      const all = cars.flatMap((c) => real(c).map(([l]) => l)), lap = Math.min(...all), who = cars.filter((c) => real(c).some(([l]) => l === lap));
      return done(all.length ? `The first pit ${who.length > 1 ? "stops" : "stop"} ${at} came on lap ${lap}, by ${list(who.map((c) => c.name))}.` : `Nobody made a pit stop ${at}.`, undefined, who[0]?.code ?? null);
    }
    case "all-stops": {
      const n = cars.reduce((sum, c) => sum + real(c).length, 0), who = cars.filter((c) => real(c).length).length;
      return done(`There ${n === 1 ? "was 1 pit stop" : `were ${n || "no"} pit stops`} ${at}${n ? `, by ${who} ${who === 1 ? "car" : "cars"}` : ""}.${r.slowed.some((x) => x.kind === "red flag") ? " Tyres changed during the red flag are not counted." : ""}`);
    }
    case "nth-lap": {
      const all = (file as Perfect).sessions.Race.filter((x) => x.real).sort((a, b) => a.real - b.real), x = all[p.n! - 1];
      return x ? done(`${lastOf(x.code)} had the ${p.n === 1 ? "" : `${ordinal(p.n!)} `}fastest best lap ${at}: ${lapTime(x.real)}, on lap ${x.real_lap}. Only each driver's best lap is counted.`, { d: x.code }) : beyond(p.n!, all.length, "drivers have a complete lap");
    }
    case "crashed": {
      const hit = cars.filter((c) => /accident|collision|spun|crash|debris|contact/.test(c.why ?? "")), out = hit.filter((c) => c.end === "DNF" || c.place), not = hit.filter((c) => c.end === "DNS");
      return done(`${out.length ? `${list(out.map((c) => `${c.name} (${c.why})`))} stopped after a crash or contact ${at}.` : `No car stopped because of a crash ${at}.`}${not.length ? ` ${list(not.map((c) => c.name))} did not start after an accident before the race.` : ""} Cars that touched and drove on are not listed.`, undefined, out[0]?.code ?? null);
    }
    case "entries": {
      const not = cars.filter((c) => c.end === "DNS");
      return done(`${cars.length - not.length} cars started ${at}.${not.length ? ` ${list(not.map((c) => `${c.name} (${c.why})`))} did not start.` : ""}`);
    }
    case "improved": {
      const t = (file as Development).teams, year = raceBy(p.race).year, up = Object.entries(t).filter(([, x]) => x.reported && x.trend! < 0).sort((a, b) => a[1].trend! - b[1].trend!);
      return done(up.length ? `${up[0][0]} got ${Math.abs(up[0][1].trend!).toFixed(2)}% of a lap quicker against the middle team over the ${year} season, ${up.length === 1 ? "the only clear gain" : "the largest clear gain"} of any team.` : `No team clearly got quicker against the others over the ${year} season.`, up.length ? { t: up[0][0] } : undefined);
    }
    case "after-flag": {
      const flag = r.slowed.filter((x) => x.kind === "red flag").at(-1), c = flag && cars.find((x) => x.code === r.leader[flag.last]);
      return done(!flag ? `There was no red flag ${at}.` : c ? `${c.name} was in the lead at the end of lap ${flag.last + 1} ${at}, the first lap after the red flag.` : `The timing data does not say who was in the lead after the red flag ${at}.`, undefined, c?.code ?? null);
    }
    case "last-stop": { const s = real(car!).at(-1); return done(s ? `${car!.name} made the last pit stop on lap ${s[0]} ${at}${s[1] === "stop" ? `, for ${rubber(s[2])} tyres` : ", without new tyres"}.` : `${car!.name} made no pit stop while the race was running ${at}.`, { d: car!.code }); }
    case "last-tyre": return done(`${car!.name} was on ${rubber(car!.stops.at(-1)?.[2] ?? car!.first)} tyres at the end ${at}.`, { d: car!.code });
    case "stop-count": {
      const who = cars.filter((c) => c.end !== "DNS" && real(c).length === p.n), what = `${p.n} pit ${p.n === 1 ? "stop" : "stops"}`;
      return done(who.length ? `${list(who.map((c) => c.name))} made ${what} ${at}.${r.slowed.some((x) => x.kind === "red flag") ? " Tyres changed during the red flag are not counted." : ""}` : `Nobody made ${what} ${at}.`, undefined, who[0]?.code ?? null);
    }
    case "last-pitter": {
      const lap = Math.max(...cars.flatMap((c) => real(c).map(([l]) => l))), who = cars.filter((c) => real(c).some(([l]) => l === lap));
      return done(who.length ? `${list(who.map((c) => c.name))} made the last pit ${who.length > 1 ? "stops" : "stop"} ${at}, on lap ${lap}.` : `Nobody made a pit stop ${at}.`, undefined, who[0]?.code ?? null);
    }
    case "users": {
      const who = cars.filter((c) => c.first === p.tyre || c.stops.some(([, , t]) => t === p.tyre));
      return done(who.length === cars.filter((c) => c.end !== "DNS").length ? `Every car used ${TYRE[p.tyre!]} tyres ${at}.` : who.length ? `${who.length} ${who.length === 1 ? "car" : "cars"} used ${TYRE[p.tyre!]} tyres ${at}: ${list(who.map((c) => c.name))}.` : `No car used ${TYRE[p.tyre!]} tyres ${at}.`, undefined, who[0]?.code ?? null);
    }
    case "lost": {
      const all = stood.filter((c) => typeof c.grid === "number"), most = Math.max(...all.map((c) => c.place! - (c.grid as number))), who = all.filter((c) => c.place! - (c.grid as number) === most);
      return done(most < 1 ? `No classified car lost a place from start to finish ${at}.` : `${list(who.map((c) => c.name))} lost the most places ${at}: ${most}${who.length > 1 ? " each" : ""}. ${who.map((c) => `${c.name} started ${ordinal(c.grid as number)} and finished ${ordinal(c.place!)}.`).join(" ")} Only classified cars are counted.`, undefined, who[0].code);
    }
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
      if (p.half) { const lap = Math.ceil(r.laps / 2), c = cars.find((x) => x.code === r.leader[lap - 1]); return done(c ? `${c.name} was in the lead at half distance ${at}, at the end of lap ${lap} of ${r.laps}.` : `The timing data does not say who was in the lead at half distance ${at}.`, undefined, c?.code ?? null); }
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
      if (c.end === "DNS") return done(`Nobody started ${ordinal(c.grid as number)} ${at}. That place belonged to ${c.name}, who did not start (${c.why}).`, undefined, c.code);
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
      const c = car!, all = real(c), red = c.stops.filter(([, k]) => k === "red flag");
      const each = all.map(([lap, k, t]) => `on lap ${lap}${k === "stop" ? ` for ${TYRE[t] ?? "unknown"} tyres` : " without new tyres"}`);
      return done(`${c.name} ${c.first ? `started on ${TYRE[c.first]} tyres and ` : ""}${all.length ? `made ${all.length} pit ${all.length === 1 ? "stop" : "stops"} ${at}: ${list(each)}.` : `made no pit stop while the race was running ${at}.`}${red.map(([lap, , t]) => ` While the race was stopped on lap ${lap}, the car got ${TYRE[t] ?? "unknown"} tyres.`).join("")}`, { d: c.code });
    }
    case "own-lap": {
      const b = (file as Perfect).sessions.Race.find((x) => x.code === p.who), f = r.fastest!;
      return done(b ? `The best race lap of ${car!.name} ${at} was ${lapTime(b.real)}, on lap ${b.real_lap}. ${f.code === p.who ? "It was the fastest lap of the race." : `The fastest lap of the race was ${f.time}, by ${f.name}.`}` : `${car!.name} has no complete lap to work with ${at}.`, { d: p.who! });
    }
    case "slowest-stop": {
      const all = (file as Pits).stops.filter((s) => s.seconds !== null).sort((a, b) => b.seconds! - a.seconds!), top = all[0], normal = all.find((s) => !s.why), say = (s: Pits["stops"][number]) => `${lastOf(s.code)}'s on lap ${s.lap}, with ${s.seconds!.toFixed(1)} s from pit entry to pit exit`;
      return top ? done(`The slowest pit stop ${at} was ${say(top)}${top.why ? ` (${top.why})` : ""}.${top.why && normal ? ` Without a penalty, a repair or a teammate in the way, it was ${say(normal)}.` : ""}`, undefined, top.code) : done(`There is no pit stop with a time ${at}.`);
    }
    case "overtaken": {
      const d = (file as Racecraft).drivers, most = Math.max(...Object.values(d).map((x) => x.lost)), who = Object.keys(d).filter((c) => d[c].lost === most);
      return done(`${list(who.map(lastOf))} ${who.length > 1 ? "were" : "was"} overtaken most often on the track ${at}: ${most} times${who.length > 1 ? " each" : ""}.`, { d: who[0] });
    }
    case "all-passes": {
      const all = (file as Racecraft).passes, n = all.length;
      return done(`There ${n === 1 ? "was 1 overtake" : `were ${n || "no"} overtakes`} on the track ${at}${n && n <= 5 ? `: ${list(all.map((x) => `${lastOf(x.by)} passed ${lastOf(x.on)} on lap ${x.lap}`))}` : ""}. Places won on lap 1 or through pit stops are not counted.`);
    }
    case "passed-by": case "passed-who": {
      const by = p.kind === "passed-by", all = (file as Racecraft).passes.filter((x) => (by ? x.on : x.by) === p.who), who = [...new Set(all.map((x) => (by ? x.by : x.on)))], n = all.length;
      const each = list(who.map((c) => { const at_ = all.filter((x) => (by ? x.by : x.on) === c).map((x) => String(x.lap)); return `${lastOf(c)} on ${at_.length === 1 ? "lap" : "laps"} ${list(at_)}`; })), not = " Places won on lap 1 or through pit stops are not counted.";
      return done(!n ? (by ? `Nobody overtook ${lastOf(p.who!)} on the track ${at}.${not}` : `${lastOf(p.who!)} overtook nobody on the track ${at}.${not}`) : by ? `${lastOf(p.who!)} was overtaken ${n === 1 ? "once" : `${n} times`} on the track ${at}: by ${each}.${not}` : `${lastOf(p.who!)} made ${n} ${n === 1 ? "overtake" : "overtakes"} on the track ${at}: ${each}.${not}`, { d: p.who! });
    }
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
    case "limits": {
      if (!p.who) return done(limitsSay(file as Limits, null, lastOf));
      const mine = (file as Limits).laps.filter((x) => x.code === p.who), when = [...new Set(mine.map((x) => x.session))].map((x) => `${mine.filter((l) => l.session === x).length} in ${x === "Race" || x === "Sprint" ? `the ${x.toLowerCase()}` : x.toLowerCase()}`);
      return done(mine.length ? `${lastOf(p.who)} had ${mine.length} lap ${mine.length === 1 ? "time" : "times"} deleted for track limits over the weekend ${at}: ${list(when)}.` : `${lastOf(p.who)} had no lap time deleted for track limits over the weekend ${at}.`);
    }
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
    case "podiums": {
      const s = file as SeasonFile, team = !!p.who && !car, all = standings(s, realRules(s.year), team ? "teams" : "drivers"), n = (x: (typeof all)[number]) => x.places[0] + x.places[1] + x.places[2], times = (k: number) => `${k || "no"} ${k === 1 ? "podium" : "podiums"}`;
      if (p.who) { const me = all.find((x) => (team ? s.teams[x.id] : s.drivers[x.id].code) === p.who); return done(`${team ? p.who : lastOf(p.who)} took ${times(me ? n(me) : 0)} in ${s.year}. Sprints are not counted.`); }
      const most = Math.max(...all.map(n)), who = all.filter((x) => n(x) === most);
      return done(`${list(who.map((x) => s.drivers[x.id].name))} took the most podiums in ${s.year}: ${most}${who.length > 1 ? " each" : ""}. Sprints are not counted.`, undefined, s.drivers[who[0].id].code);
    }
    case "most-points": {
      const s = file as SeasonFile, race = s.races.find((x) => x.event === r.event)!, rules = realRules(s.year), one = standings({ ...s, races: [{ ...race, sprint: [] }], taken: [], excluded: [] }, rules, "drivers"), all = standings(s, rules, "drivers"), who = one.filter((x) => x.points === one[0].points);
      return done(`${list(who.map((x) => s.drivers[x.id].name))} scored the most points ${at}: ${one[0].points}${who.length > 1 ? " each" : ""}${race.sprint.length ? ", without the sprint" : ""}.${p.both ? ` In the whole ${s.year} season it was ${s.drivers[all[0].id].name}, with ${all[0].points}.` : ""}`, undefined, s.drivers[who[0].id].code);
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
