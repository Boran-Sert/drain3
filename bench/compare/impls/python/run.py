"""logpai/Drain3 runner. Uses the `drain3.Drain` core class (no TemplateMiner
overhead), the most favorable way to time it.

  run.py parse FILE DEPTH ST   -> cluster id per line, then '#TEMPLATES' and 'id<TAB>template'
  run.py bench FILE DEPTH ST   -> JSON timings
"""
import json, resource, sys, time
from importlib.metadata import version
from drain3.drain import Drain

mode, path, depth, st = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
# optional key=value: max_clusters=N delims=<json list> match=never|fallback|always
opt = dict(a.split("=", 1) for a in sys.argv[5:])
def mkdrain():
    return Drain(depth=depth, sim_th=st, max_children=100,
                 max_clusters=int(opt["max_clusters"]) if "max_clusters" in opt else None,
                 extra_delimiters=json.loads(opt.get("delims", "[]")))

scale = 1 if sys.platform == "darwin" else 1024
if mode == "mem":  # streamed: lines are not kept, so peak RSS is the parser's
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    d, n = mkdrain(), 0
    with open(path, encoding="utf-8", errors="replace", newline="\n") as f:
        for l in f:
            d.add_log_message(l[:-1] if l.endswith("\n") else l)
            n += 1
    print(json.dumps({"impl": "logpai/Drain3", "lines": n, "clusters": len(d.clusters), "rss_base": rss0 * scale,
                      "rss_peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale}))
    sys.exit(0)
lines = open(path, encoding="utf-8", errors="replace").read().split("\n")
if lines and lines[-1] == "":
    lines.pop()
if mode == "load":
    scale = 1 if sys.platform == "darwin" else 1024
    print(json.dumps({"rss_peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale, "lines": len(lines)}))
    sys.exit(0)
d = mkdrain()

if mode == "parse":
    out = sys.stdout
    ids = [d.add_log_message(l)[0].cluster_id for l in lines]
    out.write("\n".join(map(str, ids)) + "\n#TEMPLATES\n")
    for c in sorted(d.clusters, key=lambda c: c.cluster_id):
        out.write(f"{c.cluster_id}\t{c.get_template()}\n")
    if "match" in opt:
        out.write("#MATCH\n")
        for l in lines:
            c = d.match(l, opt["match"])
            out.write(f"{c.cluster_id if c else 0}\n")
else:
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t0 = time.perf_counter()
    for l in lines:
        d.add_log_message(l)
    t1 = time.perf_counter()
    matched = 0
    for l in lines:
        if d.match(l) is not None:
            matched += 1
    t2 = time.perf_counter()
    rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    scale = 1 if sys.platform == "darwin" else 1024
    print(json.dumps({"impl": "logpai/Drain3", "version": version("drain3"), "lines": len(lines),
                      "train_s": t1 - t0, "match_s": t2 - t1, "clusters": len(d.clusters),
                      "matched": matched, "rss_before": rss0 * scale, "rss_peak": rss1 * scale}))
