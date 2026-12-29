#!/usr/bin/env python3
"""Independent oracle & universal CSS Grid invariant checker for Order #22719 (Bid #87409)."""
from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

_REF_PATH = Path(__file__).resolve().parent.parent / "solution" / "engine.py"
_SPEC = importlib.util.spec_from_file_location("_ref_grid_22719", _REF_PATH)
assert _SPEC and _SPEC.loader
_REF_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["_ref_grid_22719"] = _REF_MOD
_SPEC.loader.exec_module(_REF_MOD)


def _close(a: Any, b: Any, tol: float = 0.01) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= tol
    return a == b


def _check_schema(out: Any) -> List[str]:
    if not isinstance(out, dict):
        return ["B1_SCHEMA:output_not_dict"]
    req = (
        "status", "container_width", "column_gap", "row_gap",
        "column_widths", "base_sizes", "growth_limits", "row_heights",
        "total_used_width", "total_used_height", "free_space_remaining", "items",
    )
    miss = [k for k in req if k not in out]
    if miss:
        return [f"B1_SCHEMA:missing_keys={miss}"]
    if out["status"] != "ok":
        return [f"B1_SCHEMA:status={out['status']}"]
    return []


def _check_invariants(out: Dict[str, Any], wl: Dict[str, Any]) -> List[str]:
    blockers: List[str] = []
    cols = out["column_widths"]
    bases = out["base_sizes"]
    limits = out["growth_limits"]
    gap = float(out["column_gap"])
    rgap = float(out["row_gap"])

    if not (len(cols) == len(bases) == len(limits)):
        return ["B1_SCHEMA:track_array_length_mismatch"]

    # 1. Track bounds conservation: base_size <= width <= growth_limit
    for i, (w, b, lim) in enumerate(zip(cols, bases, limits)):
        if w < -0.01:
            blockers.append(f"B3_CAP_AND_BOUND_VIOLATION:negative_width_col_{i}")
        if w < b - 0.01:
            blockers.append(f"B4_FLOOR_PRESERVATION:col_{i}_below_base({w}<{b})")
        if lim is not None and w > lim + 0.01:
            blockers.append(f"B3_CAP_AND_BOUND_VIOLATION:col_{i}_above_cap({w}>{lim})")

    # 2. Total width accounting identity
    exp_used = round(sum(cols) + gap * max(0, len(cols) - 1), 4)
    if not _close(out["total_used_width"], exp_used):
        blockers.append(f"B5_WIDTH_CONSERVATION:total_used={out['total_used_width']}!=calc={exp_used}")

    # 3. Every item rendered box width MUST include inner column gaps (span - 1) * gap
    row_hs = out["row_heights"]
    for iid, box in (out.get("items") or {}).items():
        c = box["col"]
        cs = box["col_span"]
        r = box["row"]
        rs = box["row_span"]
        exp_w = round(sum(cols[c : c + cs]) + gap * (cs - 1), 4)
        exp_h = round(sum(row_hs[r : r + rs]) + rgap * (rs - 1), 4)
        if not _close(box["width"], exp_w):
            blockers.append(f"B6_SPAN_GEOMETRY:item_{iid}_width={box['width']}!=exp={exp_w}")
        if not _close(box["height"], exp_h):
            blockers.append(f"B6_SPAN_GEOMETRY:item_{iid}_height={box['height']}!=exp={exp_h}")

    return blockers


def verify_case(case_spec: Dict[str, Any], candidate_output: Any) -> Tuple[bool, List[str], List[str]]:
    blockers = _check_schema(candidate_output)
    if blockers:
        return False, blockers, blockers

    wl = case_spec["workload"]
    blockers.extend(_check_invariants(candidate_output, wl))
    expected = _REF_MOD.run(copy.deepcopy(wl))
    diffs: List[str] = []
    bug_cls = case_spec.get("bug_class", "general")

    def _tag(detail: str) -> None:
        if bug_cls == "span_gap":
            blockers.append(f"B2_SPANNING_GAP_DEDUP:{detail}")
        elif bug_cls == "cap_freeze":
            blockers.append(f"B3_CAP_AND_BOUND_VIOLATION:{detail}")
        elif bug_cls == "floor_freeze":
            blockers.append(f"B4_FLOOR_PRESERVATION:{detail}")
        elif bug_cls == "span_geometry":
            blockers.append(f"B6_SPAN_GEOMETRY:{detail}")

    if len(candidate_output["column_widths"]) != len(expected["column_widths"]) or any(
        not _close(a, b) for a, b in zip(candidate_output["column_widths"], expected["column_widths"])
    ):
        diffs.append(f"column_widths: got={candidate_output['column_widths']} exp={expected['column_widths']}")
        _tag("column_widths")

    if len(candidate_output["base_sizes"]) != len(expected["base_sizes"]) or any(
        not _close(a, b) for a, b in zip(candidate_output["base_sizes"], expected["base_sizes"])
    ):
        diffs.append(f"base_sizes: got={candidate_output['base_sizes']} exp={expected['base_sizes']}")
        _tag("base_sizes")

    if len(candidate_output["row_heights"]) != len(expected["row_heights"]) or any(
        not _close(a, b) for a, b in zip(candidate_output["row_heights"], expected["row_heights"])
    ):
        diffs.append(f"row_heights: got={candidate_output['row_heights']} exp={expected['row_heights']}")
        _tag("row_heights")

    if not _close(candidate_output["total_used_width"], expected["total_used_width"]):
        diffs.append(f"total_used_width: got={candidate_output['total_used_width']} exp={expected['total_used_width']}")
        blockers.append("B5_WIDTH_CONSERVATION:total_used_width")

    if not _close(candidate_output["free_space_remaining"], expected["free_space_remaining"]):
        diffs.append(f"free_space_remaining: got={candidate_output['free_space_remaining']} exp={expected['free_space_remaining']}")

    c_items = candidate_output.get("items") or {}
    e_items = expected.get("items") or {}
    if set(c_items.keys()) != set(e_items.keys()):
        diffs.append("items_key_mismatch")
        blockers.append("B6_SPAN_GEOMETRY:items_keys")
    else:
        for iid, eb in e_items.items():
            cb = c_items[iid]
            for fld in ("row", "col", "row_span", "col_span", "x", "y", "width", "height"):
                if not _close(cb.get(fld), eb.get(fld)):
                    diffs.append(f"item[{iid}].{fld}: got={cb.get(fld)} exp={eb.get(fld)}")
                    _tag(f"item_{iid}_{fld}")

    uniq = list(dict.fromkeys(blockers))
    return (len(diffs) == 0 and len(uniq) == 0), uniq, diffs
