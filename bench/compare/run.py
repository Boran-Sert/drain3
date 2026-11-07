"""Benchmark Drain implementations: accuracy on Loghub-2k, throughput and
memory on BGL (4.7M lines). Writes results/results.json, results/results.md
and results/*.svg.

  ./fetch.sh && python3 prepare.py      # inputs
  python3 run.py build                  # build the Rust, Go and Node runners
  python3 run.py accuracy               # Loghub-2k grouping/parsing accuracy
  python3 run.py throughput [impl ...]  # BGL train/match speed and memory
  python3 run.py memory [impl ...]      # BGL streamed training: parser memory
  python3 run.py report                 # tables + charts from results.json
"""
import shutil, json, os, platform, statistics, subprocess, sys, time
from collections import Counter, defaultdict
from settings import SETTINGS

HERE = os.path.dirname(os.path.abspath(__file__))
R = lambda *p: os.path.join(HERE, *p)
RESULTS = R("results", "results.json")
BIG = R("data", "BGL.log")

JAVA = os.path.join(os.environ["JAVA_HOME"], "bin", "java") if os.environ.get("JAVA_HOME") else "java"
IMPLS = [
    # key, label, language, command, repository
    ("drain3", "drain3 (this crate)", "Rust", [R("bin/drain3")], "https://github.com/akshatagarwl/drain3"),
    ("drain3-0.3", "drain3 0.3.0", "Rust", [R("bin/drain3_030")], "https://crates.io/crates/drain3/0.3.0"),
    ("logpai", "logpai/Drain3", "Python", [R(".venv/bin/python"), R("impls/python/run.py")], "https://github.com/logpai/Drain3"),
    ("logdrain", "vnvo/logdrain", "Rust", [R("bin/logdrain")], "https://github.com/vnvo/logdrain"),
    ("drain-rs", "benwtrent/drain-rs", "Rust", [R("bin/drain_rs")], "https://github.com/benwtrent/drain-rs"),
    ("faceair", "faceair/drain", "Go", [R("impls/go/drain-go"), "faceair"], "https://github.com/faceair/drain"),
    ("jaeyo", "Jaeyo/go-drain3", "Go", [R("impls/go/drain-go"), "jaeyo"], "https://github.com/Jaeyo/go-drain3"),
    ("palanqu", "PalanQu/LoggingDrain", "Go", [R("impls/go/drain-go"), "palanqu"], "https://github.com/PalanQu/LoggingDrain"),
    ("kloudmate", "kloudmate/drain3", "Go", [R("impls/go/drain-go"), "kloudmate"], "https://github.com/kloudmate/drain3"),
    ("axiomhq", "axiomhq/drain3", "Go", [R("impls/go/drain-go"), "axiomhq"], "https://github.com/axiomhq/drain3"),
    ("drain-java", "bric3/drain-java", "Java", [JAVA, "-Xmx8g", "-Ddrain.version=dbbc2b9 (2026-10-27)", "-cp",
     R("impls/java/out") + os.pathsep + R("impls/java/lib/jsr305.jar"), "Run"], "https://github.com/bric3/drain-java"),
    ("drain3-js", "drain3-js", "JavaScript", ["node", R("impls/node/run.mjs")], "https://www.npmjs.com/package/drain3-js"),
]
BY_KEY = {k: (k, l, lang, c, url) for k, l, lang, c, url in IMPLS}


def sh(cmd, **kw):
    print("+", " ".join(cmd), file=sys.stderr)
    subprocess.run(cmd, check=True, **kw)


def build():
    sh(["cargo", "build", "--release", "--quiet"], cwd=R("impls/rust"))
    os.makedirs(R("bin"), exist_ok=True)
    for b in ("drain3", "drain3_030", "drain_rs", "logdrain"):
        shutil.copy2(R("impls/rust/target/release", b), R("bin", b))
    sh(["go", "build", "-o", "drain-go", "."], cwd=R("impls/go"))
    sh(["npm", "install", "--silent"], cwd=R("impls/node"))
    sh([R("impls/java/build.sh")])
    if not os.path.exists(R(".venv")):
        sh(["uv", "venv", "-q", R(".venv"), "--python", "3.12"])
    sh(["uv", "pip", "install", "-q", "--python", R(".venv/bin/python"), "drain3==0.9.11"])


