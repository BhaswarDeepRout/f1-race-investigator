// Speeds and gaps of the saved trace files, read with the website's own code and compared with the source: node tools/check-traces.mjs
// Needs scripts/31_trace_source.py first. Writes results/trace_checks.json, and from it the accuracy that the app states. The two folders and the result file can be given as arguments.
import { readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { createServer } from "vite";

const [files = "public/data/races", source = join(homedir(), "f1data", "shared", "trace-source"), result = "../results/trace_checks.json"] = process.argv.slice(2);
const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error" });
const { speedOf, timeOf } = await server.ssrLoadModule("/src/lib/telemetry.ts"), { read } = await server.ssrLoadModule("/src/lib/surface.ts");
const json = (p) => JSON.parse(readFileSync(p, "utf8")), round = (v, d = 3) => +v.toFixed(d), rms = (a) => Math.sqrt(a.reduce((s, v) => s + v * v, 0) / a.length);
const out = {};
for (const id of ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"]) {
  const saved = json(join(files, `${id}-traces.json`)), real = json(join(source, `${id}.json`)), [s1, s2] = saved.sectors;
  let worst = 0, over = 0, count = 0;
  const curve = [], blind = [], best = [];
  for (const [code, list] of Object.entries(saved.laps)) for (const [k, t] of list.entries()) {
    const want = real[`${code} ${t.lap}`], speed = speedOf(t), time = timeOf(speed, t, saved.sectors);
    const off = Math.max(...want.speed.map((v, i) => Math.abs(v - speed[i])));
    worst = Math.max(worst, off);
    over += off > 0.1;
    count++;
    curve.push(...want.time.map((v, i) => time[i] - v));
    // Sector 2 is left out and then compared: only the end of sector 1 and the lap time are given.
    if (t.splits) blind.push(read(timeOf(speed, { ...t, splits: [t.splits[0]] }, [s1]), s2) - t.splits[1]);
    if (k === list.length - 1) best.push({ time, want: want.time, lap: t.time });
  }
  // The gap as the chart shows it: every driver's best lap against the fastest one.
  best.sort((a, b) => a.lap - b.lap);
  const gaps = best.slice(1).map((b) => Math.max(...b.time.map((v, i) => Math.abs(v - best[0].time[i] - (b.want[i] - best[0].want[i])))));
  const middle = [...blind].sort((a, b) => a - b)[blind.length >> 1];
  out[id] = {
    laps: count, speed_worst_kmh: round(worst, 2), laps_over_0_1_kmh: over, time_curve_error_s: { typical: round(rms(curve)), worst: round(curve.reduce((m, v) => Math.max(m, Math.abs(v)), 0)) },
    chart_gap_error_s: { pairs: gaps.length, middle_of_the_worst: round([...gaps].sort((a, b) => a - b)[gaps.length >> 1]), worst: round(Math.max(...gaps)) },
    sector_2_left_out_s: { typical: round(rms(blind.map((v) => v - middle))), laps: blind.length },
  };
}
await server.close();
writeFileSync(result, JSON.stringify(out, null, 1) + "\n");
if (process.argv.length === 2) writeFileSync("src/lib/accuracy.json", JSON.stringify(Object.fromEntries(Object.entries(out).map(([id, r]) => [id, Math.ceil(r.sector_2_left_out_s.typical * 100) / 100]))) + "\n");
console.log(JSON.stringify(out, null, 1));
