"""Turn the Loghub-2k CSVs into one masked-content file per dataset.

data/prep/<DS>.txt    masked log content, one line per log line (input to every parser)
data/prep/<DS>.truth  ground-truth template per line
Masking follows logparser's Drain benchmark: each regex match becomes `<*>`.
"""
import csv, os, re, sys
from settings import SETTINGS

here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(here, "data/prep"), exist_ok=True)
for ds, s in SETTINGS.items():
    rows = list(csv.DictReader(open(os.path.join(here, f"data/{ds}_2k.csv"), encoding="utf-8")))
    regs = [re.compile(r) for r in s["regex"]]
    with open(os.path.join(here, f"data/prep/{ds}.txt"), "w", encoding="utf-8") as out, \
         open(os.path.join(here, f"data/prep/{ds}.truth"), "w", encoding="utf-8") as truth:
        for r in rows:
            line = r["Content"].replace("\n", " ").replace("\r", " ")
            for rg in regs:
                line = rg.sub("<*>", line)
            out.write(line + "\n")
            truth.write(r["EventTemplate"].replace("\n", " ") + "\n")
    print(ds, len(rows), file=sys.stderr)
