#!/usr/bin/env python3
"""brute_table.py: brute-force placement results vs the annealer -> results/brute.tsv.
Per (arch, design, arm): placements tried / routed at W, best / median / worst routed CPD, best WL,
annealer CPD per seed and the share of placements strictly faster than the annealer's best seed."""
import glob, json, os, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # suite root


def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


RUNS = _need("BARREL_RUNS")
cols = ["arch", "design", "arm", "clusters", "device", "perms", "routed", "W", "best_cpd", "median_cpd", "worst_cpd",
        "best_cpd_wl", "best_wl", "best_wl_cpd", "anneal_cpd_s1..s5", "anneal_best", "gap_pct", "share_faster_than_anneal_best"]
out = ["\t".join(cols)]
for f in sorted(glob.glob(f"{RUNS}/*/*/vprx/*/brute.json")):
    p = f.split("/"); t, d, arm = p[-5], p[-4], p[-2]
    b = json.load(open(f))
    if b.get("skipped"):
        continue
    g = json.load(open(f.replace("brute.json", "grid.json")))
    an = [b["anneal"][f"s{i}"]["anneal_cpd"] for i in range(1, 6)]
    ab = min(an)
    sh = min(b["anneal"][f"s{i}"]["share_better"] for i in range(1, 6))
    out.append("\t".join(map(str, [t, d, arm, g["clusters"], g["device"], b["perms"], b["routed"], b["W"],
        b["best_cpd"]["cpd_ns"], b["median_cpd"], b["worst_cpd"], b["best_cpd"]["wl"], b["best_wl"]["wl"],
        b["best_wl"]["cpd_ns"], " ".join(f"{x:.4f}" for x in an), ab,
        round(100 * (ab / b["best_cpd"]["cpd_ns"] - 1), 2), round(sh, 4)])))
open(f"{S}/results/brute.tsv", "w").write("\n".join(out) + "\n")
print("\n".join(out))
