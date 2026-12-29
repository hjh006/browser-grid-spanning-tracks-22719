#!/usr/bin/env python3
"""Starter CSS Grid Layout Engine (contains 5 realistic track-sizing bugs to fix).

ClawHunt Order #22719 (Bid #87409 · B6 Bug Fixing · Browser Engine · Expert).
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
    max_size: Optional[float] = None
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
        return TrackSpec(
            index=idx,
            min_size=float(raw.get("min_size", 0.0)),
            max_size=None if raw.get("max_size") is None else float(raw["max_size"]),
            fr=float(raw.get("fr", 1.0)),
            intrinsic_min=bool(raw.get("intrinsic_min", True)),
            intrinsic_max=bool(raw.get("intrinsic_max", False)),
        )
    if kind == "auto":
        return TrackSpec(
            index=idx,
            min_size=float(raw.get("min_size", 0.0)),
            max_size=None if raw.get("max_size") is None else float(raw["max_size"]),
            fr=0.0,
            intrinsic_min=True,
            intrinsic_max=True,
        )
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


def _place_items(items: List[GridItem], tracks: List[TrackSpec], dense: bool) -> Tuple[List[PlacedItem], int]:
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

    deferred: List[GridItem] = []
    for it in items:
        if it.row_start is not None and it.col_start is not None:
            _ensure_cols(it.col_start + it.col_span)
            _occupy(it.row_start, it.col_start, it.row_span, it.col_span)
            placed.append(PlacedItem(item=it, row=it.row_start, col=it.col_start))
        else:
            deferred.append(it)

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


def _solve_column_tracks(
    tracks: List[TrackSpec],
    placed: List[PlacedItem],
    container_width: float,
    column_gap: float,
) -> Tuple[List[float], List[float], List[float]]:
    n = len(tracks)
    if n == 0:
        return [], [], []

    base: List[float] = [t.min_size for t in tracks]
    limit: List[float] = [math.inf if t.max_size is None else max(t.min_size, t.max_size) for t in tracks]

    # Single-column items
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

    # BUG 1 & BUG 3: Spanning items do NOT subtract column_gap*(span-1), are not sorted by span,
    # and distribute naively without cap-aware water-filling!
    for p in placed:
        if p.item.col_span <= 1:
            continue
        cols = list(range(p.col, p.col + p.item.col_span))
        current_sum = sum(base[c] for c in cols)  # BUG 1: omits spanned_gap -> double-counts column gap!
        extra = max(0.0, p.item.min_content - current_sum)
        if extra > EPS:
            elig = [c for c in cols if tracks[c].intrinsic_min]
            if elig:
                share = extra / len(elig)
                for c in elig:
                    # BUG 3: clamps individually without redistributing capped overflow to uncapped siblings!
                    base[c] = min(limit[c], base[c] + share)

    total_gap = column_gap * max(0, n - 1)
    avail = max(0.0, container_width - total_gap)
    widths = list(base)

    # Non-flex auto growth
    free_after_base = max(0.0, avail - sum(widths))
    if free_after_base > EPS:
        grow = [i for i in range(n) if tracks[i].fr == 0.0 and tracks[i].intrinsic_max and widths[i] < max_targets[i]]
        if grow:
            share = free_after_base / len(grow)
            for i in grow:
                widths[i] = min(limit[i], max_targets[i], widths[i] + share)

    # BUG 2, BUG 4, BUG 5: Single-pass fr allocation!
    # - Drops leftover space when a track hits max_size (e.g. 110 / gap=10 / cap=40 gives [40, 50] instead of [40, 60]!)
    # - Overwrites base floor when hyp < base[i]
    # - Divides by sum(fr) even when sum(fr) < 1.0
    flex_indices = [i for i in range(n) if tracks[i].fr > 0.0]
    if flex_indices:
        non_flex_used = sum(widths[i] for i in range(n) if tracks[i].fr == 0.0)
        flex_avail = max(0.0, avail - non_flex_used)
        total_fr = sum(tracks[i].fr for i in flex_indices)
        for i in flex_indices:
            hyp = flex_avail * (tracks[i].fr / total_fr)
            widths[i] = min(limit[i], hyp)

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
    for p in placed:
        if p.item.row_span > 1:
            rows = list(range(p.row, p.row + p.item.row_span))
            cur = sum(heights[r] for r in rows)
            extra = max(0.0, p.item.height - cur)
            if extra > EPS:
                for r in rows:
                    heights[r] += extra / len(rows)
    return [_round4(h) for h in heights]


def run(workload: Dict[str, Any]) -> Dict[str, Any]:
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
    for w in col_widths:
        col_x.append(_round4(cx))
        cx += w + column_gap

    row_y: List[float] = []
    ry = 0.0
    for h in row_heights:
        row_y.append(_round4(ry))
        ry += h + row_gap

    boxes: Dict[str, Dict[str, Any]] = {}
    for p in placed:
        it = p.item
        # BUG 5b: omits inner column_gap * (col_span - 1) on spanning item rendered box width!
        w = sum(col_widths[p.col : p.col + it.col_span])
        h = sum(row_heights[p.row : p.row + it.row_span])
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
