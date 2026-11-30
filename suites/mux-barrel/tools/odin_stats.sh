#!/usr/bin/env bash
# odin_stats.sh MOD : word-level cell counts (odin3 `stats`) after proc, after opt, and before lower (after hardmap).
# No abc, no VPR: runs outside heavy-run (milliseconds). Same pass order as the odin3-flow script (main 97221870).
# Env (required): ODIN3_BIN, ODIN3_TREE (for lib/vtr.o3lib), BARREL_RUNS.
set -uo pipefail
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${ODIN3_BIN:?ODIN3_BIN is not set}" "${ODIN3_TREE:?ODIN3_TREE is not set}" "${BARREL_RUNS:?BARREL_RUNS is not set}"
M=$1
O=$BARREL_RUNS/stats/$M; mkdir -p $O
$ODIN3_BIN --top $M -p "read_techlib $ODIN3_TREE/lib/vtr.o3lib; read_verilog --nolatches --vtr-compat $S/rtl/$M.v; proc; stats; fsm; opt; stats; flatten; tristate; opt -full; wreduce; hardmap; stats" > $O/stats.log 2>&1
echo "stats rc=$?" > $O/stats.summary
