export function lapTime(s: number | null | undefined): string {
  if (s === null || s === undefined) return "–";
  const m = Math.floor(s / 60);
  return `${m}:${(s - m * 60).toFixed(3).padStart(6, "0")}`;
}
export function clock(s: number): string {
  const v = Math.max(0, Math.floor(s));
  return `${Math.floor(v / 3600)}:${String(Math.floor(v / 60) % 60).padStart(2, "0")}:${String(v % 60).padStart(2, "0")}`;
}
const KEEP = new Set(["DRS", "FIA", "VSC", "SC", "Q1", "Q2", "Q3", "I", "II"]);
/** Race control writes in capitals. Sentence case is easier to read; driver codes stay as they are. */
export function sentence(s: string): string {
  const low = s.replace(/[A-Z][A-Z']*[0-9]?/g, (w, i: number) => (KEEP.has(w) || (s[i - 1] === "(" && w.length === 3) ? w : w.toLowerCase()));
  return low.charAt(0).toUpperCase() + low.slice(1).replace(/^(ia stewards: )(.)/, (_, a: string, b: string) => a + b.toUpperCase());
}
export const TYRES: Record<string, string> = { S: "Soft", M: "Medium", H: "Hard", I: "Intermediate", W: "Wet", "?": "Unknown" };
export function day(iso: string, year = true): string {
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", ...(year ? { year: "numeric" } : {}), timeZone: "UTC" });
}
