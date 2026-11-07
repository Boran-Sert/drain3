"""Check that an implementation produces exactly logpai/Drain3's clusters:
same cluster id for every line and the same final templates.

  python parity.py <runner command...>      (default: the Rust drain3 runner)
Inputs: the 16 Loghub-2k datasets (benchmark settings) and, with --raw, the
same datasets unmasked with Drain3 defaults.
"""
import os, subprocess, sys
from settings import SETTINGS

here = os.path.dirname(os.path.abspath(__file__))
PY = [os.path.join(here, ".venv/bin/python"), os.path.join(here, "impls/python/run.py")]

def parse(cmd, path, depth, st, opts=()):
    out = subprocess.run(cmd + ["parse", path, str(depth), str(st), *opts], capture_output=True, text=True, check=True).stdout
    ids, _, rest = out.partition("#TEMPLATES\n")
    tpl, _, m = rest.partition("#MATCH\n")
    t = dict(l.split("\t", 1) for l in tpl.splitlines())
    return ids.split() + ["#MATCH"] + m.split(), t

def main():
    args = [a for a in sys.argv[1:] if a != "--raw"]
    cmd = args or [os.path.join(here, "bin/drain3")]
    cases = [(ds, f"data/prep/{ds}.txt", s["depth"], s["st"], ["match=never"]) for ds, s in SETTINGS.items()]
    if "--raw" in sys.argv:
        for ds in SETTINGS:
            raw = f"data/prep/{ds}.raw"
            cases += [
                (ds + "/raw", raw, 4, 0.4, ["match=fallback"]),
                (ds + "/raw/always", raw, 4, 0.4, ["match=always"]),
                (ds + "/raw/lru50", raw, 4, 0.4, ["max_clusters=50", "match=never"]),
                (ds + "/raw/delims", raw, 5, 0.5, ['delims=["_", "=", ":"]', "match=fallback"]),
                (ds + "/raw/delims-multi", raw, 4, 0.4, ['delims=[", ", "::", "->", "="]', "match=never"]),
            ]
    bad = 0
    for name, path, depth, st, opts in cases:
        path = os.path.join(here, path)
        ri, rt = parse(PY, path, depth, st, opts)
        oi, ot = parse(cmd, path, depth, st, opts)
        same_ids = ri == oi
        same_t = rt == ot
        if not (same_ids and same_t):
            bad += 1
            diff = next((i for i, (a, b) in enumerate(zip(ri, oi)) if a != b), None)
            print(f"DIFF {name}: ids={'ok' if same_ids else f'first diff at line {diff}'} "
                  f"templates={'ok' if same_t else f'{len(rt)} vs {len(ot)}'}")
            for k in sorted(set(rt) | set(ot), key=int):
                if rt.get(k) != ot.get(k):
                    print(f"   cluster {k}: drain3={rt.get(k)!r}\n   {' '*len(k)}         ours={ot.get(k)!r}")
                    break
        else:
            print(f"same {name}: {len(rt)} clusters")
    print("ALL IDENTICAL" if not bad else f"{bad} case(s) differ")
    sys.exit(1 if bad else 0)

main()
