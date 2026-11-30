#!/usr/bin/env python3
"""vprx.py: VPR experiments on the barrel set with locked IOs and an exact-fit grid.

Input per (arch tag, design): the BLIF VPR saw in the odin3-flow run
(runs/<tag>/<design>/flow/vpr/run/<design>.pre-vpr.blif; Odin III provenance hash names kept).

Steps (each writes under runs/<tag>/<design>/vprx/):
  pack     VPR --pack twice: arm 'default' (allow_unrelated_clustering auto, as the flow) and arm
           'dense' (allow_unrelated_clustering on). Cluster counts -> pack.json.
  grid     smallest near-square interior w x h with w*h >= clusters of the dense packing; writes an
           arch copy with <fixed_layout name="gWxH"> (perimeter io, empty corners, clb fill; no memory
           or multiplier columns, the designs use none) and the IO lock file io.place:
           din[0..15] left edge (bottom to top) then top edge, sh[0..3] + clk bottom edge, dout[0..15]
           right edge then top edge (8 pads per io tile in both architectures).
  anneal   VPR place (annealer, IOs locked by --fix_clusters) + route on the dense packing:
           seed 1 with the minimum channel width search -> W_min; W = ceil(1.3 W_min) (the VTR
           flow's relaxed width); then seeds 1..5 routed at W. -> anneal.json
  brute    every injective assignment of the clusters to the w*h clb sites (IOs locked as above),
           each routed by VPR at W (route only, same .net) -> brute.tsv (perm, routed CPD, WL,
           success). Capped by --max-perms (default 50000).
"""
import argparse, itertools, json, math, os, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor



def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


R = _need("BARREL_RUNS")  # run root (runs/<tag>/<design>/..., arch copies)
VTR = _need("VTR_ROOT")
VPR = f"{VTR}/build/vpr/vpr"
ARCH = {"n10": f"{VTR}/vtr_flow/arch/timing/k6_N10_40nm.xml",
        "frac": f"{VTR}/vtr_flow/arch/timing/k6_frac_N10_frac_chain_mem32K_40nm.xml"}
COMMON = ["--max_router_iterations", "100"]
# packing arms: default = as the VTR flow; dense = unrelated clustering on; full = dense plus
# 100 % external pin utilisation target (packs as densely as the packer can)
PACK_ARMS = {"default": ["--allow_unrelated_clustering", "auto"],
             "dense": ["--allow_unrelated_clustering", "on"],
             "full": ["--allow_unrelated_clustering", "on", "--target_ext_pin_util", "1.0"]}


def run(cmd, cwd, log):
    with open(log, "w") as f:
        f.write("$ " + " ".join(cmd) + "\n")
        f.flush()
        return subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT).returncode


def paths(tag, des):
    base = f"{R}/{tag}/{des}"
    return base, f"{base}/flow/vpr/run/{des}.pre-vpr.blif", f"{base}/vprx"


def clusters_in(net):
    root = ET.parse(net).getroot()
    return [b.get("name") for b in root.findall("block") if b.get("instance", "").startswith("clb")]


def arch_copy(tag):
    """One arch copy per tag: the original plus fixed layouts gWxH (w, h = 1..8; perimeter io, empty
    corners, clb fill; no memory/multiplier columns). Packing and placement both use it, since VPR
    checks the architecture SHA of the .net. --device auto still uses the original auto_layout."""
    ap = f"{R}/arch/{os.path.basename(ARCH[tag])[:-4]}.fixed.xml"
    if os.path.exists(ap):
        return ap
    os.makedirs(f"{R}/arch", exist_ok=True)
    fixed = ""
    for w in range(1, 9):
        for h in range(1, 9):
            fixed += (f'    <fixed_layout name="g{w}x{h}" width="{w + 2}" height="{h + 2}">\n'
                      '      <perimeter type="io" priority="100"/>\n'
                      '      <corners type="EMPTY" priority="101"/>\n'
                      '      <fill type="clb" priority="10"/>\n'
                      '    </fixed_layout>\n')
    src = open(ARCH[tag]).read()
    open(ap, "w").write(src.replace("</auto_layout>\n", "</auto_layout>\n" + fixed, 1))
    return ap


