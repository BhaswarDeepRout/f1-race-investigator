/** The first minutes of a race are a small file of their own, so that a replay can begin before the whole race has arrived. It is cut from the race file when the site is built. */
export const START = 240;
/** The same race with the movements of its first START seconds only. Everything else is whole. */
export function startOf(file) {
  const n = START * file.hz, cut = (text) => Buffer.from(text, "base64").subarray(0, n).toString("base64");
  return { ...file, part: START, drivers: file.drivers.map((d) => ({ ...d, moves: cut(d.moves) })) };
}
