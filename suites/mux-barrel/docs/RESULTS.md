# mux-barrel results

Run of 2026-11-30 (Odin III `97221870`, VPR from VTR `3c9a4d23b2`; see `manifest.json`). Tables are in `../results/`.

## 1. Mapping: LUTs against the ideal

The ideal is 32 LUTs: 16 bits x 2 radix-4 stages, each a 4:1 mux in one 6-input LUT. Table
`../results/flow.tsv` (VTR flow defaults, auto grid, free IO).

| design (both functions) | n10 LUTs | BLEs n10 / frac | CLBs n10 / frac | CPD ns n10 / frac | LUT levels |
|---|---|---|---|---|---|
| ROTATE C4to1_PIPELINED | 32 (all 6-input) | 54 / 44 | 10 / 6 | 1.205 / 1.072 | 1 |
| ROTATE C4to1_NOT_PIPELINED | 32 (all 6-input) | 52 / 43 | 15 / 5 | 1.590 / 1.711 | 2 |
| ROTATE C16to1_NOT_PIPELINED | 160 | 180 / 165 | 21 / 17 | 2.166 / 2.015 | 3 |
| ROTATE C16to16_NOT_PIPELINED | 160 | 180 / 165 | 21 / 17 | 2.166 / 2.015 | 3 |
| SHIFTLEFT C4to1_PIPELINED | 32 (17 6-input) | 54 / 38 | 8 / 5 | 1.631 / 0.973 | 1 / 0 |
| SHIFTLEFT C4to1_NOT_PIPELINED | 32 (17 6-input) | 52 / 36 | 13 / 4 | 1.605 / 1.584 | 2 |
| SHIFTLEFT C16to1_NOT_PIPELINED | 76 | 96 / 74 | 16 / 9 | 2.653 / 2.316 | 3 |
| SHIFTLEFT C16to16_NOT_PIPELINED | 81 | 101 / 82 | 15 / 11 | 2.494 / 2.187 | 3 |

- The C4to1 forms map to exactly the ideal 32 LUTs. For SHIFTLEFT the zero fill makes 15 of them
  smaller than 6 inputs.
- The C16 forms do not reach the ideal. Each 16:1 case becomes a one-hot `$pmux` with 15 `$eq`
  select decoders (`../results/cells.tsv`). ABC does not recover the shared radix-4 structure: ROTATE
  needs 160 LUTs (5x the ideal) and 3 LUT levels. C16to1 and C16to16 give the same counts and CPD
  for ROTATE.
- On n10, a BLE is one LUT plus its FF and the FF is fed only from its LUT. The 20 input FFs
  (`din`, `sh`) therefore each need a wire-LUT BLE: 32 + 20 + 2 (`s1`) = 54 BLEs for the
  pipelined form. The frac architecture packs those FFs beside the LUTs (44 or fewer fles).

## 2. Packing: clusters against the ideal

The ideal is ceil(BLEs / 10). Table `../results/vprx.tsv`.

| arch | design | BLEs | default | dense | full | ideal |
|---|---|---|---|---|---|---|
| n10 | ROTATE C4to1_PIPELINED | 54 | 12 | 8 | 6 | 6 |
| n10 | SHIFTLEFT C4to1_PIPELINED | 54 | 8 | 8 | 6 | 6 |
| n10 | ROTATE C4to1_NOT_PIPELINED | 52 | 16 | 6 | 6 | 6 |
| n10 | SHIFTLEFT C4to1_NOT_PIPELINED | 52 | 13 | 6 | 6 | 6 |
| n10 | ROTATE C16 (both) | 180 | 23 | 20 | 18 | 18 |
| n10 | SHIFTLEFT C16to1 | 96 | 12 | 11 | 10 | 10 |
| n10 | SHIFTLEFT C16to16 | 101 | 15 | 12 | 11 | 11 |
| frac | ROTATE C4to1_PIPELINED | 43-44 | 6 | 5 | 5 | 5 |
| frac | SHIFTLEFT C4to1_PIPELINED | 36-38 | 5 | 5 | 4 | 4 |
| frac | others | | | | = ideal | |

- The full arm reaches the ideal in every case. The VTR default is up to 2.7x the ideal (n10
  ROTATE C4to1_NOT_PIPELINED: 16 against 6).
- The "1 cluster per 2 bits = 8 clusters" estimate is what the dense arm gives for the pipelined
  form. With a target external pin use of 100 % (full arm) the packer fills the clusters, and the
  count is 6.

## 3. Placement: VPR annealer against brute force

All assignments of clusters to clb sites were routed (cases with at most 8 clusters, 8! = 40,320).
IOs locked, same packing and channel width W for all. Table `../results/brute.tsv`. Gap = annealer
best of 5 seeds against the brute-force best CPD.

