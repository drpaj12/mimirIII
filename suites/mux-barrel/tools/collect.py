#!/usr/bin/env python3
"""collect.py: one row per (arch, design) from runs/<arch>/<design>/flow: LUTs by input count,
FFs, BLEs (fle), CLBs, grid, min W, CPD, WL, LUT levels on path 1. Writes results/flow.tsv."""
import glob, json, os, re, collections, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # suite root


def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


# RUNS overrides the run root (variants: RUNS=$BARREL_RUNS/variants OUT=<suite>/variants/flow.tsv)
RUNS = os.environ.get("RUNS") or _need("BARREL_RUNS")
OUTF = os.environ.get("OUT", f"{S}/results/flow.tsv")
rows = []
for d in sorted(glob.glob(f"{RUNS}/*/*/flow")):
    arch, des = d.split("/")[-3:-1]
    s = json.load(open(f"{d}/summary.json"))
    blif = glob.glob(f"{d}/odin3/*.blif")[0]
    txt = open(blif).read()
    ks = collections.Counter()
    for m in re.finditer(r"^\.names (.*)$", txt, re.M):
        ks[len(m.group(1).split()) - 1] += 1
    ffs = len(re.findall(r"^\.latch", txt, re.M))
    log = open(glob.glob(f"{d}/vpr/run/vpr_stdout.log")[0]).read()
    fle = re.search(r"^\s+fle\s+:\s+(\d+)", log, re.M)
    grid = re.search(r"FPGA sized to (\d+ x \d+)", log)
    rpt = open(glob.glob(f"{d}/vpr/run/report_timing.setup.rpt")[0]).read()
    p1 = re.split(r"^#Path \d+", rpt, flags=re.M)[1]
    levels = len(re.findall(r"\.out\[\d+\] \(\.names\)", p1))
    rows.append(dict(arch=arch, design=des, luts=s["luts"], luts_by_k=" ".join(f"{k}:{v}" for k, v in sorted(ks.items())),
                     ffs=ffs, bles=int(fle.group(1)) if fle else "", clbs=s["clbs"], grid=grid.group(1) if grid else "",
                     min_w=s["min_chan_width"], cpd_ns=round(s["crit_path_ns"], 4), wl=s["wirelength"], lut_levels=levels))
os.makedirs(f"{S}/results", exist_ok=True)
cols = list(rows[0])
with open(OUTF, "w") as f:
    f.write("\t".join(cols) + "\n")
    for r in rows:
        f.write("\t".join(str(r[c]) for c in cols) + "\n")
print(open(OUTF).read())
