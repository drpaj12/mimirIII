#!/usr/bin/env bash
# vprx_all.sh: pack, grid, anneal for every (arch tag, design); one line per run in $BARREL_RUNS/logs/vprx.log.
# Env (required): BARREL_RUNS, VTR_ROOT.
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${BARREL_RUNS:?BARREL_RUNS is not set}" "${VTR_ROOT:?VTR_ROOT is not set}"
export BARREL_RUNS VTR_ROOT
mkdir -p $BARREL_RUNS/logs; cd $BARREL_RUNS
: > logs/vprx.log
for t in n10 frac; do for f in $S/rtl/*.v; do n=$(basename $f .v)
  python3 $S/tools/vprx.py pack $t $n > /dev/null 2>$t/$n/vprx-pack.err || { echo "FAIL pack $t $n" >> logs/vprx.log; continue; }
  for arm in dense full; do for s in grid anneal; do python3 $S/tools/vprx.py $s $t $n --arm $arm > /dev/null 2>$t/$n/vprx-$s-$arm.err || { echo "FAIL $s $arm $t $n" >> logs/vprx.log; break; }; done; done
done; done