| arch | design | arm | clusters | placements (routed) | W | best | median | worst | annealer | gap | share faster than annealer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| n10 | ROTATE C4to1_P | dense | 8 | 40,320 (40,319) | 26 | 0.944 | 1.073 | 2.618 | 1.017 | 7.8 % | 29.9 % |
| n10 | ROTATE C4to1_P | full | 6 | 720 (708) | 30 | 0.973 | 1.093 | 2.065 | 0.997 | 2.4 % | 13.3 % |
| n10 | SHIFTLEFT C4to1_P | dense | 8 | 40,320 | 26 | 0.922 | 1.092 | 2.552 | 0.996 | 8.0 % | 2.1 % |
| n10 | SHIFTLEFT C4to1_P | full | 6 | 720 | 30 | 0.973 | 1.056 | 2.282 | 0.975 | 0.2 % | 3.1 % |
| n10 | ROTATE C4to1_NP | dense | 6 | 720 | 30 | 1.470 | 1.645 | 2.174 | 1.471 | 0.1 % | 1.4 % |
| n10 | ROTATE C4to1_NP | full | 6 | 720 | 30 | 1.564 | 1.687 | 2.262 | 1.608 | 2.8 % | 5.0 % |
| n10 | SHIFTLEFT C4to1_NP | dense | 6 | 720 | 30 | 1.469 | 1.551 | 2.447 | 1.472 | 0.2 % | 9.3 % |
| n10 | SHIFTLEFT C4to1_NP | full | 6 | 720 | 32 | 1.542 | 1.660 | 2.225 | 1.747 | 13.3 % | 91.9 % |
| frac | ROTATE C4to1_P | dense | 5 | 720 | 42 | 0.913 | 1.013 | 2.141 | 0.935 | 2.4 % | 4.9 % |
| frac | ROTATE C4to1_P | full | 5 | 720 | 42 | 0.879 | 0.972 | 2.090 | 0.934 | 6.3 % | 4.0 % |
| frac | SHIFTLEFT C4to1_P | dense | 5 | 720 | 42 | 0.900 | 1.010 | 2.411 | 1.207 | 34.1 % | 86.3 % |
| frac | SHIFTLEFT C4to1_P | full | 4 | 24 | 48 | 0.870 | 0.895 | 1.242 | 0.896 | 3.0 % | 54.2 % |
| frac | ROTATE C4to1_NP | dense/full | 5 | 720 | 46 | 1.484 | 1.602 | 1.813 | 1.558 | 5.0 % | 11.1 % |
| frac | SHIFTLEFT C4to1_NP | dense/full | 4 | 24 | 50 | 1.411 | 1.499 | 1.599 | 1.520 | 7.8 % | 54.2 % |
| frac | SHIFTLEFT C16to1 | dense | 8 | 40,320 | 48 | 1.886 | 2.134 | 2.577 | 2.002 | 6.2 % | 2.8 % |
| frac | SHIFTLEFT C16to1 | full | 8 | 40,320 | 48 | 1.932 | 2.190 | 3.370 | 2.089 | 8.1 % | 9.6 % |
| frac | SHIFTLEFT C16to16 | dense/full | 8 | 40,320 | 48 | 1.954 | 2.209 | 2.783 | 2.127 | 8.8 % | 10.9 % |

CPD in ns. "dense/full" = both arms gave the same packing.

- The annealer is within 3 % of the best placement in 7 of 20 cases and within 9 % in 18 of 20.
- Two cases show a clear annealer miss. In frac SHIFTLEFT C4to1_P dense, all 5 seeds land on
  1.207 ns, 34 % slower than the best, and 86 % of all placements are faster. In n10 SHIFTLEFT
  C4to1_NP full, all 5 seeds land on 1.747 ns, and 92 % of all placements are faster.
- For the pipelined form on n10, the best 8-cluster placement (dense) is faster than the best
  6-cluster placement (full): ROTATE 0.944 against 0.973 ns, SHIFTLEFT 0.922 against 0.973 ns. The
  two arms run at different W (26 against 30, each 1.3 x its own W_min), so this is not a pure
  packing effect.
- Some placements do not route at W: 1 of 40,320 (n10 ROTATE C4to1_P dense) and 12 of 720 (n10
  ROTATE C4to1_P full). They are left out of best, median and worst.
- Not brute-forced (more than 50,000 placements): all n10 C16 cases (10 to 18 clusters) and the
  frac ROTATE C16 cases (17 clusters). Annealer results for these are in `$BARREL_RUNS/*/*/vprx/*/anneal.json`.

## 4. Provenance

Table `../results/prov_luts.tsv`. The per-cluster role tables are in `../results/prov/<arch>/`.

| design | LUTs | HDL statements with LUTs | LUTs per statement |
|---|---|---|---|
| ROTATE C4to1 (both) | 32 | 32 | 1 each (S1 = 16, S2 = 16) |
| SHIFTLEFT C4to1 (both) | 32 | 29 | 28 x 1, plus 4 on the output register |
| ROTATE C16to1 | 160 | 6 | 5 x 2, 1 x 150 |
| SHIFTLEFT C16to1 | 76 | 3 | 2 x 1, 1 x 74 |
| C16to16 (both) | 160 / 81 | 1 | all |

- C4to1 gives exact one-LUT-per-case attribution. For SHIFTLEFT, the zero fill of the top bits
  becomes a synchronous reset on the output register (`$sdff`). After lowering, 4 LUTs carry the
  output register's line instead of their stage case line. In the pipelined form, one stage-1 LUT
  carries the middle register's line (R2).
- C16to1 does not attribute per bit. The 16 cases share the 15 `$eq` decoders on `s0`, and the
  shared logic is credited to one case line (150 of 160 LUTs on one statement).
