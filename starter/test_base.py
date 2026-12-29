#!/usr/bin/env python3
"""Baseline smoke tests (8 cases) that both starter and reference solutions must pass."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

import engine


class TestBaselineSmoke(unittest.TestCase):
    def test_01_cli_sample_invocation(self) -> None:
        sample = Path(__file__).resolve().parent / "sample.json"
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "engine.py"), str(sample)],
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["column_widths"], [100.0, 90.0, 90.0])

    def test_02_equal_unbounded_fr_tracks_no_gap(self) -> None:
        wl = {"container_width": 300, "columns": [{"fr": 1}, {"fr": 1}, {"fr": 1}], "items": []}
        self.assertEqual(engine.run(wl)["column_widths"], [100.0, 100.0, 100.0])

    def test_03_weighted_fr_tracks_with_gap(self) -> None:
        wl = {"container_width": 320, "column_gap": 20, "columns": [{"fr": 1}, {"fr": 2}], "items": []}
        self.assertEqual(engine.run(wl)["column_widths"], [100.0, 200.0])

    def test_04_fixed_px_tracks(self) -> None:
        wl = {
            "container_width": 500,
            "column_gap": 10,
            "columns": [{"kind": "fixed", "px": 120}, {"kind": "fixed", "px": 80}],
            "items": [{"id": "x", "min_content": 50, "height": 40}],
        }
        out = engine.run(wl)
        self.assertEqual(out["column_widths"], [120.0, 80.0])
        self.assertEqual(out["items"]["x"]["width"], 120.0)

    def test_05_single_column_intrinsic_min_content(self) -> None:
        wl = {
            "container_width": 400,
            "columns": [{"kind": "auto"}, {"kind": "auto"}],
            "items": [
                {"id": "a", "col_start": 0, "row_start": 0, "min_content": 90, "max_content": 90, "height": 20},
                {"id": "b", "col_start": 1, "row_start": 0, "min_content": 60, "max_content": 60, "height": 20},
            ],
        }
        self.assertEqual(engine.run(wl)["column_widths"], [90.0, 60.0])

    def test_06_basic_row_major_auto_placement(self) -> None:
        wl = {
            "container_width": 200,
            "columns": [{"kind": "fixed", "px": 100}, {"kind": "fixed", "px": 100}],
            "items": [
                {"id": "i1", "height": 25},
                {"id": "i2", "height": 35},
                {"id": "i3", "height": 20},
            ],
        }
        out = engine.run(wl)
        self.assertEqual((out["items"]["i1"]["row"], out["items"]["i1"]["col"]), (0, 0))
        self.assertEqual((out["items"]["i2"]["row"], out["items"]["i2"]["col"]), (0, 1))
        self.assertEqual((out["items"]["i3"]["row"], out["items"]["i3"]["col"]), (1, 0))
        self.assertEqual(out["row_heights"], [35.0, 20.0])

    def test_07_mixed_fixed_and_unbounded_fr(self) -> None:
        wl = {
            "container_width": 500,
            "column_gap": 10,
            "columns": [{"kind": "fixed", "px": 100}, {"fr": 1}, {"fr": 3}],
            "items": [],
        }
        # avail = 500 - 20 = 480, flex_avail = 380 -> 95 and 285
        self.assertEqual(engine.run(wl)["column_widths"], [100.0, 95.0, 285.0])

    def test_08_empty_grid(self) -> None:
        out = engine.run({"container_width": 200, "columns": [], "items": []})
        self.assertEqual(out["column_widths"], [])
        self.assertEqual(out["items"], {})


if __name__ == "__main__":
    unittest.main()