def load():
    return json.load(open(RESULTS)) if os.path.exists(RESULTS) else {}


def save(res):
    os.makedirs(R("results"), exist_ok=True)
    json.dump(res, open(RESULTS, "w"), indent=1, sort_keys=True)


def parse_output(out):
    ids, _, rest = out.partition("#TEMPLATES\n")
    tpl, _, _ = rest.partition("#MATCH\n")
    templates = dict(l.split("\t", 1) for l in tpl.splitlines() if "\t" in l)
    return ids.split("\n")[:-1] if ids.endswith("\n") else ids.split("\n"), templates


def norm(t):
    return " ".join(t.split())


def grouping_accuracy(truth, parsed):
    """Loghub's GA: a line is correct when its parsed group has exactly the
    same lines as its ground-truth group."""
    by_parsed = defaultdict(list)
    for i, p in enumerate(parsed):
        by_parsed[p].append(i)
    truth_size = Counter(truth)
    ok = 0
    for idx in by_parsed.values():
        events = {truth[i] for i in idx}
        if len(events) == 1 and truth_size[truth[idx[0]]] == len(idx):
            ok += len(idx)
    return ok / len(truth)


def accuracy(keys):
    res = load()
    acc = res.setdefault("accuracy", {})
    ref = {}
    for ds, s in SETTINGS.items():
        path = R("data/prep", f"{ds}.txt")
        truth = [norm(l) for l in open(R("data/prep", f"{ds}.truth"), encoding="utf-8").read().split("\n")[:-1]]
        for key in ["logpai"] + [k for k in keys if k != "logpai"]:
            _, label, _, cmd, _ = BY_KEY[key]
            t0 = time.perf_counter()
            p = subprocess.run(cmd + ["parse", path, str(s["depth"]), str(s["st"])], capture_output=True, text=True)
            if p.returncode != 0:
                acc.setdefault(key, {})[ds] = {"error": p.stderr.strip().splitlines()[-1][:200] if p.stderr.strip() else f"exit {p.returncode}"}
                print(f"{ds:12} {label:24} ERROR {acc[key][ds]['error']}", file=sys.stderr)
                continue
            ids, templates = parse_output(p.stdout)
            assert len(ids) == len(truth), (key, ds, len(ids), len(truth))
            parsed = [norm(templates.get(i, f"<missing {i}>")) for i in ids]
            # Identical to the reference: same partition of lines and same templates.
            sig = (tuple(parsed), sorted(Counter(ids).values()))
            if key == "logpai":
                ref[ds] = sig
            ga = grouping_accuracy(truth, parsed)
            pa = sum(a == b for a, b in zip(parsed, truth)) / len(truth)
            acc.setdefault(key, {})[ds] = {
                "ga": ga, "pa": pa, "templates": len(set(parsed)),
                "same_as_drain3": sig == ref.get(ds), "seconds": time.perf_counter() - t0,
            }
            print(f"{ds:12} {label:24} GA={ga:.3f} PA={pa:.3f} templates={len(set(parsed))}"
                  f"{'  ==Drain3' if sig == ref.get(ds) else ''}", file=sys.stderr)
    save(res)


