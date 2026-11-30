#!/usr/bin/env python3
"""vprx_table.py: packing arms, grid and annealer results per (arch, design, arm) -> results/vprx.tsv.
ideal_clb = ceil(BLEs / 10)."""
import glob, json, os, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # suite root


def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


RUNS = _need("BARREL_RUNS")
cols = ["arch", "design", "bles", "clb_default", "clb_dense", "clb_full", "ideal_clb", "arm", "device", "perms",
        "minW", "W", "cpd_s1..s5", "wl_s1..s5"]
out = ["\t".join(cols)]
for X0 in sorted(glob.glob(f"{RUNS}/*/*/vprx")):
    t, d = X0.split("/")[-3:-1]
    p = json.load(open(f"{X0}/pack.json"))
    for arm in ("dense", "full"):
        X = f"{X0}/{arm}"
        g = json.load(open(f"{X}/grid.json")) if os.path.exists(f"{X}/grid.json") else {}
        a = json.load(open(f"{X}/anneal.json")) if os.path.exists(f"{X}/anneal.json") else {}
        s = [a.get(f"s{i}", {}) for i in range(1, 6)]
        out.append("\t".join(map(str, [t, d, p[arm]["bles"], p["default"]["clusters"], p["dense"]["clusters"],
            p["full"]["clusters"], -(-p[arm]["bles"] // 10), arm, g.get("device", ""), g.get("perms", ""),
            a.get("minw", {}).get("chan_w", ""), a.get("W", ""),
            " ".join(str(x.get("cpd_ns")) for x in s), " ".join(str(x.get("wl")) for x in s)])))
open(f"{S}/results/vprx.tsv", "w").write("\n".join(out) + "\n")
print("\n".join(out))
