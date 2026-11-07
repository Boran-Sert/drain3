// drain3-js runner (npm drain3-js). It has no match API, so match is skipped.
//   node run.mjs parse|bench|load|mem FILE DEPTH ST
import { readFileSync, createReadStream } from "node:fs";
import { createInterface } from "node:readline";
import { Drain } from "drain3-js/dist/drain.js";

const [mode, path, depth, st] = process.argv.slice(2);
const rss = () => process.resourceUsage().maxRSS * 1024; // KiB -> bytes
if (mode === "mem") {
  // Streamed: lines are not kept, so peak RSS is the parser's.
  const rss0 = rss();
  const d = new Drain({ depth: Number(depth), simTh: Number(st), maxChildren: 100 });
  let n = 0;
  for await (const l of createInterface({ input: createReadStream(path), crlfDelay: Infinity })) d.addLogMessage(l, n++, "");
  console.log(JSON.stringify({ impl: "drain3-js", lines: n, clusters: d.getClusters().length, rss_base: rss0, rss_peak: rss() }));
  process.exit(0);
}
// Split the buffer first: files over 512 MiB exceed V8's string limit.
const buf = readFileSync(path);
const lines = [];
for (let s = 0; s < buf.length; ) {
  let e = buf.indexOf(10, s);
  if (e < 0) e = buf.length;
  lines.push(buf.toString("utf8", s, e));
  s = e + 1;
}
if (mode === "load") {
  console.log(JSON.stringify({ rss_peak: rss(), lines: lines.length }));
  process.exit(0);
}
const d = new Drain({ depth: Number(depth), simTh: Number(st), maxChildren: 100 });
if (mode === "parse") {
  const out = [];
  for (let i = 0; i < lines.length; i++) out.push(String(d.addLogMessage(lines[i], i, "").clusterId));
  out.push("#TEMPLATES");
  for (const c of d.getClusters()) out.push(`${c.clusterId}\t${c.getTemplate()}`);
  process.stdout.write(out.join("\n") + "\n");
} else {
  const rss0 = rss();
  const t0 = performance.now();
  for (let i = 0; i < lines.length; i++) d.addLogMessage(lines[i], i, "");
  const t1 = performance.now();
  const pkg = JSON.parse(readFileSync(new URL("./node_modules/drain3-js/package.json", import.meta.url)));
  console.log(JSON.stringify({ impl: "drain3-js", version: pkg.version, lines: lines.length,
    train_s: (t1 - t0) / 1000, match_s: null, clusters: d.getClusters().length, matched: null,
    rss_before: rss0, rss_peak: rss() }));
}
