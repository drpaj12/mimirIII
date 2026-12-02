"""Import the slack wall and critical ball characteristics of an odin3-flow run.

`odin3-flow --walls` writes `<run>/walls/walls.json` (and a short `walls` key in `summary.json`).
This module turns that file into rows of the `records` table. No schema change: the metrics are
registered in `mimir/data/metrics.toml` under the `walls.` prefix and documented in
`docs/walls.md`. Two arms keep the run types apart:

* `ARM_RUN`: the wall of the first run (seed 1), one value per metric, bin empty.
* `ARM_SEEDS`: the statistics over N seeds. A spread metric has three records, bin `median`,
  `min` and `max`; a ball or cruciality metric has one record, bin empty. The seed column is -1.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from mimir.importers.common import Ctx
from mimir.store import Store

MEASURER = "import-walls"
VERSION = "1"
ARM_RUN = "walls-run"
ARM_SEEDS = "walls-seeds"
LEVEL = "routed"
CLASS_ORDER = ("short", "medium", "tall")
WIDTH_MODES = ("single run", "fixed", "search")
SPREAD_BINS = ("median", "min", "max")

# Part of the run record -> metrics (key suffix after `walls.`, field in that part).
RUN_FIELDS: dict[str, tuple[tuple[str, str], ...]] = {
    "wall": (("cpd_ns", "cpd_ns"), ("endpoints", "endpoints"), ("h1", "h1"), ("h2", "h2"),
             ("h5", "h5"), ("h10", "h10"), ("share5", "share5"), ("pw5", "pw5"),
             ("pw10", "pw10"), ("d10_pct", "d10_pct")),
    "provenance": (("words2", "words2"), ("words5", "words5"),
                   ("bits_per_word5", "bits_per_word5"), ("max_bits5", "max_bits5"),
                   ("bit_symmetric5", "bit_symmetric5"), ("mapped5", "mapped5"),
                   ("cell_words5", "cell_words5")),
    "ties": (("trunk2", "trunk2"), ("trunk5", "trunk5"), ("break2", "break2"),
             ("break5", "break5"), ("break_ratio5", "break_ratio5"), ("nolut2", "nolut2"),
             ("nolut5", "nolut5")),
    "headroom": (("removal_gain_pct", "removal_gain_pct"),),
}
# Metrics with a median, min and max over the seeds, from `seeds.wall`.
SPREAD_FIELDS: tuple[str, ...] = (
    "cpd_ns", "h1", "h2", "h5", "h10", "d10_pct", "break2", "break5", "words2", "words5",
    "bits_per_word5", "max_bits5", "trunk5")
# `seeds.wall_ball` spreads; its value is the metric key.
BALL_SPREADS: tuple[tuple[str, str], ...] = (
    ("wall_luts_in_ball5", "wall_luts_in_ball5"), ("ball_luts_on_wall5", "ball_luts_on_wall5"),
    ("wall_paths_in_ball5", "wall_paths_in_ball5"), ("wall_balls5", "wall_balls5"))
BALL_FIELDS: tuple[tuple[str, str], ...] = (
    ("balls_count", "count"), ("ball_main_luts", "main_luts"),
    ("ball_main_share", "main_share_of_design"), ("ball_luts", "ball_luts"), ("hot_luts", "hot"))
CRUC_FIELDS: tuple[tuple[str, str], ...] = (
    ("cruciality_defined", "defined"), ("cruciality_ever_nc", "ever_near_critical"),
    ("cruciality_spearman_rho_n", "spearman_vs_rho_n"),
    ("cruciality_spearman_rho_c", "spearman_vs_rho_c"))

Row = tuple[str, str, str, float]  # (metric key, arm, bin, value)


def _num(v: object) -> float | None:
    """A number as a float; None for anything else (a missing value is never a 0)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _part(rec: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    val = rec.get(key)
    return val if isinstance(val, Mapping) else {}


def class_row(arm: str, name: object) -> list[Row]:
    """The wall class as an ordinal (short 0, medium 1, tall 2) with the name in the bin."""
    if isinstance(name, str) and name in CLASS_ORDER:
        return [("walls.class", arm, name, float(CLASS_ORDER.index(name)))]
    return []


def run_rows(rec: Mapping[str, Any]) -> list[Row]:
    """Rows of the first run's wall (top-level parts of the record)."""
    out: list[Row] = []
    for part, fields_ in RUN_FIELDS.items():
        src = _part(rec, part)
        for key, field in fields_:
            if (v := _num(src.get(field))) is not None:
                out.append((f"walls.{key}", ARM_RUN, "", v))
    out += class_row(ARM_RUN, _part(rec, "wall").get("class"))
    out += flag_rows(rec)
    mode = _part(rec, "channel_width").get("mode")
    if isinstance(mode, str) and mode in WIDTH_MODES:
        out.append(("walls.channel_width_mode", ARM_RUN, mode, float(WIDTH_MODES.index(mode))))
    return out


def flag_rows(rec: Mapping[str, Any]) -> list[Row]:
    """The run flags (1 true, 0 false); an absent or non-boolean flag gives no row."""
    report = _part(rec, "report")
    flags = (("report_truncated", report.get("truncated")),
             ("multi_clock", report.get("multi_clock")), ("name_map", rec.get("name_map")))
    return [(f"walls.{key}", ARM_RUN, "", float(v)) for key, v in flags if isinstance(v, bool)]


def seed_count_rows(rec: Mapping[str, Any]) -> list[Row]:
    """Seeds asked for, routed and failed. Written whenever the record has them, with or without
    a `seeds` block (a run with fewer than 2 routed seeds has none)."""
    failed = rec.get("failed_seeds")
    counts = (("seeds_requested", rec.get("seeds_requested")),
              ("seeds_routed", rec.get("seeds_routed")),
              ("seeds_failed", len(failed) if isinstance(failed, list) else None))
    return [(f"walls.{key}", ARM_SEEDS, "", v) for key, num in counts
            if (v := _num(num)) is not None]


def _spread_rows(key: str, spread: object) -> list[Row]:
    if not isinstance(spread, Mapping):
        return []
    return [(f"walls.{key}", ARM_SEEDS, b, v) for b in SPREAD_BINS
            if (v := _num(spread.get(b))) is not None]


def _detail_rows(src: Mapping[str, Any], fields_: tuple[tuple[str, str], ...]) -> list[Row]:
    return [(f"walls.{key}", ARM_SEEDS, "", v) for key, field in fields_
            if (v := _num(src.get(field))) is not None]


def seeds_rows(rec: Mapping[str, Any]) -> list[Row]:
    """Rows of the statistics over N seeds. Reads `seeds` of walls.json; also accepts the short
    `seeds` block of summary.json (h5, d10_pct and break5 spreads, the class, a ball count)."""
    out = seed_count_rows(rec)
    seeds = _part(rec, "seeds")
    if not seeds:
        return out
    wall = _part(seeds, "wall") or seeds
    for key in SPREAD_FIELDS:
        out += _spread_rows(key, wall.get(key))
    out += class_row(ARM_SEEDS, wall.get("class"))
    scalars = (("seeds_runs", seeds.get("runs")),
               ("worst_word_share", _part(wall, "worst_word").get("share")))
    for key, num in scalars:
        if (v := _num(num)) is not None:
            out.append((f"walls.{key}", ARM_SEEDS, "", v))
    balls = seeds.get("balls")
    if isinstance(balls, Mapping):
        out += _detail_rows(balls, BALL_FIELDS)
    elif (v := _num(balls)) is not None:
        out.append(("walls.balls_count", ARM_SEEDS, "", v))
    tie = _part(seeds, "wall_ball")
    for key, field in BALL_SPREADS:
        out += _spread_rows(key, tie.get(field))
    core = _part(tie, "core5")
    if (v := _num(core.get("luts"))) is not None:
        out.append(("walls.core5_luts", ARM_SEEDS, "", v))
    out += _detail_rows(_part(seeds, "cruciality"), CRUC_FIELDS)
    return out


def rows_of(rec: Mapping[str, Any]) -> list[Row]:
    """All rows of a walls record (walls.json, or the `walls` key of summary.json)."""
    return run_rows(rec) + seeds_rows(rec)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Loaded:
    record: dict[str, Any]
    sha256: str
    kind: str  # "walls.json", "pass1/walls/walls.json" or "summary.json"


def load_run_dir(run_dir: Path) -> Loaded:
    """The record of a run directory: `walls/walls.json`, else `pass1/walls/walls.json` (a
    `--two-pass` run keeps its seeds in pass 1), else the `walls` key of `summary.json`.
    ValueError when none exists or the file is not a walls record."""
    full = run_dir / "walls" / "walls.json"
    pass1 = run_dir / "pass1" / "walls" / "walls.json"
    summary = run_dir / "summary.json"
    if full.is_file() or pass1.is_file():
        data = (full if full.is_file() else pass1).read_bytes()
        rec = json.loads(data)
        kind = "walls.json" if full.is_file() else "pass1/walls/walls.json"
    elif summary.is_file():
        data = summary.read_bytes()
        whole = json.loads(data)
        rec = whole.get("walls") if isinstance(whole, dict) else None
        kind = "summary.json"
    else:
        raise ValueError("no walls/walls.json and no summary.json in the run directory")
    if not isinstance(rec, dict) or not isinstance(rec.get("wall"), dict):
        raise ValueError(f"{kind}: no walls record (the run had no --walls?)")
    return Loaded(rec, sha256_bytes(data), kind)


def import_run_dir(store: Store, run_dir: Path, design: str, source: str,
                   arch: str = "", tool_commit: str = "") -> tuple[int, str]:
    """Read the walls of one odin3-flow run directory into `store`; return the rows written and
    the name of the file read.

    A re-import of the same (source, design, arch) replaces its walls rows."""
    loaded = load_run_dir(run_dir)
    rows = rows_of(loaded.record)
    if not rows:
        raise ValueError(f"{loaded.kind}: no wall values found")
    ctx = Ctx(design=design, source=source, origin=f"walls:{loaded.kind}:{loaded.sha256[:16]}",
              measurer=MEASURER, measurer_version=VERSION, input_sha256=loaded.sha256,
              tool_commit=tool_commit, arch=arch)
    records = [replace(ctx, arm=arm, seed=1 if arm == ARM_RUN else -1).rec(m, LEVEL, v, b)
               for m, arm, b, v in rows]
    store.replace_measured(records)
    return len(records), loaded.kind

