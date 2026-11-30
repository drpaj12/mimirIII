#!/usr/bin/env bash
# abc_probe.sh: why do the C16 forms miss 32 LUTs? Re-map each mapped n10 BLIF of the barrel set with
# three ABC scripts and count LUTs (nodes with >= 2 inputs) and LUT levels; check every result with
# ABC cec against the input BLIF. "collapse" rebuilds each output as a global BDD (a decision diagram
# on the inputs), which throws away the one-hot $pmux structure the front end produced.
# ABC = the VTR 3c9a4d23b2 build (build/abc/abc in the VTR tree). Out: <suite>/variants/abc_probe.tsv
# Env (required): ABC_BIN (the abc binary), BARREL_RUNS (run root holding n10/*/flow/odin3/*.blif).
# Scratch files go to $BARREL_RUNS/abc_probe.
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${ABC_BIN:?ABC_BIN is not set}" "${BARREL_RUNS:?BARREL_RUNS is not set}"
ABC=$ABC_BIN
OUT=$S/variants/abc_probe.tsv
T=$BARREL_RUNS/abc_probe; mkdir -p $T
echo -e "design\tscript\tluts\tlevels\tcec" > $OUT
for B in $BARREL_RUNS/n10/*/flow/odin3/*.blif; do
  d=$(basename $B .blif)
  i=0
  for scr in "strash; if -K 6" "collapse; strash; if -K 6" "collapse; strash; dch -f; if -K 6; mfs2"; do
    i=$((i+1)); o=$T/$d.$i.blif
    lev=$(timeout 300 $ABC -q "read_blif $B; $scr; write_blif $o; print_stats" 2>&1 | grep 'nd =' | sed 's/.*lev = *\([0-9]*\).*/\1/')
    n=$(awk '/^\.names/{if(NF>=4)c++}END{print c+0}' $o)
    c=$(timeout 300 $ABC -q "cec $B $o" 2>&1 | grep -oE 'Networks are (equivalent|NOT EQUIVALENT)[^.]*' | head -1)
    echo -e "$d\t$scr\t$n\t$lev\t${c:-unknown}" >> $OUT
  done
done
column -t -s$'\t' $OUT
