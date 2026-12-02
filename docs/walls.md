# Slack walls and critical balls

Two circuit characteristics, collected like the LUT count or the critical path delay, so that a benchmark
set can be sorted and compared by them. The measure is made by `odin3-flow --walls` (Odin III, file
`docs/user/slack-walls.md` there, which holds the formulas). Mimir imports the result; it does not
re-derive it. This page holds no result for any design.

* The **slack wall** answers: how many paths must get faster before the design can run faster? It counts the
  timing endpoints that are almost as slow as the slowest one and says how much logic their paths share.
* A **critical ball** is a group of connected LUTs that is near-critical again and again over several runs of
  the same netlist (several VPR seeds). It says how the wall is tied together: many independent bit paths,
  or one trunk with one fix point.

## How it is measured and stored

    odin3-flow design.v --top top --walls --out run                     # one run
    odin3-flow design.v --top top --walls --walls-seeds 20 --out run    # seeds 1 to 20
    mimir import-walls mimir.db run --design NAME [--source S] [--arch A] [--tool-commit C]

`mimir import-walls` reads `run/walls/walls.json`; when that file is missing it reads `run/pass1/walls/walls.json` (a `--two-pass` run keeps its seeds there) and prints which file it used; failing both it reads the `walls` key of
`run/summary.json`, which holds a shorter record (fewer seed statistics). It writes rows of the `records` table
(no schema change) under metrics `walls.*`, registered in `mimir/data/metrics.toml` with unit, `run_type` and
citations. Level is `routed`. Importing the same (source, design, arch) again replaces its walls rows.

Two arms keep the run types apart:

| arm | seed column | what it holds | bin |
|---|---|---|---|
| `walls-run` | 1 | the wall of the first run (a single placement and route) | empty (`walls.class`: the class name) |
| `walls-seeds` | -1 | statistics over the N seeds that routed | `median`, `min`, `max` for a spread metric; empty for a count or a share |

A metric whose `run_type` in the registry is "one run" exists only in `walls-run`; "N seeds" only in
`walls-seeds`; "one run or N seeds" in both (in `walls-seeds` with the three bins). A value that the measure
could not compute (null in the file) gives no record, never a 0.

## The characteristics

