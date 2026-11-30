#!/usr/bin/env python3
"""gen_variants.py: experiment variants (not part of the benchmark set) for the question "why do the
C16 forms miss the 32-LUT mapping?" (Peter 2026-11-30).
  C16to1_DTREE_NOT_PIPELINED: the C16to1 function written per output bit as a full binary decision
  tree on the select bits (s0[3] at the root, s0[0] next to the data), with no sharing in the source.
  It is what a front end would produce if it lowered each 16:1 case into a mux tree over the binary
  select instead of a one-hot $pmux with $eq decoders. Any sharing between bits must come from
  structural hashing.
Writes variants/src/<NAME>.v and variants/tests/tb_<NAME>.v (same exhaustive testbench as gen.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tree(func, i, lo, n, bit):
    """Decision tree for output bit i over shift amounts lo..lo+n-1, splitting on select bit `bit`."""
    if n == 1:
        return gen.src(func, "d0", i, lo)
    h = n // 2
    return f"(s0[{bit}] ? {tree(func, i, lo + h, h, bit - 1)} : {tree(func, i, lo, h, bit - 1)})"


def dtree(func):
    form = "C16to1_DTREE_NOT_PIPELINED"
    n = gen.name(func, form)
    L = gen.header(n, func, form, ["EXPERIMENT VARIANT: per bit a binary decision tree on s0 (s0[3] root)."])
    L += ["  // per bit: binary decision tree on the select bits", "  reg [15:0] m;", "  always @(*) begin"]
    L += [f"    m[{i}] = {tree(func, i, 0, 16, 3)};" for i in range(16)]
    L += ["  end", "", "  // rank 2: output registers", "  always @(posedge clk) dout <= m;", "", "endmodule"]
    return n, form, "\n".join(L) + "\n"


def main():
    for d in ("variants/src", "variants/tests"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    for func in gen.FUNCS:
        n, form, v = dtree(func)
        open(os.path.join(ROOT, "variants/src", n + ".v"), "w").write(v)
        open(os.path.join(ROOT, "variants/tests", f"tb_{n}.v"), "w").write(gen.tb(func, form))
        print(n)


if __name__ == "__main__":
    main()
