#!/usr/bin/env python3
"""Thorough self-test suite for CSS Grid track-sizing engine (Order #22719)."""
from __future__ import annotations

import copy
import json
import math
import random
import unittest

import engine


def _assert_no_neg_zero(tc: unittest.TestCase, obj: object, path: str = "root") -> None:
    if isinstance(obj, float):
        tc.assertFalse(math.isnan(obj) or math.isinf(obj), f"{path} is non-finite: {obj}")
        if obj == 0.0:
            tc.assertGreater(math.copysign(1.0, obj), 0.0, f"{path} is -0.0")
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            _assert_no_neg_zero(tc, v, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_neg_zero(tc, v, f"{path}.{k}")


class TestDefect1SpanningGapDeduction(unittest.TestCase):
    def test_span2_min_content_deducts_column_gap(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 20,
            "columns": [{"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 100, "height": 25},
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["base_sizes"], [40.0, 40.0])
        self.assertEqual(out["column_widths"], [40.0, 40.0])
        self.assertEqual(out["items"]["s"]["width"], 100.0)
        self.assertEqual(out["total_used_width"], 100.0)

    def test_span3_min_content_deducts_two_gaps(self) -> None:
        wl = {
            "container_width": 400,
            "column_gap": 15,
            "columns": [{"kind": "auto"}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "s3", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 120, "height": 20},
            ],
        }
        out = engine.run(wl)
        # spanned_gap = 30, extra = 90 -> 30 each
        self.assertEqual(out["base_sizes"], [30.0, 30.0, 30.0])
        self.assertEqual(out["column_widths"], [30.0, 30.0, 30.0])
        self.assertEqual(out["items"]["s3"]["width"], 120.0)

    def test_min_content_smaller_than_spanned_gap_adds_nothing(self) -> None:
        wl = {
            "container_width": 200,
            "column_gap": 30,
            "columns": [{"kind": "auto"}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "tiny", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 50, "height": 20},
            ],
        }
        out = engine.run(wl)
        # spanned_gap = 60 >= 50 -> extra = 0
        self.assertEqual(out["base_sizes"], [0.0, 0.0, 0.0])
        self.assertEqual(out["column_widths"], [0.0, 0.0, 0.0])
        self.assertEqual(out["items"]["tiny"]["width"], 60.0)

    def test_span_max_content_deducts_column_gap(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 10,
            "columns": [{"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {
                    "id": "s",
                    "col_start": 0,
                    "row_start": 0,
                    "col_span": 2,
                    "min_content": 70,
                    "max_content": 150,
                    "height": 20,
                },
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["base_sizes"], [30.0, 30.0])
        self.assertEqual(out["column_widths"], [70.0, 70.0])
        self.assertEqual(out["items"]["s"]["width"], 150.0)

    def test_span_across_fixed_and_auto_with_gaps(self) -> None:
        wl = {
            "container_width": 300,
            "column_gap": 10,
            "columns": [{"kind": "fixed", "px": 50}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "s", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 130, "height": 20},
            ],
        }
        out = engine.run(wl)
        # current = 50 + 0 + 0 + 20 = 70 -> extra = 60 -> +30 to col 1 & 2
        self.assertEqual(out["base_sizes"], [50.0, 30.0, 30.0])
        self.assertEqual(out["column_widths"], [50.0, 30.0, 30.0])
        self.assertEqual(out["items"]["s"]["width"], 130.0)


class TestDefect2CapFreezeAndPartialFr(unittest.TestCase):
    def test_canonical_two_fr_one_capped(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 40},
                {"kind": "fr", "fr": 1},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 60.0])
        self.assertEqual(out["base_sizes"], [0.0, 0.0])
        self.assertEqual(out["growth_limits"], [40.0, None])
        self.assertEqual(out["total_used_width"], 110.0)
        self.assertEqual(out["free_space_remaining"], 0.0)

    def test_multi_stage_cascading_cap_freeze(self) -> None:
        # 4 equal 1fr tracks, avail = 160:
        # Pass 1 (40 each): col 0 caps at 10 -> rem 150
        # Pass 2 (50 each): col 1 caps at 45 -> rem 105
        # Pass 3 (52.5 each): col 2 caps at 51 -> rem 54
        # Pass 4: col 3 gets 54
        wl = {
            "container_width": 190,
            "column_gap": 10,
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 10},
                {"kind": "fr", "fr": 1, "max_size": 45},
                {"kind": "fr", "fr": 1, "max_size": 51},
                {"kind": "fr", "fr": 1},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [10.0, 45.0, 51.0, 54.0])
        self.assertEqual(out["free_space_remaining"], 0.0)

    def test_weighted_fr_multi_stage_cap_freeze(self) -> None:
        # avail = 320 - 20 = 300, fr = [1, 2, 3], caps = [40, 100, inf]
        # Pass 1: unit=50 -> [50, 100, 150] -> col 0 caps at 40 (rem 260)
        # Pass 2: fr=[2, 3], unit=52 -> [104, 156] -> col 1 caps at 100 (rem 160)
        # Pass 3: col 2 gets 160
        wl = {
            "container_width": 320,
            "column_gap": 10,
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 40},
                {"kind": "fr", "fr": 2, "max_size": 100},
                {"kind": "fr", "fr": 3},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 100.0, 160.0])
        self.assertEqual(out["free_space_remaining"], 0.0)

    def test_all_fr_capped_leaves_free_space(self) -> None:
        wl = {
            "container_width": 200,
            "column_gap": 10,
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 40},
                {"kind": "fr", "fr": 2, "max_size": 60},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 60.0])
        self.assertEqual(out["total_used_width"], 110.0)
        self.assertEqual(out["free_space_remaining"], 90.0)

    def test_partial_fr_sum_less_than_one(self) -> None:
        wl = {
            "container_width": 200,
            "column_gap": 0,
            "columns": [{"fr": 0.25}, {"fr": 0.25}],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [50.0, 50.0])
        self.assertEqual(out["free_space_remaining"], 100.0)

    def test_partial_fr_with_cap_freeze(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [{"fr": 0.4, "max_size": 20}, {"fr": 0.4}],
            "items": [],
        }
        out = engine.run(wl)
        # Pass 1: denom=1, hyp=[40, 40], freeze 0@20 -> rem=80
        # Pass 2: denom=max(1, 0.4)=1, hyp[1]=80*0.4=32
        self.assertEqual(out["column_widths"], [20.0, 32.0])
        self.assertEqual(out["free_space_remaining"], 48.0)

    def test_fr_sum_drops_below_one_after_cap_freeze(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [{"fr": 0.6, "max_size": 40}, {"fr": 0.6}],
            "items": [],
        }
        out = engine.run(wl)
        # Pass 1: total_fr=1.2, hyp=[50, 50], freeze 0@40 -> rem=60
        # Pass 2: total_fr=0.6 -> denom=1.0 -> hyp[1]=36
        self.assertEqual(out["column_widths"], [40.0, 36.0])
        self.assertEqual(out["free_space_remaining"], 24.0)

    def test_min_size_gt_max_size_css_grid_11_4(self) -> None:
        wl = {
            "container_width": 200,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 1, "min_size": 60, "max_size": 40},
                {"kind": "fr", "fr": 1},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["base_sizes"], [60.0, 0.0])
        self.assertEqual(out["growth_limits"], [60.0, None])
        self.assertEqual(out["column_widths"], [60.0, 140.0])