Heights and shape (Bai et al., `bai2002uncertainty`, give the picture of a wall in the slack histogram; the
endpoint count at fixed percentages is Odin III's definition). Slack is as in VPR placement
(`marquardt2000tvplace`).

| key | meaning | unit | run type |
|---|---|---|---|
| `walls.h1`, `h2`, `h5`, `h10` | wall height h(x): endpoints within x percent of CPD of the worst slack | endpoints | one run or N seeds |
| `walls.endpoints`, `share5` | endpoints in the report, and h(5) divided by them | endpoints, fraction | one run |
| `walls.pw5`, `pw10` | paths instead of endpoints | paths | one run |
| `walls.d10_pct` | shape: relative slack of the 10th worst endpoint, at most 10 | percent of CPD | one run or N seeds |
| `walls.class` | from h(5): short 0 (3 or fewer), medium 1 (4 to 9), tall 2 (10 or more); name in the bin | class | one run or N seeds |
| `walls.cpd_ns` | critical path delay of the routed run | ns | one run or N seeds |

The class of one run is a flag. With N seeds the class is that of the median wall, which is the better
statement.

HDL words (which source statements the wall comes from): `walls.words2`, `words5`, `bits_per_word5`
(wall endpoints per word), `max_bits5`, `bit_symmetric5` (share of wall endpoints whose word has at least two
endpoints in the wall), `mapped5` (how much of the wall the name map knows), `cell_words5`, and over seeds
`worst_word_share`.

Trunk and break (Odin III's definitions): `walls.trunk2`, `trunk5` (largest share of the wall paths through
one LUT), `break2`, `break5` (fewest LUTs whose removal cuts every wall path, exact by maximum flow),
`break_ratio5` (near 1: each endpoint needs its own fix; near 0: one trunk serves all), `nolut2`, `nolut5`
(wall paths with no LUT, which the break size cannot cut).

Removal gain: `walls.removal_gain_pct`, how much CPD falls if the worst path alone is fixed. 0 means fixing
that path gains nothing.

Run flags, all in `walls-run`, 1 true and 0 false, absent when the file does not say:
`walls.report_truncated` (the setup report was cut, so a count may be a lower bound),
`walls.multi_clock` (more than one clock; the wall is over all domains together) and `walls.name_map`
(the run had a name map; when 0 every endpoint is its own word, so `words2`, `words5`, `bits_per_word5`,
`max_bits5`, `bit_symmetric5`, `cell_words5` and `worst_word_share` mean little). `walls.mapped5` is null
without a name map and then has no record. `walls.channel_width_mode` is `single run` 0, `fixed` 1 or
`search` 2 (the name in the bin); the per-seed widths are not stored.

Not stored: the per-word list (`word_freq5`, `top_words5`) and the class runs; only the worst word share is kept.

### Over N seeds (10 or more for the parts below)

The randomness is the VPR seed. The criticality of a LUT in one run follows VPR's own criticality
(`marquardt2000tvplace`: slack over critical path delay). A LUT is near-critical at 0.80 or more. The
**criticality index** rho_N of a LUT is the share of runs in which it is near-critical (with a Beta prior), after
the criticality index of PERT networks (`vanslyke1963pert`, `dodin1985criticality`); the same idea for timing
graphs is in `visweswariah2004ssta`.

| key | meaning | unit |
|---|---|---|
| `walls.seeds_requested`, `seeds_routed`, `seeds_failed`, `seeds_runs` | seeds asked for, seeds that routed, seeds that did not (length of `failed_seeds`), seeds in the statistics (seeds used); the first three are stored even when fewer than 2 seeds routed and there is no statistics block | runs |
| `walls.balls_count` | critical balls: connected LUTs with rho_N at least 0.20 | balls |
| `walls.ball_main_luts`, `ball_main_share`, `ball_luts` | largest ball (LUTs, share of the design), LUTs in all balls | LUTs, fraction |
| `walls.hot_luts` | LUTs whose rho_N interval lies above 0.5 | LUTs |
| `walls.wall_luts_in_ball5`, `ball_luts_on_wall5`, `wall_paths_in_ball5`, `wall_balls5` | how the 5 percent wall lies on the balls (per run, then median, min, max) | fraction, balls |
| `walls.core5_luts` | LUTs on a 5 percent wall path in at least 30 percent of the runs | LUTs |
| `walls.cruciality_defined`, `cruciality_ever_nc` | LUTs with a cruciality index, and those that were also near-critical once | LUTs |
| `walls.cruciality_spearman_rho_n`, `_rho_c` | rank correlation of the cruciality index with rho_N and rho_C | correlation |

The cruciality index of a LUT is the correlation over the runs between the delay of the longest path through it
and CPD. The walls record holds it per LUT only in `luts.tsv`; Mimir stores the per-design summary above, not the
per-LUT table. The idea is Williams' (`williams1992criticality`); who first gave the correlation form is not
verified (see the `checked` note), so the definition is Odin III's.

## How many seeds

* One run gives a flag: the class and the order of designs by wall, not the exact count.
* Use the median of 5 runs for a height or a break size, and 10 runs to be confident of the class.
* Balls and `hot_luts`: 10 runs. The size of the largest ball and the cruciality values: 20 runs.
* Below 10 runs the tool writes no ball, rho or cruciality; those keys are then absent, not 0.
* A seed that does not route is left out; compare `seeds_requested` with `seeds_routed`, or read `seeds_failed`.

## Limits

One clock domain is assumed (a multi-clock design has `walls.multi_clock` 1; its wall is over all domains
together). The words are source statements, so several registers on one line count as one word. The ball
threshold (rho_N at least 0.20) and the 0.80 near-critical level are choices; the ball count depends on them.
A slack wall as a measured per-design characteristic, the critical ball, the trunk and the break size are
Odin III's own terms. A search found no earlier use of "critical ball" or of "slack wall" as a measured
characteristic; a search is not proof of absence.

## Citations

All in `citations.toml` and `docs/CITATIONS.md` with the record each was checked against:
`bai2002uncertainty`, `visweswariah2004ssta`, `vanslyke1963pert`, `dodin1985criticality`,
`williams1992criticality`, `marquardt2000tvplace`, `vtr-doc-vpr-cli`, `adams1988shifting` (fixing the bottleneck
moves it, the same shape as a wall moving), `chatterjee2014superconcentration`, `chatterjee2008chaos`,
`ahlberg2023chaos` (many near-optimal paths that barely overlap), `goldratt1997critical` (analogy only).
Full texts were mostly not read; each `checked` note says what was.
