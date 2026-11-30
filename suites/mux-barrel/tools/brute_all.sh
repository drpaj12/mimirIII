#!/usr/bin/env bash
# brute_all.sh: brute-force placement for every (arch, design, arm) with perms <= 50000, smallest first.
# One heavy-run call per case, JOBS parallel VPR route calls inside it.
# Env (required): BARREL_RUNS, VTR_ROOT, ODIN3_TREE (for tools/heavy-run).
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${BARREL_RUNS:?BARREL_RUNS is not set}" "${VTR_ROOT:?VTR_ROOT is not set}" "${ODIN3_TREE:?ODIN3_TREE is not set}"
export BARREL_RUNS VTR_ROOT
mkdir -p $BARREL_RUNS/logs; cd $BARREL_RUNS
JOBS=${JOBS:-6}
python3 - > logs/brute.queue <<'PY'
import glob, json
q = []
for g in glob.glob("*/*/vprx/*/grid.json"):
    p = g.split("/"); t, d, arm = p[0], p[1], p[3]
    n = json.load(open(g))["perms"]
    if n <= 50000:
        q.append((n, t, d, arm))
for n, t, d, arm in sorted(q):
    print(n, t, d, arm)
PY
: > logs/brute.log
while read n t d arm; do
  [ -s $t/$d/vprx/$arm/brute.json ] && continue
  s=$(date +%s)
  ODIN3_HEAVY_OK=1 $ODIN3_TREE/tools/heavy-run python3 $S/tools/vprx.py brute $t $d --arm $arm --jobs $JOBS 2>>logs/brute.err
  echo "$n $t $d $arm rc=$? $(( $(date +%s) - s ))s" >> logs/brute.log
done < logs/brute.queue
echo done >> logs/brute.log