class TestDefect3FloorFreezeProtection(unittest.TestCase):
    def test_floor_freeze_protects_single_col_min_content(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [{"fr": 1}, {"fr": 1}],
            "items": [
                {"id": "a", "col_start": 0, "row_start": 0, "min_content": 70, "height": 20},
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["base_sizes"], [70.0, 0.0])
        self.assertEqual(out["column_widths"], [70.0, 30.0])

    def test_multi_stage_floor_freeze(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [{"fr": 1}, {"fr": 1}, {"fr": 1}],
            "items": [
                {"id": "a", "col_start": 0, "row_start": 0, "min_content": 50, "height": 20},
                {"id": "b", "col_start": 1, "row_start": 0, "min_content": 30, "height": 20},
            ],
        }
        out = engine.run(wl)
        # Pass 1: [33.33, 33.33, 33.33] -> freeze 0@50 (rem 50)
        # Pass 2: [25, 25] -> freeze 1@30 (rem 20)
        # Pass 3: col 2 gets 20
        self.assertEqual(out["column_widths"], [50.0, 30.0, 20.0])

    def test_overflow_when_sum_base_exceeds_container(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 10,
            "columns": [{"fr": 1}, {"fr": 1}],
            "items": [
                {"id": "a", "col_start": 0, "row_start": 0, "min_content": 70, "height": 20},
                {"id": "b", "col_start": 1, "row_start": 0, "min_content": 50, "height": 20},
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [70.0, 50.0])
        self.assertEqual(out["total_used_width"], 130.0)
        self.assertEqual(out["free_space_remaining"], 0.0)

    def test_simultaneous_floor_and_cap_positive_violation(self) -> None:
        # True equilibrium lambda=15 -> [70, 15, 15] (col 1 NOT capped!)
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 1, "min_size": 70},
                {"kind": "fr", "fr": 1, "max_size": 20},
                {"kind": "fr", "fr": 1},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [70.0, 15.0, 15.0])

    def test_simultaneous_floor_and_cap_negative_violation(self) -> None:
        # True equilibrium lambda=45 -> [45, 10, 45] (col 0 NOT frozen at floor!)
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 1, "min_size": 35},
                {"kind": "fr", "fr": 1, "max_size": 10},
                {"kind": "fr", "fr": 1},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [45.0, 10.0, 45.0])

    def test_simultaneous_floor_and_cap_partial_fr(self) -> None:
        # total_fr = 0.6 <= 1.0 -> floor freeze first: 0@40, rem=60, hyp[1]=60*0.3=18 <= 20
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 0.3, "min_size": 40},
                {"kind": "fr", "fr": 0.3, "max_size": 20},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [40.0, 18.0])

    def test_simultaneous_floor_and_cap_crossing_fr_one(self) -> None:
        # fr=[0.6, 0.6], rem=100, base=[55, 0], limit=[inf, 35]:
        # Freezing cap drops unit from 83.33 to 65 -> floor freeze wins -> [55, 27]
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 0.6, "min_size": 55},
                {"kind": "fr", "fr": 0.6, "max_size": 35},
            ],
            "items": [],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [55.0, 27.0])

        # fr=[0.6, 0.6], rem=100, base=[52, 0], limit=[inf, 10]:
        # Freezing cap increases unit from 83.33 to 90 -> cap freeze wins -> [54, 10]
        wl2 = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "fr", "fr": 0.6, "min_size": 52},
                {"kind": "fr", "fr": 0.6, "max_size": 10},
            ],
            "items": [],
        }
        out2 = engine.run(wl2)
        self.assertEqual(out2["column_widths"], [54.0, 10.0])


