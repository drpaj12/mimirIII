#!/usr/bin/env bash
# flow.sh MOD ARCHTAG : odin3-flow (Odin III main 97221870, build rel-b972) + VPR on rtl/MOD.v,
# full provenance (--timing-attr implies --prov; --prov-cut gives each LUT the record of the gates its function covers), VPR results kept. Out: $BARREL_RUNS/ARCHTAG/MOD/flow.
# Env: SRCDIR (default <suite>/rtl) and RUNS (default $BARREL_RUNS) let the variant experiments reuse this script.
# ARCHTAG: n10 = k6_N10_40nm.xml, frac = k6_frac_N10_frac_chain_mem32K_40nm.xml.
# Env (required): ODIN3_BIN (odin3 binary), ODIN3_TREE (Odin III checkout with tools/flow),
# VTR_ROOT (VTR checkout), BARREL_RUNS (run root).
set -uo pipefail
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${ODIN3_BIN:?ODIN3_BIN is not set}" "${ODIN3_TREE:?ODIN3_TREE is not set}" "${VTR_ROOT:?VTR_ROOT is not set}" "${BARREL_RUNS:?BARREL_RUNS is not set}"
export VTR_ROOT
M=$1; T=$2
case $T in
  n10) A=$VTR_ROOT/vtr_flow/arch/timing/k6_N10_40nm.xml ;;
  frac) A=$VTR_ROOT/vtr_flow/arch/timing/k6_frac_N10_frac_chain_mem32K_40nm.xml ;;
  *) echo "bad arch tag $T"; exit 2 ;;
esac
O=${RUNS:-$BARREL_RUNS}/$T/$M; rm -rf $O/flow; mkdir -p $O; cd $O
echo ${SRCDIR:-$S/rtl}/$M.v > odin.f
/usr/bin/time -f "maxrss_kb=%M wall=%e" -o flow.time timeout ${TLIM:-600} \
  $ODIN3_TREE/tools/flow/odin3-flow --top $M --odin3 $ODIN3_BIN --arch $A \
  -f $O/odin.f --prov-cut --timing-attr --keep-results --out $O/flow > flow.log 2>&1
echo "flow rc=$? $(tail -1 flow.time)" > summary.txt
