#!/usr/bin/env bash
# samew.sh: n10 pipelined C4to1, 8-cluster (dense) and 6-cluster (full) brute force at the SAME channel
# width: full at W=26 (dense's W) and dense at W=30 (full's W). Outputs <arm>/W<w>/brute.json.
# Env (required): BARREL_RUNS, VTR_ROOT, ODIN3_TREE (for tools/heavy-run).
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${BARREL_RUNS:?BARREL_RUNS is not set}" "${VTR_ROOT:?VTR_ROOT is not set}" "${ODIN3_TREE:?ODIN3_TREE is not set}"
export BARREL_RUNS VTR_ROOT
mkdir -p $BARREL_RUNS/logs; cd $BARREL_RUNS
for f in ROTATE SHIFTLEFT; do
  d=BARREL_${f}_16_N10_K6_C4to1_PIPELINED
  for aw in "full 26" "dense 30"; do set -- $aw
    s=$(date +%s)
    ODIN3_HEAVY_OK=1 $ODIN3_TREE/tools/heavy-run python3 $S/tools/vprx.py brute n10 $d --arm $1 --W $2 --jobs ${JOBS:-8} 2>>logs/samew.err
    echo "n10 $d $1 W=$2 rc=$? $(( $(date +%s) - s ))s" >> logs/samew.log
  done
done
echo done >> logs/samew.log