class TestDefect4SpanningOrderingAndWaterFilling(unittest.TestCase):
    def test_increasing_span_order_independent_of_input_order(self) -> None:
        base_wl = {
            "container_width": 400,
            "column_gap": 10,
            "columns": [{"kind": "auto"}, {"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "wide", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 170, "height": 20},
                {"id": "narrow", "col_start": 0, "row_start": 1, "col_span": 2, "min_content": 130, "height": 20},
            ],
        }
        rev_wl = copy.deepcopy(base_wl)
        rev_wl["items"].reverse()

        out1 = engine.run(base_wl)
        out2 = engine.run(rev_wl)
        # span=2 first: extra = 130-10 = 120 -> [60, 60, 0]
        # span=3 next: cur = 120+20 = 140, extra = 30 -> [70, 70, 10] (total=170)
        self.assertEqual(out1["column_widths"], [70.0, 70.0, 10.0])
        self.assertEqual(out1["column_widths"], out2["column_widths"])
        self.assertEqual(out1["total_used_width"], 170.0)

    def test_equal_span_accumulates_max_planned_increase_order_independent(self) -> None:
        wl_a = {
            "container_width": 400,
            "column_gap": 0,
            "columns": [
                {"kind": "auto"},
                {"kind": "auto", "max_size": 50},
                {"kind": "auto"},
            ],
            "items": [
                {"id": "left", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 80, "height": 20},
                {"id": "right", "col_start": 1, "row_start": 1, "col_span": 2, "min_content": 120, "height": 20},
            ],
        }
        wl_b = copy.deepcopy(wl_a)
        wl_b["items"].reverse()

        out_a = engine.run(wl_a)
        out_b = engine.run(wl_b)
        # left plans {0: 40, 1: 40}; right plans {1: 50, 2: 70} -> max = [40, 50, 70]
        self.assertEqual(out_a["base_sizes"], [40.0, 50.0, 70.0])
        self.assertEqual(out_a["base_sizes"], out_b["base_sizes"])
        self.assertEqual(out_a["column_widths"], [40.0, 50.0, 70.0])

    def test_multi_stage_cap_aware_water_filling(self) -> None:
        wl = {
            "container_width": 400,
            "column_gap": 10,
            "columns": [
                {"kind": "auto", "max_size": 10},
                {"kind": "auto", "max_size": 35},
                {"kind": "auto"},
            ],
            "items": [
                {"id": "s", "col_start": 0, "row_start": 0, "col_span": 3, "min_content": 110, "height": 20},
            ],
        }
        out = engine.run(wl)
        # spanned_gap = 20, extra = 90:
        # Pass 1 (30): col 0 caps at 10 (rem 80)
        # Pass 2 (40): col 1 caps at 35 (rem 45)
        # Pass 3: col 2 gets 45
        self.assertEqual(out["base_sizes"], [10.0, 35.0, 45.0])
        self.assertEqual(out["column_widths"], [10.0, 35.0, 45.0])
        self.assertEqual(out["items"]["s"]["width"], 110.0)

    def test_fr_fallback_when_no_intrinsic_min_tracks(self) -> None:
        wl = {
            "container_width": 120,
            "column_gap": 10,
            "columns": [
                {"kind": "fixed", "px": 50},
                {"kind": "fr", "fr": 1, "intrinsic_min": False},
            ],
            "items": [
                {"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 150, "height": 20},
            ],
        }
        out = engine.run(wl)
        # cur = 50 + 10 = 60, extra = 90 -> fallback to col 1 -> base = [50, 90]
        self.assertEqual(out["base_sizes"], [50.0, 90.0])
        self.assertEqual(out["column_widths"], [50.0, 90.0])
        self.assertEqual(out["items"]["s"]["width"], 150.0)

    def test_fr_fallback_when_intrinsic_min_track_caps_out(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [
                {"kind": "auto", "max_size": 30},
                {"kind": "fr", "fr": 1, "intrinsic_min": False},
            ],
            "items": [
                {"id": "s", "col_start": 0, "row_start": 0, "col_span": 2, "min_content": 110, "height": 20},
            ],
        }
        out = engine.run(wl)
        # auto absorbs 30, remaining 80 falls back to fr track -> base = [30, 80]
        self.assertEqual(out["base_sizes"], [30.0, 80.0])
        self.assertEqual(out["column_widths"], [30.0, 80.0])

    def test_non_flex_auto_growth_water_fills_capped_tracks(self) -> None:
        wl = {
            "container_width": 130,
            "column_gap": 10,
            "columns": [
                {"kind": "auto", "max_size": 40},
                {"kind": "auto"},
            ],
            "items": [
                {
                    "id": "s",
                    "col_start": 0,
                    "row_start": 0,
                    "col_span": 2,
                    "min_content": 70,
                    "max_content": 150,
                    "height": 20,
                },
            ],
        }
        out = engine.run(wl)
        # base = [30, 30], max_targets = [40, 100], avail = 120, free = 60
        # Water-fill 60: col 0 takes 10 (to 40), col 1 takes 50 (to 80) -> [40, 80]
        self.assertEqual(out["column_widths"], [40.0, 80.0])
        self.assertEqual(out["items"]["s"]["width"], 130.0)
        self.assertEqual(out["free_space_remaining"], 0.0)


class TestDefect5GeometryAndRowGaps(unittest.TestCase):
    def test_combined_col_and_row_span_with_gaps_and_caps(self) -> None:
        wl = {
            "container_width": 110,
            "column_gap": 10,
            "row_gap": 10,
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 40},
                {"kind": "fr", "fr": 1},
            ],
            "items": [
                {
                    "id": "hero",
                    "col_start": 0,
                    "row_start": 0,
                    "col_span": 2,
                    "row_span": 2,
                    "min_content": 100,
                    "height": 70,
                },
            ],
        }
        out = engine.run(wl)
        self.assertEqual(out["base_sizes"], [40.0, 50.0])
        self.assertEqual(out["column_widths"], [40.0, 60.0])
        self.assertEqual(out["row_heights"], [30.0, 30.0])
        hero = out["items"]["hero"]
        self.assertEqual((hero["x"], hero["y"], hero["width"], hero["height"]), (0.0, 0.0, 110.0, 70.0))
        self.assertEqual(out["total_used_width"], 110.0)
        self.assertEqual(out["total_used_height"], 70.0)

    def test_row_span_deducts_row_gap_with_existing_single_row_height(self) -> None:
        wl = {
            "container_width": 200,
            "column_gap": 10,
            "row_gap": 20,
            "columns": [{"kind": "fixed", "px": 80}, {"kind": "fixed", "px": 80}],
            "items": [
                {"id": "a", "col_start": 0, "row_start": 0, "height": 50},
                {"id": "b", "col_start": 1, "row_start": 0, "row_span": 2, "height": 100},
            ],
        }
        out = engine.run(wl)
        # single-row: [50, 0]; span=2: cur=50+0+20=70, extra=30 -> +15 each -> [65, 15]
        self.assertEqual(out["row_heights"], [65.0, 15.0])
        self.assertEqual(out["items"]["b"]["height"], 100.0)
        self.assertEqual(out["total_used_height"], 100.0)

    def test_overlapping_equal_row_spans_are_order_independent(self) -> None:
        wl1 = {
            "container_width": 200,
            "row_gap": 10,
            "columns": [{"kind": "fixed", "px": 80}, {"kind": "fixed", "px": 80}],
            "items": [
                {"id": "r1", "col_start": 0, "row_start": 0, "row_span": 2, "height": 90},
                {"id": "r2", "col_start": 1, "row_start": 1, "row_span": 2, "height": 90},
            ],
        }
        wl2 = copy.deepcopy(wl1)
        wl2["items"].reverse()
        out1 = engine.run(wl1)
        out2 = engine.run(wl2)
        self.assertEqual(out1["row_heights"], [40.0, 40.0, 40.0])
        self.assertEqual(out1["row_heights"], out2["row_heights"])
        self.assertEqual(out1["items"]["r1"]["height"], 90.0)
        self.assertEqual(out1["items"]["r2"]["height"], 90.0)

    def test_increasing_row_span_order_independent_of_input_order(self) -> None:
        wl1 = {
            "container_width": 200,
            "row_gap": 10,
            "columns": [{"kind": "fixed", "px": 80}, {"kind": "fixed", "px": 80}],
            "items": [
                {"id": "tall3", "col_start": 0, "row_start": 0, "row_span": 3, "height": 170},
                {"id": "mid2", "col_start": 1, "row_start": 0, "row_span": 2, "height": 130},
            ],
        }
        wl2 = copy.deepcopy(wl1)
        wl2["items"].reverse()
        out1 = engine.run(wl1)
        out2 = engine.run(wl2)
        # row_span=2 first: extra = 130-10 = 120 -> [60, 60, 0]
        # row_span=3 next: cur = 120+20 = 140, extra = 30 -> [70, 70, 10] (total=170)
        self.assertEqual(out1["row_heights"], [70.0, 70.0, 10.0])
        self.assertEqual(out1["row_heights"], out2["row_heights"])
        self.assertEqual(out1["total_used_height"], 170.0)

    def test_rounding_and_negative_zero_normalization(self) -> None:
        wl = {
            "container_width": 100,
            "column_gap": 0,
            "columns": [{"fr": 1}, {"fr": 1}, {"fr": 1}],
            "items": [{"id": "z", "col_span": 3, "min_content": 0, "height": 0}],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [33.3333, 33.3333, 33.3333])
        self.assertEqual(out["items"]["z"]["width"], 99.9999)
        _assert_no_neg_zero(self, out)
        self.assertGreater(math.copysign(1.0, engine._round4(-0.0)), 0.0)
        self.assertGreater(math.copysign(1.0, engine._round4(-1e-12)), 0.0)


