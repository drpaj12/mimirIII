#!/usr/bin/env python3
"""prov.py: provenance tables for the barrel set.

From each odin3-flow run (--timing-attr --prov-cut: hash names + name map <top>.blif.names) map every
LUT and flip-flop of the BLIF to its HDL statement (file:line) and give the statement a role from
the generated source:
  R1 = input register (d0/s0), R2 = middle register (d1/s1, pipelined only), RO = output register
  (dout), S1.b<i> / S2.b<i> = 4:1 case of output bit i in stage 1 / stage 2, C.b<i> = 16:1 case of
  bit i (C16to1), C.all = the one 16-arm case (C16to16).
Writes
  results/prov_luts.tsv      one row per (arch, design): LUTs per role class, LUTs per HDL statement
  results/prov/<arch>/<design>.<arm>.clusters.tsv  per cluster of the VPR packing arm: atoms by role
"""
import glob, os, re, collections, sys
import xml.etree.ElementTree as ET

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # suite root


def _need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"error: {name} is not set")
    return v


RUNS = _need("BARREL_RUNS")


def roles(src):
    lines = open(src).read().splitlines()
    role = {}
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if s.startswith("case ("):
            m = re.search(r"(m1|m2|m)\[(\d+)\]", lines[i])  # first arm, next line
            if m:
                role[i] = {"m1": "S1", "m2": "S2", "m": "C"}[m.group(1)] + f".b{m.group(2)}"
            else:
                role[i] = "C.all"
        elif s.startswith("always @(posedge clk)"):
            nxt = s + " " + (lines[i] if i < len(lines) else "")
            role[i] = "RO" if "dout" in nxt else ("R2" if "d1" in nxt else "R1")
    return role


def name_lines(names):
    out = {}
    for l in open(names):
        p = l.rstrip("\n").split("\t")
        if p[0] == "O" and len(p) >= 10 and p[2] == "net":
            out[p[3]] = int(p[7])
    return out


def atom_role(name, nl, role):
    if name.startswith("dout["):
        return "RO"
    ln = nl.get(name)
    return role.get(ln, f"line{ln}") if ln else "?"


def main():
    rows = ["arch\tdesign\tluts\tluts_by_role_class\thdl_statements_with_luts\tluts_per_statement"]
    for d in sorted(glob.glob(f"{RUNS}/*/*/flow")):
        t, des = d.split("/")[-3:-1]
        role = roles(f"{S}/rtl/{des}.v")
        nl = name_lines(glob.glob(f"{d}/odin3/*.blif.names")[0])
        blif = open(glob.glob(f"{d}/odin3/*.blif")[0]).read()
        luts = [m.group(1).split()[-1] for m in re.finditer(r"^\.names (.*)$", blif, re.M)
                if len(m.group(1).split()) >= 3]
        by_stmt = collections.Counter(nl.get(o) for o in luts)
        by_cls = collections.Counter(role.get(nl.get(o), "?").split(".")[0] for o in luts)
        per = collections.Counter(by_stmt.values())
        rows.append("\t".join([t, des, str(len(luts)), " ".join(f"{k}={v}" for k, v in sorted(by_cls.items())),
                               str(len(by_stmt)), " ".join(f"{v}x{k}" for k, v in sorted(per.items()))]))
        for arm in ("default", "dense", "full"):
            net = glob.glob(f"{RUNS}/{t}/{des}/vprx/pack-{arm}/*.net")
            if not net:
                continue
            root = ET.parse(net[0]).getroot()
            os.makedirs(f"{S}/results/prov/{t}", exist_ok=True)
            out = ["cluster\tbles\tluts\tffs\tatoms_by_role"]
            for b in root.findall("block"):
                if not b.get("instance", "").startswith("clb"):
                    continue
                lut = [x.get("name") for x in b.iter("block")
                       if re.match(r"lut(6|5|4)?\[", x.get("instance", "")) and x.get("name") not in (None, "open")
                       and x.find("block") is None]
                ff = [x.get("name") for x in b.iter("block")
                      if x.get("instance", "").startswith("ff[") and x.get("name") not in (None, "open")]
                c = collections.Counter()
                for a in lut:
                    c["L:" + atom_role(a, nl, role)] += 1
                for a in ff:
                    c["F:" + atom_role(a, nl, role)] += 1
                bles = len([x for x in b.findall("block") if x.get("name") not in (None, "open")])
                out.append(f"{b.get('name')}\t{bles}\t{len(lut)}\t{len(ff)}\t" +
                           " ".join(f"{k}" + (f"x{v}" if v > 1 else "") for k, v in sorted(c.items())))
            open(f"{S}/results/prov/{t}/{des}.{arm}.clusters.tsv", "w").write("\n".join(out) + "\n")
    open(f"{S}/results/prov_luts.tsv", "w").write("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
