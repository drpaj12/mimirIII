#!/usr/bin/env python3
"""stats_table.py: word-level cells after proc / after opt / before lower per design -> results/cells.tsv."""
import glob, os, re, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # suite root


def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


RUNS = _need("BARREL_RUNS")
out = ["design\tafter_proc\tafter_opt\tbefore_lower"]
for d in sorted(glob.glob(f"{RUNS}/stats/*")):
    blocks, cur = [], None
    for l in open(f"{d}/stats.log"):
        if "stats: design:" in l:
            cur = {}; blocks.append(cur)
        m = re.search(r"cell \$(\w+) (\d+)", l)
        if m and cur is not None and not m.group(1).startswith(("_CONST", "port_")):
            cur[m.group(1)] = int(m.group(2))
    out.append(os.path.basename(d) + "\t" + "\t".join(" ".join(f"{k}={v}" for k, v in sorted(b.items())) for b in blocks))
open(f"{S}/results/cells.tsv", "w").write("\n".join(out) + "\n")
print("\n".join(out))