class TestInvariantsAndFuzz(unittest.TestCase):
    def test_determinism_and_input_immutability(self) -> None:
        wl = {
            "container_width": 250,
            "column_gap": 12,
            "row_gap": 8,
            "auto_flow": "row dense",
            "columns": [
                {"kind": "fr", "fr": 1, "max_size": 60},
                {"kind": "auto", "max_size": 70},
                {"kind": "fr", "fr": 2},
            ],
            "items": [
                {"id": "a", "col_span": 2, "min_content": 110, "max_content": 140, "height": 40},
                {"id": "b", "row_span": 2, "min_content": 45, "height": 75},
                {"id": "c", "min_content": 30, "height": 20},
                {"id": "d", "col_span": 3, "min_content": 180, "height": 30},
            ],
        }
        snapshot = copy.deepcopy(wl)
        first = json.dumps(engine.run(wl), sort_keys=True)
        for _ in range(10):
            self.assertEqual(json.dumps(engine.run(wl), sort_keys=True), first)
        self.assertEqual(wl, snapshot)

    def test_flex_kkt_equilibrium_500_random_trials(self) -> None:
        rng = random.Random(87409)
        for trial in range(500):
            ncols = rng.randint(1, 7)
            col_gap = rng.choice([0.0, 5.0, 10.0])
            container_w = rng.choice([0.0, 50.0, 100.0, 200.0, 350.0])
            cols = []
            for _ in range(ncols):
                c = {
                    "kind": "fr",
                    "fr": rng.choice([1.0, 1.5, 2.0, 3.0]),
                    "min_size": rng.choice([0, 0, 15, 35, 60]),
                }
                if rng.random() < 0.6:
                    c["max_size"] = rng.choice([10, 25, 40, 75, 110])
                cols.append(c)

            wl = {"container_width": container_w, "column_gap": col_gap, "columns": cols, "items": []}
            out = engine.run(wl)
            cw = out["column_widths"]
            bs = out["base_sizes"]
            gl = out["growth_limits"]
            avail = max(0.0, container_w - col_gap * max(0, ncols - 1))

            # Since every track has fr >= 1.0, any non-empty unfrozen set has total_fr >= 1.0,
            # so there must exist a single lambda >= 0 satisfying w_i = clamp(lambda * fr_i, b_i, l_i)
            # and sum(w_i) == avail whenever sum(b_i) <= avail <= sum(l_i).
            free_tracks = [
                i
                for i in range(ncols)
                if cw[i] > bs[i] + 1e-3 and (gl[i] is None or cw[i] < gl[i] - 1e-3)
            ]
            if free_tracks:
                lam = cw[free_tracks[0]] / cols[free_tracks[0]]["fr"]
                for i in range(ncols):
                    target = lam * cols[i]["fr"]
                    hi = math.inf if gl[i] is None else gl[i]
                    expected = min(hi, max(bs[i], target))
                    self.assertAlmostEqual(cw[i], expected, places=2, msg=f"trial {trial} col {i} KKT mismatch")
                self.assertAlmostEqual(sum(cw), avail, places=2, msg=f"trial {trial} budget mismatch")

    def test_randomized_invariants(self) -> None:
        rng = random.Random(22719)
        for trial in range(200):
            ncols = rng.randint(1, 6)
            col_gap = rng.choice([0.0, 5.0, 10.0, 15.5])
            row_gap = rng.choice([0.0, 4.0, 12.0])
            container_w = rng.choice([0.0, 60.0, 120.0, 250.0, 500.0])

            cols = []
            for _ in range(ncols):
                kind = rng.choice(["fixed", "fr", "auto", "generic"])
                if kind == "fixed":
                    cols.append({"kind": "fixed", "px": rng.choice([20, 40, 80])})
                elif kind == "fr":
                    c = {
                        "kind": "fr",
                        "fr": rng.choice([0.25, 0.5, 1.0, 2.0, 3.0]),
                        "min_size": rng.choice([0, 0, 20, 50]),
                        "intrinsic_min": rng.choice([True, True, False]),
                    }
                    if rng.random() < 0.5:
                        c["max_size"] = rng.choice([30, 60, 100])
                    cols.append(c)
                elif kind == "auto":
                    c = {"kind": "auto", "min_size": rng.choice([0, 15])}
                    if rng.random() < 0.4:
                        c["max_size"] = rng.choice([40, 80])
                    cols.append(c)
                else:
                    cols.append({
                        "min_size": rng.choice([0, 25]),
                        "max_size": rng.choice([None, 50, 90]),
                        "fr": rng.choice([0.0, 0.5, 1.0]),
                    })

            nitems = rng.randint(0, 10)
            items = []
            for idx in range(nitems):
                cs = rng.randint(1, min(4, ncols))
                rs = rng.randint(1, 3)
                mc = rng.choice([0, 20, 60, 110, 180])
                xc = mc + rng.choice([0, 0, 30, 80])
                it = {
                    "id": f"i{idx}",
                    "col_span": cs,
                    "row_span": rs,
                    "min_content": mc,
                    "max_content": xc,
                    "height": rng.choice([0, 20, 45, 95]),
                }
                if rng.random() < 0.4:
                    it["col_start"] = rng.randint(0, ncols - cs)
                if rng.random() < 0.3:
                    it["row_start"] = rng.randint(0, 3)
                items.append(it)

            wl = {
                "container_width": container_w,
                "column_gap": col_gap,
                "row_gap": row_gap,
                "auto_flow": rng.choice(["row", "row dense"]),
                "columns": cols,
                "items": items,
            }
            out = engine.run(wl)
            _assert_no_neg_zero(self, out)

            cw = out["column_widths"]
            bs = out["base_sizes"]
            gl = out["growth_limits"]
            rh = out["row_heights"]
            self.assertEqual(len(cw), len(bs))
            self.assertEqual(len(cw), len(gl))

            for i in range(len(cw)):
                self.assertGreaterEqual(cw[i], bs[i] - 1e-3, f"trial {trial} col {i} crushed below base")
                if gl[i] is not None:
                    self.assertLessEqual(bs[i], gl[i] + 1e-3, f"trial {trial} col {i} base > limit")
                    self.assertLessEqual(cw[i], gl[i] + 1e-3, f"trial {trial} col {i} width > limit")

            for it in items:
                box = out["items"][it["id"]]
                c0, cs = box["col"], box["col_span"]
                r0, rs = box["row"], box["row_span"]
                exp_w = engine._round4(sum(cw[c0 : c0 + cs]) + col_gap * (cs - 1))
                exp_h = engine._round4(sum(rh[r0 : r0 + rs]) + row_gap * (rs - 1))
                self.assertEqual(box["width"], exp_w, f"trial {trial} item {it['id']} width mismatch")
                self.assertEqual(box["height"], exp_h, f"trial {trial} item {it['id']} height mismatch")
                self.assertGreaterEqual(box["height"], it["height"] - 1e-3, f"trial {trial} item {it['id']} height crushed")


if __name__ == "__main__":
    unittest.main()
