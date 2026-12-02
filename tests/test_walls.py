"""The walls importer: a hand-made walls record (invented numbers, no study data)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from mimir import walls
from mimir.cli import main
from mimir.registry import load_registry
from mimir.store import Store
from tests.helpers import tmpdir


def spread(a: float, b: float, c: float) -> dict[str, float]:
    return {"median": a, "min": b, "max": c}


def record(seeds: bool = True) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "label": "single run", "name_map": True,
        "wall": {"cpd_ns": 4.0, "endpoints": 20, "h1": 1, "h2": 2, "h5": 6, "h10": 9,
                 "share5": 0.3, "d10_pct": 7.5, "class": "medium", "pw5": 7, "pw10": 11},
        "provenance": {"words2": 1, "words5": 2, "bits_per_word5": 3.0, "max_bits5": 4,
                       "bit_symmetric5": 0.5, "mapped5": 1.0, "cell_words5": 3,
                       "worst_word": "w", "worst_word_label": "w", "top_words5": []},
        "ties": {"trunk2": 1.0, "trunk5": 0.5, "break2": 1, "break5": 2, "break_ratio5": 0.25,
                 "nolut2": 0, "nolut5": 1},
        "headroom": {"gain2": {"E": 2, "W": 1, "B": 1}, "removal_gain_pct": 0.0},
        "report": {"paths": 30, "truncated": False, "saturated_at": [], "clocks": 1,
                   "multi_clock": False},
        "channel_width": {"mode": "single run", "per_seed": [10]},
    }
    if seeds:
        rec["seeds_requested"] = 12
        rec["seeds_routed"] = 11
        rec["failed_seeds"] = [{"seed": 12, "W": 8, "reason": "unroutable"}]
        rec["seeds"] = {
            "runs": 11,
            "wall": {"runs": 11, "h5": spread(5, 2, 9), "h1": spread(1, 1, 2),
                     "d10_pct": spread(6.0, 3.0, 10.0), "break5": spread(2, 1, 3),
                     "cpd_ns": spread(4.0, 3.9, 4.2), "words5": {"median": None},
                     "class": "medium", "worst_word": {"word": "w", "share": 0.6}},
            "balls": {"count": 2, "main_luts": 5, "main_share_of_design": 0.25,
                      "ball_luts": 7, "hot": 3, "sizes": [5, 2]},
            "wall_ball": {"wall_luts_in_ball5": spread(0.5, 0.25, 0.75),
                          "wall_balls5": spread(1, 1, 2),
                          "ball_luts_on_wall5": spread(0.5, 0.4, 0.6),
                          "wall_paths_in_ball5": spread(1.0, 0.8, 1.0),
                          "core5": {"luts": 4, "in_ball": 3}},
            "cruciality": {"defined": 10, "ever_near_critical": 8, "spearman_vs_rho_n": 0.5,
                           "spearman_vs_rho_c": 0.25},
            "notes": [],
        }
    return rec


def run_dir(rec: dict[str, Any], where: str = "walls") -> Path:
    d = Path(tmpdir())
    if where == "walls":
        (d / "walls").mkdir()
        (d / "walls" / "walls.json").write_text(json.dumps(rec), encoding="utf-8")
    else:
        (d / "summary.json").write_text(json.dumps({"walls": rec}), encoding="utf-8")
    return d


class Rows(unittest.TestCase):
    def test_single_run(self) -> None:
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(record(seeds=False))}
        self.assertEqual(got[("walls.h5", "walls-run", "")], 6.0)
        self.assertEqual(got[("walls.class", "walls-run", "medium")], 1.0)
        self.assertEqual(got[("walls.removal_gain_pct", "walls-run", "")], 0.0)
        self.assertEqual(got[("walls.report_truncated", "walls-run", "")], 0.0)
        self.assertFalse([k for k in got if k[1] == "walls-seeds"])

    def test_seeds(self) -> None:
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(record())}
        self.assertEqual(got[("walls.h5", "walls-seeds", "median")], 5.0)
        self.assertEqual(got[("walls.h5", "walls-seeds", "max")], 9.0)
        self.assertEqual(got[("walls.seeds_routed", "walls-seeds", "")], 11.0)
        self.assertEqual(got[("walls.seeds_requested", "walls-seeds", "")], 12.0)
        self.assertEqual(got[("walls.balls_count", "walls-seeds", "")], 2.0)
        self.assertEqual(got[("walls.wall_balls5", "walls-seeds", "max")], 2.0)
        self.assertEqual(got[("walls.core5_luts", "walls-seeds", "")], 4.0)
        self.assertEqual(got[("walls.cruciality_ever_nc", "walls-seeds", "")], 8.0)
        self.assertEqual(got[("walls.cruciality_spearman_rho_c", "walls-seeds", "")], 0.25)
        self.assertNotIn(("walls.words5", "walls-seeds", "median"), got)  # None is no value

    def test_summary_block(self) -> None:
        rec = record(seeds=False)
        rec["seeds"] = {"runs": 5, "class": "tall", "h5": spread(12, 10, 14), "balls": 3,
                        "d10_pct": spread(2.0, 1.0, 3.0), "break5": spread(2, 2, 3), "notes": []}
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(rec)}
        self.assertEqual(got[("walls.h5", "walls-seeds", "min")], 10.0)
        self.assertEqual(got[("walls.class", "walls-seeds", "tall")], 2.0)
        self.assertEqual(got[("walls.balls_count", "walls-seeds", "")], 3.0)
        self.assertEqual(got[("walls.seeds_runs", "walls-seeds", "")], 5.0)


class Flags(unittest.TestCase):
    def test_flags_and_width_mode(self) -> None:
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(record(seeds=False))}
        self.assertEqual(got[("walls.multi_clock", "walls-run", "")], 0.0)
        self.assertEqual(got[("walls.name_map", "walls-run", "")], 1.0)
        self.assertEqual(got[("walls.channel_width_mode", "walls-run", "single run")], 0.0)

    def test_multi_clock_no_name_map_fixed_width(self) -> None:
        rec = record(seeds=False)
        rec["report"]["multi_clock"] = True
        rec["report"]["truncated"] = True
        rec["name_map"] = False
        rec["provenance"]["mapped5"] = None
        rec["channel_width"] = {"mode": "fixed", "per_seed": [10, 12]}
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(rec)}
        self.assertEqual(got[("walls.multi_clock", "walls-run", "")], 1.0)
        self.assertEqual(got[("walls.name_map", "walls-run", "")], 0.0)
        self.assertEqual(got[("walls.report_truncated", "walls-run", "")], 1.0)
        self.assertEqual(got[("walls.channel_width_mode", "walls-run", "fixed")], 1.0)
        self.assertNotIn(("walls.mapped5", "walls-run", ""), got)

    def test_absent_flags_give_no_rows(self) -> None:
        rec = record(seeds=False)
        del rec["name_map"], rec["channel_width"]
        rec["report"] = {"multi_clock": "yes"}
        keys = {m for m, _, _, _ in walls.rows_of(rec)}
        for k in ("walls.name_map", "walls.multi_clock", "walls.channel_width_mode",
                  "walls.report_truncated"):
            self.assertNotIn(k, keys)


class SeedCounts(unittest.TestCase):
    def test_counts_without_seeds_block(self) -> None:
        rec = record(seeds=False)
        rec.update({"seeds_requested": 3, "seeds_routed": 1,
                    "failed_seeds": [{"seed": 2, "W": 8, "reason": "x"},
                                     {"seed": 3, "W": 8, "reason": "x"}]})
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(rec)}
        self.assertEqual(got[("walls.seeds_requested", "walls-seeds", "")], 3.0)
        self.assertEqual(got[("walls.seeds_routed", "walls-seeds", "")], 1.0)
        self.assertEqual(got[("walls.seeds_failed", "walls-seeds", "")], 2.0)
        self.assertNotIn(("walls.seeds_runs", "walls-seeds", ""), got)

    def test_failed_seeds_with_block(self) -> None:
        rec = record()
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(rec)}
        self.assertEqual(got[("walls.seeds_failed", "walls-seeds", "")], 1.0)
        self.assertEqual(got[("walls.seeds_runs", "walls-seeds", "")], 11.0)

    def test_all_null_seed_wall(self) -> None:
        rec = record(seeds=False)
        rec["seeds"] = {"runs": 4, "wall": {"h5": {"median": None, "min": None, "max": None},
                                            "class": None}}
        got = {(m, a, b): v for m, a, b, v in walls.rows_of(rec)}
        self.assertNotIn(("walls.h5", "walls-seeds", "median"), got)
        self.assertEqual(got[("walls.seeds_runs", "walls-seeds", "")], 4.0)


class Registry(unittest.TestCase):
    def test_every_row_is_registered_and_every_metric_is_used(self) -> None:
        reg = {k: m for k, m in load_registry().items() if k.startswith("walls.")}
        used = {m for m, _, _, _ in walls.rows_of(record())}
        self.assertEqual(used - set(reg), set())
        self.assertEqual(set(reg) - used, set())
        for key, m in reg.items():
            self.assertTrue(m.run_type, key)
            self.assertEqual(m.measurer, walls.MEASURER, key)


class Import(unittest.TestCase):
    def test_import_and_reimport(self) -> None:
        store = Store(Path(tmpdir()) / "t.db")
        n, kind = walls.import_run_dir(store, run_dir(record()), "d1", "src")
        self.assertEqual(kind, "walls.json")
        self.assertEqual(store.count("metric LIKE 'walls.%'"), n)
        again, _ = walls.import_run_dir(store, run_dir(record()), "d1", "src")
        self.assertEqual(again, n)
        self.assertEqual(store.count("metric LIKE 'walls.%'"), n)
        row = store.db.execute(
            "SELECT value, unit, seed, arm, level FROM records WHERE metric = 'walls.h5' "
            "AND arm = 'walls-run'").fetchone()
        self.assertEqual(row, (6.0, "endpoints", 1, "walls-run", "routed"))

    def test_summary_fallback_and_errors(self) -> None:
        store = Store(Path(tmpdir()) / "t.db")
        summary = run_dir(record(False), "summary")
        n, kind = walls.import_run_dir(store, summary, "d", "s")
        self.assertGreater(n, 0)
        self.assertEqual(kind, "summary.json")
        bad = Path(tmpdir())
        (bad / "summary.json").write_text("[1, 2]", encoding="utf-8")
        with self.assertRaises(ValueError):
            walls.import_run_dir(store, bad, "d", "s")
        with self.assertRaises(ValueError):
            walls.import_run_dir(store, Path(tmpdir()), "d", "s")
        with self.assertRaises(ValueError):
            walls.import_run_dir(store, run_dir({"label": "x"}), "d", "s")

    def test_two_pass_directory(self) -> None:
        d = Path(tmpdir())
        (d / "pass1" / "walls").mkdir(parents=True)
        (d / "pass1" / "walls" / "walls.json").write_text(json.dumps(record()), encoding="utf-8")
        (d / "summary.json").write_text(json.dumps({"walls": record(False)}), encoding="utf-8")
        loaded = walls.load_run_dir(d)
        self.assertEqual(loaded.kind, "pass1/walls/walls.json")
        self.assertIn("seeds", loaded.record)
        top = run_dir(record(False))  # walls/walls.json wins over pass1
        (top / "pass1" / "walls").mkdir(parents=True)
        (top / "pass1" / "walls" / "walls.json").write_text("{}", encoding="utf-8")
        self.assertEqual(walls.load_run_dir(top).kind, "walls.json")

    def test_cli(self) -> None:
        db = Path(tmpdir()) / "t.db"
        self.assertEqual(main(["import-walls", str(db), str(run_dir(record())),
                               "--design", "d1"]), 0)
        self.assertEqual(main(["import-walls", str(db), tmpdir(), "--design", "d1"]), 1)


if __name__ == "__main__":
    unittest.main()
