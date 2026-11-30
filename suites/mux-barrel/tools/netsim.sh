#!/usr/bin/env bash
# netsim.sh ARCHTAG MOD : read the mapped BLIF of the flow (the netlist VPR packs) back with Odin III,
# write structural Verilog and run the exhaustive RTL testbench on it (iverilog 2005).
# Env (required): ODIN3_BIN, BARREL_RUNS. Output: $BARREL_RUNS/netlist/ARCHTAG/.
set -uo pipefail
S=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
: "${ODIN3_BIN:?ODIN3_BIN is not set}" "${BARREL_RUNS:?BARREL_RUNS is not set}"
T=$1; M=$2
B=$BARREL_RUNS/$T/$M/flow/odin3/$M.blif; O=$BARREL_RUNS/netlist/$T; mkdir -p $O
$ODIN3_BIN -p "read_blif $B; write_verilog $O/$M.v" > $O/$M.odin.log 2>&1 || { echo "FAIL write $T $M"; exit 1; }
iverilog -g2005 -o $O/$M.vvp $O/$M.v $S/tb/tb_$M.v > $O/$M.iv.log 2>&1 || { echo "FAIL compile $T $M"; exit 1; }
echo "$T $(vvp -n $O/$M.vvp | grep -E '^(PASS|FAIL)')"
