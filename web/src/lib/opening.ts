/** Words that can be taken in at once, and what follows them. At least the first sentence comes first; nothing is hidden for less than ten words. */
export const MOST = 28;
const count = (s: string) => s.trim().split(/\s+/).filter(Boolean).length;
export function opening(text: string): [string, string] {
  const parts = text.split(/(?<=[.?!])\s+(?=[A-ZÀ-Ý0-9])/);
  let k = 1;
  while (k < parts.length && count(parts.slice(0, k + 1).join(" ")) <= MOST) k++;
  const rest = parts.slice(k).join(" ");
  return count(rest) < 10 ? [text, ""] : [parts.slice(0, k).join(" "), rest];
}