def run_json(cmd, timeout):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip()[-300:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def quiet(limit=6.0, wait=900):
    """Wait (up to `wait` s) until the 1-minute load average is below `limit`,
    so other work on the machine does not skew a timing run."""
    t0 = time.time()
    while os.getloadavg()[0] >= limit and time.time() - t0 < wait:
        time.sleep(10)
    return os.getloadavg()[0]


def throughput(keys, runs=5, timeout=3600):
    """Best of `runs` (interference only slows a run down); all samples kept."""
    res = load()
    tp = res.setdefault("throughput", {})
    args = [BIG, "4", "0.4"]  # Drain3 defaults: depth 4, sim_th 0.4, no masking
    for key in keys:
        _, label, _, cmd, _ = BY_KEY[key]
        try:
            base = run_json(cmd + ["load"] + args, timeout)["rss_peak"]
            samples = []
            for i in range(runs):
                load_avg = quiet()
                r = run_json(cmd + ["bench"] + args, timeout)
                r["load"] = round(load_avg, 1)
                samples.append(r)
                print(f"{label:24} run {i + 1}: train {r['train_s']:.2f}s match {r['match_s'] if r['match_s'] is None else round(r['match_s'], 2)}s "
                      f"rss {r['rss_peak'] / 2**20:.0f} MiB clusters {r['clusters']} load {r['load']}", file=sys.stderr)
                if r["train_s"] > 60:  # slow implementations: one run is enough
                    break
            best = lambda f: min(s[f] for s in samples) if samples[0][f] is not None else None
            r = samples[0]
            tp[key] = {
                "version": r["version"], "lines": r["lines"], "runs": len(samples),
                "train_s": best("train_s"), "match_s": best("match_s"),
                "samples": [{"train_s": s["train_s"], "match_s": s["match_s"], "load": s["load"]} for s in samples],
                "clusters": r["clusters"], "matched": r["matched"],
                "rss_peak": max(s["rss_peak"] for s in samples), "rss_load": base,
            }
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            tp[key] = {"error": str(e)[-200:]}
            print(f"{label:24} ERROR {e}", file=sys.stderr)
        save(res)
    res["machine"] = machine()
    save(res)


def memory(keys, timeout=3600):
    """Peak RSS while training on BGL streamed line by line (lines not kept)."""
    res = load()
    mem = res.setdefault("memory", {})
    for key in keys:
        _, label, _, cmd, _ = BY_KEY[key]
        try:
            r = run_json(cmd + ["mem", BIG, "4", "0.4"], timeout)
            mem[key] = r
            print(f"{label:24} base {r['rss_base'] / 2**20:.0f} MiB peak {r['rss_peak'] / 2**20:.0f} MiB "
                  f"clusters {r['clusters']}{' (batch: input held)' if r.get('batch') else ''}", file=sys.stderr)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            mem[key] = {"error": str(e)[-200:]}
            print(f"{label:24} ERROR {e}", file=sys.stderr)
        save(res)


def machine():
    def out(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
        except OSError:
            return "?"
    cpu = out(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor()
    mem = out(["sysctl", "-n", "hw.memsize"])
    return {
        "cpu": cpu, "memory_gib": round(int(mem) / 2**30) if mem.isdigit() else None,
        "os": f"{platform.system()} {platform.mac_ver()[0] or platform.release()}",
        "rustc": out(["rustc", "--version"]), "go": out(["go", "version"]),
        "python": out([R(".venv/bin/python"), "--version"]), "node": out(["node", "--version"]),
        "java": subprocess.run([JAVA, "-version"], capture_output=True, text=True).stderr.splitlines()[0] if shutil.which(JAVA) or os.path.exists(JAVA) else "?",
        "date": time.strftime("%Y-%m-%d"),
    }


def bar_svg(path, title, rows, unit, fmt):
    """Horizontal bar chart; rows = [(label, value, highlight)]."""
    rows = [r for r in rows if r[1] is not None]
    w, lh, left, right = 760, 26, 210, 110
    h = 40 + lh * len(rows) + 10
    vmax = max(v for _, v, _ in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="system-ui,sans-serif" font-size="13">',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             f'<text x="{left}" y="22" font-weight="600">{title}</text>']
    for i, (label, v, hi) in enumerate(rows):
        y = 36 + i * lh
        bw = max(1.0, (w - left - right) * v / vmax)
        color = "#d9480f" if hi else "#868e96"
        parts.append(f'<text x="{left - 8}" y="{y + 16}" text-anchor="end">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y + 4}" width="{bw:.1f}" height="{lh - 8}" fill="{color}" rx="2"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 16}">{fmt(v)} {unit}</text>')
    parts.append("</svg>")
    open(path, "w").write("\n".join(parts) + "\n")


def report():
    res = load()
    acc, tp, m = res.get("accuracy", {}), res.get("throughput", {}), res.get("machine", {})
    datasets = list(SETTINGS)
    lines = []
    keys = [k for k, *_ in IMPLS]

    def avg(key, f):
        vals = [acc[key][d][f] for d in datasets if f in acc.get(key, {}).get(d, {})]
        return sum(vals) / len(vals) if len(vals) == len(datasets) else None

    # Throughput table
    lines.append(f"Throughput on BGL ({tp.get('drain3', {}).get('lines', 0):,} lines, raw, depth 4, sim 0.4, no masking)\n")
    mem = res.get("memory", {})

    def mib(k):
        e = mem.get(k, {})
        if "rss_peak" not in e:
            return "—"
        v = f"{e['rss_peak'] / 2**20:,.1f} MiB"
        return v + " ¹" if e.get("batch") else v

    lines.append("| implementation | language | train lines/s | match lines/s | peak RSS, streamed training | clusters |")
    lines.append("|---|---|--:|--:|--:|--:|")
    order = sorted((k for k in keys if k in tp and "error" not in tp[k]), key=lambda k: tp[k]["train_s"])
    for k in order:
        t = tp[k]
        _, label, lang, _, url = BY_KEY[k]
        name = f"**{label}**" if k == "drain3" else f"[{label}]({url})"
        mps = f"{t['lines'] / t['match_s']:,.0f}" if t["match_s"] else "no match API"
        lines.append(f"| {name} | {lang} | {t['lines'] / t['train_s']:,.0f} | {mps} | {mib(k)} | {t['clusters']:,} |")
    for k in keys:
        if k in tp and "error" in tp[k]:
            lines.append(f"| [{BY_KEY[k][1]}]({BY_KEY[k][4]}) | {BY_KEY[k][2]} | failed: {tp[k]['error'][:80]} | | | |")
    if any(e.get("batch") for e in mem.values()):
        lines.append("\n¹ Batch-only API: the input is held in memory while training.")

    # Accuracy summary
    lines.append("\nAccuracy on Loghub-2k (16 datasets, logparser benchmark settings, mean)\n")
    truth_t = sum(len(set(open(R("data/prep", f"{d}.truth"), encoding="utf-8").read().splitlines())) for d in datasets) \
        if all(os.path.exists(R("data/prep", f"{d}.truth")) for d in datasets) else None
    lines.append(f"| implementation | grouping accuracy | parsing accuracy | templates (ground truth {truth_t}) | identical to logpai/Drain3 |")
    lines.append("|---|--:|--:|--:|--:|")
    for k in sorted((k for k in keys if k in acc), key=lambda k: -(avg(k, "ga") or 0)):
        _, label, _, _, url = BY_KEY[k]
        same = sum(1 for d in datasets if acc[k].get(d, {}).get("same_as_drain3"))
        ga, pa = avg(k, "ga"), avg(k, "pa")
        name = f"**{label}**" if k == "drain3" else f"[{label}]({url})"
        nt = sum(acc[k][d].get("templates", 0) for d in datasets if d in acc[k])
        lines.append(f"| {name} | {ga:.3f} | {pa:.3f} | {nt} | {same}/16 |" if ga is not None else f"| {name} | error | error | | {same}/16 |")

    # Per-dataset GA
    present = [k for k in keys if k in acc]
    lines.append("\nGrouping accuracy per dataset\n")
    lines.append("| dataset | " + " | ".join(BY_KEY[k][1] for k in present) + " |")
    lines.append("|---|" + "--:|" * len(present))
    for d in datasets:
        cells = []
        for k in present:
            e = acc[k].get(d, {})
            cells.append(f"{e['ga']:.3f}" if "ga" in e else "err")
        lines.append(f"| {d} | " + " | ".join(cells) + " |")

    lines.append(f"\nMachine: {m.get('cpu')}, {m.get('memory_gib')} GiB, {m.get('os')}; {m.get('rustc')}; "
                 f"{m.get('go')}; {m.get('python')}; node {m.get('node')}; {m.get('java')}; {m.get('date')}.")
    open(R("results", "results.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

    if order:
        rows = [(BY_KEY[k][1], tp[k]["lines"] / tp[k]["train_s"] / 1e6, k == "drain3") for k in order]
        bar_svg(R("results", "train.svg"), "Training throughput, BGL 4.7M lines (million lines/s)", rows, "M/s", lambda v: f"{v:.2f}")
        mk = sorted((k for k in order if tp[k]["match_s"]), key=lambda k: tp[k]["match_s"])
        rows = [(BY_KEY[k][1], tp[k]["lines"] / tp[k]["match_s"] / 1e6, k == "drain3") for k in mk]
        bar_svg(R("results", "match.svg"), "Matching throughput, BGL 4.7M lines (million lines/s)", rows, "M/s", lambda v: f"{v:.2f}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    rest = sys.argv[2:] or [k for k, *_ in IMPLS]
    {"build": lambda: build(), "accuracy": lambda: accuracy(rest), "throughput": lambda: throughput(rest), "memory": lambda: memory(rest),
     "report": lambda: report()}[cmd]()