def do_pack(tag, des):
    base, blif, X = paths(tag, des)
    os.makedirs(X, exist_ok=True)
    out = {}
    for arm, opt in PACK_ARMS.items():
        d = f"{X}/pack-{arm}"
        os.makedirs(d, exist_ok=True)
        rc = run([VPR, arch_copy(tag), des, "--circuit_file", blif, "--pack"] + opt +
                 ["--net_file", f"{d}/{des}.net"] + COMMON, d, f"{d}/vpr.log")
        log = open(f"{d}/vpr.log").read()
        fle = re.search(r"^\s+fle\s+:\s+(\d+)", log, re.M)
        out[arm] = dict(rc=rc, clusters=len(clusters_in(f"{d}/{des}.net")) if rc == 0 else None,
                        bles=int(fle.group(1)) if fle else None)
    json.dump(out, open(f"{X}/pack.json", "w"), indent=1)
    return out


def grid_dims(n):
    """Exact fit w*h == n when the aspect ratio is at most 2 (w >= h), else near-square
    w = ceil(sqrt(n)), h = ceil(n / w)."""
    for h in range(int(math.isqrt(n)), 0, -1):
        if n % h == 0 and (n // h) <= 2 * h:
            return n // h, h
    w = math.isqrt(n - 1) + 1
    return w, math.ceil(n / w)


def do_grid(tag, des, arm):
    base, blif, X0 = paths(tag, des)
    pk = json.load(open(f"{X0}/pack.json"))
    n = pk[arm]["clusters"]
    X = f"{X0}/{arm}"
    os.makedirs(X, exist_ok=True)
    w, h = grid_dims(n)
    name = f"g{w}x{h}"
    ap = arch_copy(tag)
    # IO slots: left (x=0, y=1..h), right (x=w+1), bottom (y=0, x=1..w), top (y=h+1)
    cap = 8
    left = [(0, y, s) for y in range(1, h + 1) for s in range(cap)]
    right = [(w + 1, y, s) for y in range(1, h + 1) for s in range(cap)]
    bottom = [(x, 0, s) for x in range(1, w + 1) for s in range(cap)]
    top = [(x, h + 1, s) for x in range(1, w + 1) for s in range(cap)]
    ins = left + top[: len(top) // 2]
    outs = right + top[len(top) // 2:][::-1]
    if len(ins) < 16 or len(outs) < 16 or len(bottom) < 5:
        raise SystemExit(f"{des}: grid {name} too small for the IO rule")
    lines = [f"din[{i}]\t{x}\t{y}\t{s}\t0" for i, (x, y, s) in enumerate(ins[:16])]
    lines += [f"sh[{i}]\t{x}\t{y}\t{s}\t0" for i, (x, y, s) in enumerate(bottom[:4])]
    x, y, s = bottom[4]
    lines.append(f"clk\t{x}\t{y}\t{s}\t0")
    lines += [f"out:dout[{i}]\t{x}\t{y}\t{s}\t0" for i, (x, y, s) in enumerate(outs[:16])]
    open(f"{X}/io.place", "w").write("\n".join(lines) + "\n")
    g = dict(clusters=n, w=w, h=h, device=name, sites=w * h, arch=ap,
             perms=math.perm(w * h, n))
    json.dump(g, open(f"{X}/grid.json", "w"), indent=1)
    return g


def parse_route(log):
    t = open(log).read()
    cpd = re.search(r"Final critical path delay \(least slack\): ([\d.]+) ns", t)
    wl = re.search(r"Total wirelength: (\d+)", t)
    w = re.search(r"Best routing used a channel width factor of (\d+)", t) or \
        re.search(r"Circuit successfully routed with a channel width factor of (\d+)", t)
    ok = "Circuit successfully routed" in t
    return dict(ok=ok, cpd_ns=float(cpd.group(1)) if cpd else None, wl=int(wl.group(1)) if wl else None,
                chan_w=int(w.group(1)) if w else None)


def do_anneal(tag, des, arm):
    base, blif, X0 = paths(tag, des)
    X = f"{X0}/{arm}"
    g = json.load(open(f"{X}/grid.json"))
    net = f"{X0}/pack-{arm}/{des}.net"
    res = {}
    d = f"{X}/anneal-minw"
    os.makedirs(d, exist_ok=True)
    run([VPR, g["arch"], des, "--circuit_file", blif, "--net_file", net, "--place", "--route", "--analysis",
         "--device", g["device"], "--fix_clusters", f"{X}/io.place", "--seed", "1",
         "--place_file", f"{d}/{des}.place", "--route_file", f"{d}/{des}.route"] + COMMON, d, f"{d}/vpr.log")
    res["minw"] = parse_route(f"{d}/vpr.log")
    W = math.ceil(1.3 * res["minw"]["chan_w"])
    W += W % 2  # unidirectional routing needs an even width
    res["W"] = W
    for seed in range(1, 6):
        d = f"{X}/anneal-s{seed}"
        os.makedirs(d, exist_ok=True)
        run([VPR, g["arch"], des, "--circuit_file", blif, "--net_file", net, "--place", "--route", "--analysis",
             "--device", g["device"], "--fix_clusters", f"{X}/io.place", "--seed", str(seed),
             "--route_chan_width", str(W), "--place_file", f"{d}/{des}.place",
             "--route_file", f"{d}/{des}.route"] + COMMON, d, f"{d}/vpr.log")
        r = parse_route(f"{d}/vpr.log")
        r["clb_sites"] = clb_sites(f"{d}/{des}.place", g)
        res[f"s{seed}"] = r
    json.dump(res, open(f"{X}/anneal.json", "w"), indent=1)
    return res


def clb_sites(place, g):
    """Cluster -> site index (x-1)*h + (y-1), listed in cluster order of the .net."""
    loc = {}
    for l in open(place):
        p = l.split()
        if len(p) >= 4 and not l.startswith(("#", "Netlist", "Array")):
            loc[p[0]] = (int(p[1]), int(p[2]))
    return loc


def do_brute(tag, des, arm, jobs, max_perms, w_over=None):
    """w_over: route at this channel width instead of the anneal W; outputs go to <arm>/W<w>/ and the
    annealer placements are scored by their brute-force CPD at that width."""
    base, blif, X0 = paths(tag, des)
    XA = f"{X0}/{arm}"
    g = json.load(open(f"{XA}/grid.json"))
    an = json.load(open(f"{XA}/anneal.json"))
    W = w_over or an["W"]
    X = f"{XA}/W{W}" if w_over else XA
    os.makedirs(X, exist_ok=True)
    net = f"{X0}/pack-{arm}/{des}.net"
    if g["perms"] > max_perms:
        json.dump(dict(skipped=True, perms=g["perms"], cap=max_perms), open(f"{X}/brute.json", "w"))
        return
    ref = open(f"{XA}/anneal-s1/{des}.place").read().splitlines()
    head = [l for l in ref[:5]]
    io = [l for l in ref[5:] if l.split() and l.split()[0] not in set(clusters_in(net))]
    cl = clusters_in(net)
    sites = [(x, y) for x in range(1, g["w"] + 1) for y in range(1, g["h"] + 1)]
    B = f"{X}/brute"
    os.makedirs(B, exist_ok=True)
    rows = []

    def one(i_perm):
        i, perm = i_perm
        d = f"{B}/w{i % jobs}"
        os.makedirs(d, exist_ok=True)
        pf = f"{d}/{des}.place"
        body = [f"{c}\t{sites[s][0]}\t{sites[s][1]}\t0\t0\t#{k}" for k, (c, s) in enumerate(zip(cl, perm))]
        open(pf, "w").write("\n".join(head + body + io) + "\n")
        run([VPR, g["arch"], des, "--circuit_file", blif, "--net_file", net, "--place_file", pf, "--route",
             "--device", g["device"], "--route_chan_width", str(W), "--route_file", f"{d}/{des}.route",
             "--analysis"] + COMMON, d, f"{d}/vpr.log")
        r = parse_route(f"{d}/vpr.log")
        return i, perm, r

    perms = list(enumerate(itertools.permutations(range(len(sites)), len(cl))))
    # jobs workers, each its own directory: hand out work in slices so worker k only uses w{k}
    out = open(f"{X}/brute.tsv", "w")
    out.write("perm_id\tperm\tok\tcpd_ns\twl\n")

    # one() picks its directory from i % jobs; perms[k::jobs] all have i % jobs == k
    def worker(k):
        return [one(item) for item in perms[k::jobs]]

    with ThreadPoolExecutor(jobs) as ex:
        for res in ex.map(worker, range(jobs)):
            rows.extend(res)
    rows.sort()
    for i, perm, r in rows:
        out.write(f"{i}\t{' '.join(map(str, perm))}\t{int(r['ok'])}\t{r['cpd_ns']}\t{r['wl']}\n")
    out.close()
    ok = [r for r in rows if r[2]["ok"]]
    best_cpd = min(ok, key=lambda r: (r[2]["cpd_ns"], r[2]["wl"]))
    best_wl = min(ok, key=lambda r: (r[2]["wl"], r[2]["cpd_ns"]))
    summ = dict(perms=len(rows), routed=len(ok), W=W, sites=sites, clusters=cl,
                best_cpd=dict(id=best_cpd[0], perm=best_cpd[1], **best_cpd[2]),
                best_wl=dict(id=best_wl[0], perm=best_wl[1], **best_wl[2]),
                worst_cpd=max(r[2]["cpd_ns"] for r in ok), median_cpd=sorted(r[2]["cpd_ns"] for r in ok)[len(ok) // 2])
    # where the annealer's placements (seeds 1..5) fall in the brute-force distribution
    site_of = {xy: k for k, xy in enumerate(sites)}
    by_perm = {tuple(p): r for _, p, r in rows}
    summ["anneal"] = {}
    for sd in range(1, 6):
        loc = clb_sites(f"{XA}/anneal-s{sd}/{des}.place", g)
        p = tuple(site_of[loc[c]] for c in cl)
        r = by_perm.get(p)
        a_cpd = an[f"s{sd}"]["cpd_ns"] if not w_over else (r["cpd_ns"] if r and r["ok"] else None)
        summ["anneal"][f"s{sd}"] = dict(perm=p, anneal_cpd=a_cpd, brute_cpd_same_perm=r["cpd_ns"] if r else None,
                                        share_better=(sum(1 for q in ok if q[2]["cpd_ns"] < a_cpd) / len(ok))
                                        if a_cpd is not None else None)
    json.dump(summ, open(f"{X}/brute.json", "w"), indent=1)
    # keep the best-CPD and best-WL placements
    for tagb, b in (("best_cpd", best_cpd), ("best_wl", best_wl)):
        body = [f"{c}\t{sites[s][0]}\t{sites[s][1]}\t0\t0\t#{k}" for k, (c, s) in enumerate(zip(cl, b[1]))]
        open(f"{X}/{tagb}.place", "w").write("\n".join(head + body + io) + "\n")
    shutil.rmtree(B, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["pack", "grid", "anneal", "brute"])
    ap.add_argument("tag")
    ap.add_argument("design")
    ap.add_argument("--arm", default="dense", choices=["dense", "full"])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--max-perms", type=int, default=50000)
    ap.add_argument("--W", type=int, default=None, help="brute: channel width override")
    a = ap.parse_args()
    if a.step == "pack":
        print(json.dumps(do_pack(a.tag, a.design)))
    elif a.step == "grid":
        print(json.dumps(do_grid(a.tag, a.design, a.arm)))
    elif a.step == "anneal":
        r = do_anneal(a.tag, a.design, a.arm)
        print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "clb_sites"}) for k, v in r.items()}))
    else:
        do_brute(a.tag, a.design, a.arm, a.jobs, a.max_perms, a.W)


if __name__ == "__main__":
    sys.exit(main())
