#!/usr/bin/env python3
"""20 self-verification tests for Order #22719 (Bid #87409) Grid Spanning Track Sizing engine."""
from __future__ import annotations

import copy
import unittest

import engine


class TestGridSpanningReference(unittest.TestCase):
    def test_01_bid87409_exact_canonical_example(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "columns": [{"fr": 1, "max_size": 40}, {"fr": 1}],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 60.0])
        self.assertEqual(out["total_used_width"], 110.0)

    def test_02_spanning_item_deducts_column_gap_once(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 20,
            "columns": [{"kind": "auto"}, {"kind": "auto"}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 100, "max_content": 100, "height": 20}],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 40.0])
        self.assertEqual(out["items"]["s"]["width"], 100.0)

    def test_03_span3_deducts_two_gaps(self) -> None:
        wl = {
            "container_width": 400,
            "column_gap": 15,
            "columns": [{"kind": "auto"}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 120, "max_content": 120, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [30.0, 30.0, 30.0])

    def test_04_spanning_smaller_than_gaps_adds_zero(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 20,
            "columns": [{"kind": "auto"}, {"kind": "auto"}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 15, "max_content": 15, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [0.0, 0.0])

    def test_05_spanning_waterfill_with_capped_track(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 10,
            "columns": [{"kind": "auto", "max_size": 30}, {"kind": "auto"}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 110, "max_content": 110, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [30.0, 70.0])

    def test_06_multi_stage_cap_freeze_redistribution(self) -> None:
        wl = {
            "container_width": 320,
            "column_gap": 10,
            "columns": [{"fr": 1, "max_size": 50}, {"fr": 1, "max_size": 110}, {"fr": 1}],
            "items": [],
        }
        # avail = 300 -> pass1 [100,100,100] -> col0 caps@50 -> pass2 rem=250 -> [125,125] -> col1 caps@110 -> col2=140
        self.assertEqual(engine.run(wl)["column_widths"], [50.0, 110.0, 140.0])

    def test_07_weighted_fr_redistribution_after_cap(self) -> None:
        wl = {
            "container_width": 290,
            "column_gap": 10,
            "columns": [{"fr": 1, "max_size": 20}, {"fr": 1}, {"fr": 3}, {"kind": "fixed", "px": 40}],
            "items": [],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [20.0, 50.0, 150.0, 40.0])

    def test_08_floor_freeze_protects_intrinsic_min(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "columns": [{"fr": 1}, {"fr": 1}],
            "items": [{"id": "a", "col_start": 0, "row_start": 0, "min_content": 70, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [70.0, 30.0])

    def test_09_simultaneous_floor_and_cap_freeze(self) -> None:
        wl = {
            "container_width": 220,
            "column_gap": 10,
            "columns": [{"fr": 1}, {"fr": 1, "max_size": 25}, {"fr": 1}],
            "items": [{"id": "a", "col_start": 0, "row_start": 0, "min_content": 80, "height": 20}],
        }
        # avail=200 -> pass1 hyp=[66.67,66.67,66.67], V<0 freezes cap col1=25 first -> rem=175 split [87.5, 87.5] (>= 80!)
        self.assertEqual(engine.run(wl)["column_widths"], [87.5, 25.0, 87.5])
        # When floor genuinely exceeds post-cap share (min_content=100 > 87.5), both bind across two passes -> [100, 25, 75]
        wl2 = {
            "container_width": 220,
            "column_gap": 10,
            "columns": [{"fr": 1}, {"fr": 1, "max_size": 25}, {"fr": 1}],
            "items": [{"id": "a", "col_start": 0, "row_start": 0, "min_content": 100, "height": 20}],
        }
        self.assertEqual(engine.run(wl2)["column_widths"], [100.0, 25.0, 75.0])

    def test_10_span2_processed_before_span3(self) -> None:
        wl = {
            "container_width": 400,
            "column_gap": 10,
            "columns": [{"kind": "auto"}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "s3", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 140, "max_content": 140, "height": 20},
                {"id": "s2", "col_start": 0, "row_start": 1, "col_span": 2, "min_content": 110, "max_content": 110, "height": 20},
            ],
        }
        # span2 first: 110-10=100 -> [50, 50, 0]; span3 next: 140 - (100+20) = 20 -> +6.6667 each -> [56.6667, 56.6667, 6.6667]
        self.assertEqual(engine.run(wl)["column_widths"], [56.6667, 56.6667, 6.6667])

    def test_11_sum_fr_less_than_one(self) -> None:
        wl = {"container_width": 210, "column_gap": 10, "columns": [{"fr": 0.25}, {"fr": 0.25}], "items": []}
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [50.0, 50.0])
        self.assertEqual(out["free_space_remaining"], 100.0)

    def test_12_min_wins_over_max(self) -> None:
        wl = {"container_width": 200, "column_gap": 10, "columns": [{"min_size": 60, "max_size": 40, "fr": 1}, {"fr": 1}], "items": []}
        self.assertEqual(engine.run(wl)["column_widths"], [60.0, 130.0])

    def test_13_spanning_item_box_includes_inner_gaps(self) -> None:
        wl = {
            "container_width": 340,
            "column_gap": 20,
            "columns": [{"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}],
            "items": [{"id": "b", "col_start": 0, "row_start": 0, "col_span": 3, "height": 40}],
        }
        self.assertEqual(engine.run(wl)["items"]["b"]["width"], 340.0)

    def test_14_spanning_row_deducts_row_gap(self) -> None:
        wl = {
            "container_width": 200,
            "row_gap": 10,
            "columns": [{"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}],
            "items": [
                {"id": "tall", "col_start": 0, "row_start": 0, "row_span": 2, "height": 110},
                {"id": "a", "col_start": 1, "row_start": 0, "height": 40},
                {"id": "b", "col_start": 1, "row_start": 1, "height": 40},
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["row_heights"], [50.0, 50.0])
        self.assertEqual(out["items"]["tall"]["height"], 110.0)

    def test_15_dense_auto_placement_backfills_hole(self) -> None:
        wl = {
            "container_width": 300,
            "auto_flow": "row dense",
            "columns": [{"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}],
            "items": [{"id": "a", "col_span": 2, "height": 20}, {"id": "b", "col_span": 2, "height": 20}, {"id": "c", "col_span": 1, "height": 20}],
        }
        out = engine.run(wl)
        self.assertEqual((out["items"]["c"]["row"], out["items"]["c"]["col"]), (0, 2))

    def test_16_all_fr_capped_preserves_free_space(self) -> None:
        wl = {"container_width": 200, "column_gap": 10, "columns": [{"fr": 1, "max_size": 40}, {"fr": 1, "max_size": 50}], "items": []}
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 50.0])
        self.assertEqual(out["free_space_remaining"], 100.0)

    def test_17_spanning_overflow_respects_cap(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "columns": [{"fr": 1, "max_size": 40}, {"fr": 1}],
            "items": [{"id": "ov", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 150, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [40.0, 100.0])

    def test_18_implicit_column_creation(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 10,
            "columns": [{"kind": "fixed", "px": 80}],
            "items": [{"id": "x", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 200, "max_content": 200, "height": 20}],
        }
        # 200 - 20(gaps) - 80(fixed) = 100 across 2 implicit auto cols -> [80, 50, 50]
        self.assertEqual(engine.run(wl)["column_widths"], [80.0, 50.0, 50.0])

    def test_19_zero_container_width_non_negative(self) -> None:
        wl = {
            "container_width": 0,
            "column_gap": 10,
            "columns": [{"fr": 1}, {"fr": 1}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 90, "height": 20}],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [40.0, 40.0])

    def test_20_determinism(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "columns": [{"fr": 1, "max_size": 40}, {"fr": 1}],
            "items": [{"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 90, "height": 20}],
        }
        self.assertEqual(engine.run(copy.deepcopy(wl)), engine.run(copy.deepcopy(wl)))


if __name__ == "__main__":
    unittest.main()
