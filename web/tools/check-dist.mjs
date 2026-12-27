// Looks at every file of the built site before it is published: node tools/check-dist.mjs. Stops if there is a private file, a document, a key or a file that is too large.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, relative, sep } from "node:path";

const dist = join(import.meta.dirname, "..", "dist"), files = readdirSync(dist, { recursive: true }).map((f) => join(dist, f)).filter((f) => statSync(f).isFile()), MB = 1024 * 1024, bad = [];
const KINDS = new Set([".html", ".js", ".css", ".json", ".woff2", ".bin", ".svg", ".png", ".webp", ".ico", ".txt", ".onnx"]);
const KEYS = [/\b(ghp|gho|ghs|github_pat|hf|KGAT)_[A-Za-z0-9_]{20,}/, /\bAKIA[A-Z0-9]{16}\b/, /-----BEGIN [A-Z ]*PRIVATE KEY/, /\bsk-[A-Za-z0-9-]{20,}/, /kaggle\.json/, /[A-Z]:[\\/]+Users[\\/]/i];
// Sentences that only stand in the FIA's own documents.
const FIA = [/The Stewards, having received a report/i, /Competitors are reminded/i, /right to appeal certain decisions/i, /No\.?\s*\/\s*Driver/i, /having (received|reviewed|heard)[^.]{0,60}stewards?/i];
let total = 0;
for (const f of files) {
  const name = relative(dist, f).split(sep).join("/"), size = statSync(f).size;
  total += size;
  if (!KINDS.has(extname(f))) bad.push(`${name}: a kind of file that is not expected`);
  if (/planning|prompt|decisions|\.env|credential|progress\.md/i.test(name)) bad.push(`${name}: a private name`);
  if (size > 20 * MB) bad.push(`${name}: ${(size / MB).toFixed(1)} MB`);
  if ([".html", ".js", ".css", ".json", ".svg", ".txt"].includes(extname(f))) {
    const text = readFileSync(f, "utf8");
    for (const r of [...KEYS, ...FIA]) if (r.test(text)) bad.push(`${name}: holds ${r}`);
  }
}
if (total > 300 * MB) bad.push(`all files together: ${(total / MB).toFixed(0)} MB`);
console.log(`${files.length} files, ${(total / MB).toFixed(1)} MB, the largest ${Math.max(...files.map((f) => statSync(f).size / MB)).toFixed(1)} MB`);
if (bad.length) { console.error(bad.join("\n")); process.exit(1); }
