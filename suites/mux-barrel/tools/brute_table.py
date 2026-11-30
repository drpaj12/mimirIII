#!/usr/bin/env python3
"""brute_table.py: brute-force placement results vs the annealer -> results/brute.tsv.
Per (arch, design, arm): placements tried / routed at W, best / median / worst routed CPD, best WL,
annealer CPD per seed and the share of placements strictly faster than the annealer's best seed.
Rows from a channel-width override run (<arm>/W<w>/brute.json, vprx.py brute --W) have arm "<arm>@W<w>";
their annealer CPDs are the annealer placements re-routed at that width (None = did not route)."""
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
files = glob.glob(f"{RUNS}/*/*/vprx/*/brute.json") + glob.glob(f"{RUNS}/*/*/vprx/*/W*/brute.json")
for f in sorted(files):
    over = os.path.basename(os.path.dirname(f)).startswith("W")
    base = os.path.dirname(os.path.dirname(f)) if over else os.path.dirname(f)
    p = base.split("/"); t, d, arm = p[-4], p[-3], p[-1]
    if over:
        arm += "@" + os.path.basename(os.path.dirname(f))
    b = json.load(open(f))
    if b.get("skipped"):
        continue
    g = json.load(open(f"{base}/grid.json"))
    an = [b["anneal"][f"s{i}"]["anneal_cpd"] for i in range(1, 6)]
    ab = min(x for x in an if x is not None)
    sh = min(b["anneal"][f"s{i}"]["share_better"] for i in range(1, 6) if b["anneal"][f"s{i}"]["share_better"] is not None)
    out.append("\t".join(map(str, [t, d, arm, g["clusters"], g["device"], b["perms"], b["routed"], b["W"],
        b["best_cpd"]["cpd_ns"], b["median_cpd"], b["worst_cpd"], b["best_cpd"]["wl"], b["best_wl"]["wl"],
        b["best_wl"]["cpd_ns"], " ".join(f"{x:.4f}" if x is not None else "NA" for x in an), ab,
        round(100 * (ab / b["best_cpd"]["cpd_ns"] - 1), 2), round(sh, 4)])))
open(f"{S}/results/brute.tsv", "w").write("\n".join(out) + "\n")
print("\n".join(out))
