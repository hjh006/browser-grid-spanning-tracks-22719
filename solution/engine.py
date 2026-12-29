#!/usr/bin/env python3
"""Deterministic Browser CSS Grid Layout Engine: Spanning-Item Intrinsic Sizing,
Gap Deduplication, Iterative Cap-Freeze Track Redistribution & Auto-Placement.

Reference implementation for ClawHunt Order #22719 (Bid #87409 · B6 Bug Fixing · Browser Engine · Expert).
Pure Python 3.12 standard library only.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

EPS = 1e-9


@dataclass
class TrackSpec:
    index: int
    min_size: float = 0.0
    max_size: Optional[float] = None  # None = unbounded (+inf)
    fr: float = 0.0
    intrinsic_min: bool = True
    intrinsic_max: bool = False


@dataclass
class GridItem:
    item_id: str
    col_start: Optional[int]
    row_start: Optional[int]
    col_span: int
    row_span: int
    min_content: float
    max_content: float
    height: float


@dataclass
class PlacedItem:
    item: GridItem
    row: int
    col: int


def _round4(val: float) -> float:
    out = round(float(val), 4)
    return 0.0 if abs(out) < 1e-9 else out


def _parse_track(idx: int, raw: Dict[str, Any]) -> TrackSpec:
    kind = str(raw.get("kind") or "").lower().strip()
    if kind == "fixed":
        px = float(raw["px"])
        return TrackSpec(index=idx, min_size=px, max_size=px, fr=0.0, intrinsic_min=False, intrinsic_max=False)
    if kind == "fr":
        fr_val = float(raw.get("fr", 1.0))
        min_s = float(raw.get("min_size", 0.0))
        max_s = None if raw.get("max_size") is None else float(raw["max_size"])
        return TrackSpec(
            index=idx,
            min_size=min_s,
            max_size=max_s,
            fr=fr_val,
            intrinsic_min=bool(raw.get("intrinsic_min", True)),
            intrinsic_max=bool(raw.get("intrinsic_max", False)),
        )
    if kind == "auto":
        min_s = float(raw.get("min_size", 0.0))
        max_s = None if raw.get("max_size") is None else float(raw["max_size"])
        return TrackSpec(index=idx, min_size=min_s, max_size=max_s, fr=0.0, intrinsic_min=True, intrinsic_max=True)

    # Generic / minmax dict spec
    min_s = float(raw.get("min_size", raw.get("px", 0.0)))
    max_raw = raw.get("max_size")
    max_s: Optional[float] = None if (max_raw is None or str(max_raw).lower() == "inf") else float(max_raw)
    fr_val = float(raw.get("fr", 0.0))
    if "px" in raw and "max_size" not in raw and fr_val == 0.0:
        max_s = min_s
    default_imin = (max_s is None or max_s > min_s) if "px" not in raw else False
    default_imax = (fr_val == 0.0 and "px" not in raw and max_s != min_s)
    return TrackSpec(
        index=idx,
        min_size=max(0.0, min_s),
        max_size=None if max_s is None else max(0.0, max_s),
        fr=max(0.0, fr_val),
        intrinsic_min=bool(raw.get("intrinsic_min", default_imin)),
        intrinsic_max=bool(raw.get("intrinsic_max", default_imax)),
    )


def _parse_item(raw: Dict[str, Any]) -> GridItem:
    min_c = max(0.0, float(raw.get("min_content", 0.0)))
    max_c = max(min_c, float(raw.get("max_content", min_c)))
    return GridItem(
        item_id=str(raw["id"]),
        col_start=None if raw.get("col_start") is None else int(raw["col_start"]),
        row_start=None if raw.get("row_start") is None else int(raw["row_start"]),
        col_span=max(1, int(raw.get("col_span", 1))),
        row_span=max(1, int(raw.get("row_span", 1))),
        min_content=min_c,
        max_content=max_c,
        height=max(0.0, float(raw.get("height", 20.0))),
    )


def _place_items(
    items: List[GridItem],
    tracks: List[TrackSpec],
    dense: bool,
) -> Tuple[List[PlacedItem], int]:
    """Place grid items deterministically (explicit -> row-locked -> auto-placed)."""
    occupied: Set[Tuple[int, int]] = set()
    placed: List[PlacedItem] = []

    def _ensure_cols(needed: int) -> None:
        while len(tracks) < needed:
            tracks.append(TrackSpec(index=len(tracks), min_size=0.0, max_size=None, fr=0.0, intrinsic_min=True, intrinsic_max=True))

    def _fits(r: int, c: int, rs: int, cs: int) -> bool:
        if c + cs > len(tracks):
            return False
        for rr in range(r, r + rs):
            for cc in range(c, c + cs):
                if (rr, cc) in occupied:
                    return False
        return True

    def _occupy(r: int, c: int, rs: int, cs: int) -> None:
        for rr in range(r, r + rs):
            for cc in range(c, c + cs):
                occupied.add((rr, cc))

    # Pass 1: explicit both row and col
    deferred: List[GridItem] = []
    for it in items:
        if it.row_start is not None and it.col_start is not None:
            _ensure_cols(it.col_start + it.col_span)
            _occupy(it.row_start, it.col_start, it.row_span, it.col_span)
            placed.append(PlacedItem(item=it, row=it.row_start, col=it.col_start))
        else:
            deferred.append(it)

    # Pass 2: explicit row only
    auto_items: List[GridItem] = []
    for it in deferred:
        if it.row_start is not None:
            _ensure_cols(it.col_span)
            c = 0
            while not _fits(it.row_start, c, it.row_span, it.col_span):
                c += 1
                if c + it.col_span > len(tracks):
                    _ensure_cols(c + it.col_span)
            _occupy(it.row_start, c, it.row_span, it.col_span)
            placed.append(PlacedItem(item=it, row=it.row_start, col=c))
        else:
            auto_items.append(it)

    # Pass 3: explicit col only or fully auto
    cursor_r, cursor_c = 0, 0
    for it in auto_items:
        if it.col_start is not None:
            _ensure_cols(it.col_start + it.col_span)
            r = 0 if dense else cursor_r
            while not _fits(r, it.col_start, it.row_span, it.col_span):
                r += 1
            _occupy(r, it.col_start, it.row_span, it.col_span)
            placed.append(PlacedItem(item=it, row=r, col=it.col_start))
            if not dense:
                cursor_r, cursor_c = r, it.col_start + it.col_span
                if cursor_c >= len(tracks):
                    cursor_r += 1
                    cursor_c = 0
        else:
            _ensure_cols(it.col_span)
            r, c = (0, 0) if dense else (cursor_r, cursor_c)
            while True:
                if c + it.col_span > len(tracks):
                    r += 1
                    c = 0
                if _fits(r, c, it.row_span, it.col_span):
                    break
                c += 1
            _occupy(r, c, it.row_span, it.col_span)
            placed.append(PlacedItem(item=it, row=r, col=c))
            if not dense:
                cursor_r, cursor_c = r, c + it.col_span
                if cursor_c >= len(tracks):
                    cursor_r += 1
                    cursor_c = 0

    num_rows = max((p.row + p.item.row_span for p in placed), default=0)
    return placed, num_rows


def _distribute_waterfill(
    values: List[float],
    limits: List[float],
    indices: List[int],
    extra: float,
) -> float:
    """Distribute `extra` width equally across `indices`, iteratively freezing any track hitting `limits[i]`.

    Returns any unallocated remainder if all tracks in `indices` hit their limits.
    """
    rem = extra
    active = [i for i in indices if values[i] + EPS < limits[i]]
    while rem > EPS and active:
        share = rem / len(active)
        hit = [i for i in active if values[i] + share >= limits[i] - EPS]
        if hit:
            for i in hit:
                rem -= max(0.0, limits[i] - values[i])
                values[i] = limits[i]
            active = [i for i in active if i not in hit]
        else:
            for i in active:
                values[i] += share
            rem = 0.0
            break
    return max(0.0, rem)


def _solve_column_tracks(
    tracks: List[TrackSpec],
    placed: List[PlacedItem],
    container_width: float,
    column_gap: float,
) -> Tuple[List[float], List[float], List[float]]:
    """CSS Grid Track Sizing Algorithm returning (final_widths, base_sizes, growth_limits)."""
    n = len(tracks)
    if n == 0:
        return [], [], []

    # Step 1: Initialize base sizes and growth limits (CSS Grid §11.4: min wins over max)
    base: List[float] = [t.min_size for t in tracks]
    limit: List[float] = [
        math.inf if t.max_size is None else max(t.min_size, t.max_size)
        for t in tracks
    ]

    # Step 2a: Single-column items (col_span == 1)
    max_targets: List[float] = list(base)
    for p in placed:
        if p.item.col_span != 1:
            continue
        c = p.col
        t = tracks[c]
        if t.intrinsic_min:
            base[c] = max(base[c], min(p.item.min_content, limit[c]))
        if t.intrinsic_max:
            max_targets[c] = max(max_targets[c], min(p.item.max_content, limit[c]))
        else:
            max_targets[c] = max(max_targets[c], base[c])

    # Step 2b: Spanning items (col_span > 1) sorted by increasing span count (CSS Grid §11.5)
    spanning = sorted([p for p in placed if p.item.col_span > 1], key=lambda x: (x.item.col_span, x.row, x.col))
    span_groups: Dict[int, List[PlacedItem]] = {}
    for p in spanning:
        span_groups.setdefault(p.item.col_span, []).append(p)

    for span in sorted(span_groups.keys()):
        group = span_groups[span]
        # Accumulate planned increases across items of equal span (CSS Grid §11.5.1)
        planned_base = list(base)
        for p in group:
            cols = list(range(p.col, p.col + span))
            # CRITICAL: subtract column_gap * (span - 1) ONCE via current_sum!
            spanned_gap = column_gap * (span - 1)
            current_sum = sum(base[c] for c in cols) + spanned_gap
            extra = max(0.0, p.item.min_content - current_sum)
            if extra <= EPS:
                continue

            # Prefer intrinsic_min tracks; if none have room, fall back to flexible tracks with room
            elig = [c for c in cols if tracks[c].intrinsic_min and base[c] + EPS < limit[c]]
            trial = list(base)
            rem = _distribute_waterfill(trial, limit, elig, extra)
            if rem > EPS:
                flex_elig = [c for c in cols if tracks[c].fr > 0.0 and c not in elig and trial[c] + EPS < limit[c]]
                _distribute_waterfill(trial, limit, flex_elig, rem)
            for c in cols:
                planned_base[c] = max(planned_base[c], trial[c])
        base = planned_base

        # Max-content contributions for spanning items onto intrinsic_max tracks
        for c in range(n):
            max_targets[c] = max(max_targets[c], base[c])
        planned_max = list(max_targets)
        for p in group:
            cols = list(range(p.col, p.col + span))
            spanned_gap = column_gap * (span - 1)
            current_sum = sum(max_targets[c] for c in cols) + spanned_gap
            extra = max(0.0, p.item.max_content - current_sum)
            if extra <= EPS:
                continue
            elig_max = [c for c in cols if tracks[c].intrinsic_max and max_targets[c] + EPS < limit[c]]
            trial_m = list(max_targets)
            _distribute_waterfill(trial_m, limit, elig_max, extra)
            for c in cols:
                planned_max[c] = max(planned_max[c], trial_m[c])
        max_targets = planned_max

    # Step 3: Maximize non-flexible intrinsic_max tracks up to max_targets using available free space
    total_gap = column_gap * max(0, n - 1)
    avail = max(0.0, container_width - total_gap)
    widths = list(base)

    free_after_base = max(0.0, avail - sum(widths))
    if free_after_base > EPS:
        growable_non_flex = [i for i in range(n) if tracks[i].fr == 0.0 and tracks[i].intrinsic_max and widths[i] + EPS < max_targets[i]]
        if growable_non_flex:
            caps = [min(limit[i], max_targets[i]) for i in range(n)]
            _distribute_waterfill(widths, caps, growable_non_flex, free_after_base)

    # Step 4: Expand flexible (`fr`) tracks via iterative freeze algorithm (CSS Grid §11.7.1)
    # Handles BOTH min-base floor freezes AND max-size cap freezes with full remainder redistribution!
    flex_indices = [i for i in range(n) if tracks[i].fr > 0.0]
    if flex_indices:
        non_flex_used = sum(widths[i] for i in range(n) if tracks[i].fr == 0.0)
        flex_avail = max(0.0, avail - non_flex_used)
        frozen: Set[int] = set()
        flex_widths: Dict[int, float] = {i: widths[i] for i in flex_indices}

        while True:
            unfrozen = [i for i in flex_indices if i not in frozen]
            if not unfrozen:
                break
            used_frozen = sum(flex_widths[i] for i in flex_indices if i in frozen)
            rem_space = max(0.0, flex_avail - used_frozen)
            total_fr = sum(tracks[i].fr for i in unfrozen)
            denom = max(1.0, total_fr)  # CSS Grid §11.7.1: sum(fr) < 1 consumes only fraction of space

            hyp: Dict[int, float] = {i: rem_space * (tracks[i].fr / denom) for i in unfrozen}
            floor_viol = [i for i in unfrozen if hyp[i] < widths[i] - EPS]
            cap_viol = [i for i in unfrozen if hyp[i] > limit[i] + EPS]

            if not floor_viol and not cap_viol:
                for i in unfrozen:
                    flex_widths[i] = hyp[i]
                break

            # W3C CSS Flexbox §9.7 / CSS Grid §11.7.1: when both floor and cap violations
            # occur in the same pass, freeze ONLY the guaranteed-active side determined by
            # the sign of total clamped violation V = sum(clamp(hyp[i]) - hyp[i]).
            if floor_viol and cap_viol:
                total_violation = sum(widths[i] - hyp[i] for i in floor_viol) + sum(limit[i] - hyp[i] for i in cap_viol)
                if total_violation > EPS:
                    freeze_floor, freeze_cap = True, False
                elif total_violation < -EPS:
                    rem_after_cap = max(0.0, rem_space - sum(limit[i] for i in cap_viol))
                    fr_after_cap = total_fr - sum(tracks[i].fr for i in cap_viol)
                    fr_unit_before = rem_space / denom
                    fr_unit_after = rem_after_cap / max(1.0, fr_after_cap) if fr_after_cap > EPS else math.inf
                    if fr_unit_after >= fr_unit_before - EPS:
                        freeze_floor, freeze_cap = False, True
                    else:
                        freeze_floor, freeze_cap = True, False
                else:
                    freeze_floor, freeze_cap = True, True
            else:
                freeze_floor = bool(floor_viol)
                freeze_cap = bool(cap_viol)

            if freeze_floor:
                for i in floor_viol:
                    flex_widths[i] = widths[i]
                    frozen.add(i)
            if freeze_cap:
                for i in cap_viol:
                    flex_widths[i] = limit[i]
                    frozen.add(i)

        for i in flex_indices:
            widths[i] = flex_widths[i]

    return [_round4(w) for w in widths], [_round4(b) for b in base], [
        None if math.isinf(l) else _round4(l) for l in limit
    ]


def _solve_rows(placed: List[PlacedItem], num_rows: int, row_gap: float) -> List[float]:
    if num_rows == 0:
        return []
    heights = [0.0] * num_rows
    for p in placed:
        if p.item.row_span == 1:
            heights[p.row] = max(heights[p.row], p.item.height)
    for p in sorted([x for x in placed if x.item.row_span > 1], key=lambda x: x.item.row_span):
        rows = list(range(p.row, p.row + p.item.row_span))
        cur = sum(heights[r] for r in rows) + row_gap * (p.item.row_span - 1)
        extra = max(0.0, p.item.height - cur)
        if extra > EPS:
            add = extra / len(rows)
            for r in rows:
                heights[r] += add
    return [_round4(h) for h in heights]


def run(workload: Dict[str, Any]) -> Dict[str, Any]:
    """Solve deterministic CSS Grid column/row track sizing and item placement."""
    wl = copy.deepcopy(workload)
    container_width = max(0.0, float(wl.get("container_width", 0.0)))
    column_gap = max(0.0, float(wl.get("column_gap", 0.0)))
    row_gap = max(0.0, float(wl.get("row_gap", 0.0)))
    dense = "dense" in str(wl.get("auto_flow", "row")).lower()

    tracks = [_parse_track(i, t) for i, t in enumerate(wl.get("columns") or [])]
    items = [_parse_item(it) for it in (wl.get("items") or [])]
    placed, num_rows = _place_items(items, tracks, dense=dense)

    col_widths, base_sizes, growth_limits = _solve_column_tracks(tracks, placed, container_width, column_gap)
    row_heights = _solve_rows(placed, num_rows, row_gap)

    col_x: List[float] = []
    cx = 0.0
    for idx, w in enumerate(col_widths):
        col_x.append(_round4(cx))
        cx += w + column_gap

    row_y: List[float] = []
    ry = 0.0
    for idx, h in enumerate(row_heights):
        row_y.append(_round4(ry))
        ry += h + row_gap

    boxes: Dict[str, Dict[str, Any]] = {}
    for p in placed:
        it = p.item
        w = sum(col_widths[p.col : p.col + it.col_span]) + column_gap * (it.col_span - 1)
        h = sum(row_heights[p.row : p.row + it.row_span]) + row_gap * (it.row_span - 1)
        boxes[it.item_id] = {
            "id": it.item_id,
            "row": p.row,
            "col": p.col,
            "row_span": it.row_span,
            "col_span": it.col_span,
            "x": col_x[p.col],
            "y": row_y[p.row],
            "width": _round4(w),
            "height": _round4(h),
        }

    total_used_w = _round4(sum(col_widths) + column_gap * max(0, len(col_widths) - 1))
    total_used_h = _round4(sum(row_heights) + row_gap * max(0, len(row_heights) - 1))

    return {
        "status": "ok",
        "container_width": _round4(container_width),
        "column_gap": _round4(column_gap),
        "row_gap": _round4(row_gap),
        "column_widths": col_widths,
        "base_sizes": base_sizes,
        "growth_limits": growth_limits,
        "row_heights": row_heights,
        "total_used_width": total_used_w,
        "total_used_height": total_used_h,
        "free_space_remaining": _round4(max(0.0, container_width - total_used_w)),
        "items": boxes,
    }


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python3 engine.py <workload.json>")
    with open(sys.argv[1], "r", encoding="utf-8") as fh:
        wl = json.load(fh)
    print(json.dumps(run(wl), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
