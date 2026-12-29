#!/usr/bin/env python3
"""Deterministic CSS Grid Layout Engine (track sizing and placement).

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


def _parse_max_size(raw_val: Any) -> Optional[float]:
    if raw_val is None or str(raw_val).lower() == "inf":
        return None
    val = float(raw_val)
    if math.isinf(val):
        return None
    return max(0.0, val)


def _parse_track(idx: int, raw: Dict[str, Any]) -> TrackSpec:
    kind = str(raw.get("kind") or "").lower().strip()
    if kind == "fixed":
        px = max(0.0, float(raw.get("px", raw.get("min_size", 0.0))))
        return TrackSpec(index=idx, min_size=px, max_size=px, fr=0.0, intrinsic_min=False, intrinsic_max=False)
    if kind == "fr":
        return TrackSpec(
            index=idx,
            min_size=max(0.0, float(raw.get("min_size", 0.0))),
            max_size=_parse_max_size(raw.get("max_size")),
            fr=max(0.0, float(raw.get("fr", 1.0))),
            intrinsic_min=bool(raw.get("intrinsic_min", True)),
            intrinsic_max=bool(raw.get("intrinsic_max", False)),
        )
    if kind == "auto":
        return TrackSpec(
            index=idx,
            min_size=max(0.0, float(raw.get("min_size", 0.0))),
            max_size=_parse_max_size(raw.get("max_size")),
            fr=0.0,
            intrinsic_min=bool(raw.get("intrinsic_min", True)),
            intrinsic_max=bool(raw.get("intrinsic_max", True)),
        )
    min_s = max(0.0, float(raw.get("min_size", raw.get("px", 0.0))))
    max_s = _parse_max_size(raw.get("max_size"))
    fr_val = max(0.0, float(raw.get("fr", 0.0)))
    if "px" in raw and "max_size" not in raw and fr_val == 0.0:
        max_s = min_s
    default_imin = (max_s is None or max_s > min_s) if "px" not in raw else False
    default_imax = (fr_val == 0.0 and "px" not in raw and max_s != min_s)
    return TrackSpec(
        index=idx,
        min_size=min_s,
        max_size=max_s,
        fr=fr_val,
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


def _water_fill(
    extra: float,
    elig: List[int],
    current: List[float],
    limit: List[float],
) -> Tuple[Dict[int, float], float]:
    """Iteratively distribute `extra` equally across `elig` respecting `limit[c]`.

    Returns (increments_by_track, unallocated_remainder).
    """
    inc: Dict[int, float] = {}
    rem = extra
    active = [c for c in elig if current[c] + EPS < limit[c]]
    while rem > EPS and active:
        share = rem / len(active)
        capped = [c for c in active if current[c] + share >= limit[c]]
        if capped:
            for c in capped:
                gain = max(0.0, limit[c] - current[c])
                inc[c] = gain
                rem = max(0.0, rem - gain)
            capped_set = set(capped)
            active = [c for c in active if c not in capped_set]
        else:
            for c in active:
                inc[c] = share
            rem = 0.0
    return inc, rem


def _solve_column_tracks(
    tracks: List[TrackSpec],
    placed: List[PlacedItem],
    container_width: float,
    column_gap: float,
) -> Tuple[List[float], List[float], List[Optional[float]]]:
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

    # Group spanning items by col_span for CSS Grid §11.5 increasing-span processing.
    by_span: Dict[int, List[PlacedItem]] = {}
    for p in placed:
        if p.item.col_span > 1:
            by_span.setdefault(p.item.col_span, []).append(p)

    # Spanning-item min_content sizing (deducting spanned column gaps, cap-aware water-filling).
    for span in sorted(by_span):
        planned_inc = [0.0] * n
        spanned_gap = column_gap * (span - 1)
        for p in by_span[span]:
            cols = list(range(p.col, p.col + span))
            current_sum = sum(base[c] for c in cols) + spanned_gap
            extra = max(0.0, p.item.min_content - current_sum)
            if extra <= EPS:
                continue
            elig = [c for c in cols if tracks[c].intrinsic_min and base[c] + EPS < limit[c]]
            inc, rem = _water_fill(extra, elig, base, limit)
            if rem > EPS:
                elig_set = set(elig)
                fallback = [c for c in cols if tracks[c].fr > 0.0 and c not in elig_set and base[c] + EPS < limit[c]]
                if fallback:
                    fb_inc, _ = _water_fill(rem, fallback, base, limit)
                    for c, val in fb_inc.items():
                        inc[c] = inc.get(c, 0.0) + val
            for c, val in inc.items():
                if val > planned_inc[c]:
                    planned_inc[c] = val
        for c in range(n):
            if planned_inc[c] > 0.0:
                base[c] = min(limit[c], base[c] + planned_inc[c])

    # Keep max_targets >= base before spanning max_content sizing.
    for c in range(n):
        if base[c] > max_targets[c]:
            max_targets[c] = base[c]

    # Spanning-item max_content sizing (deducting spanned column gaps, cap-aware water-filling).
    for span in sorted(by_span):
        planned_inc = [0.0] * n
        spanned_gap = column_gap * (span - 1)
        for p in by_span[span]:
            cols = list(range(p.col, p.col + span))
            current_sum = sum(max_targets[c] for c in cols) + spanned_gap
            extra = max(0.0, p.item.max_content - current_sum)
            if extra <= EPS:
                continue
            elig = [c for c in cols if tracks[c].intrinsic_max and max_targets[c] + EPS < limit[c]]
            if elig:
                inc, _ = _water_fill(extra, elig, max_targets, limit)
                for c, val in inc.items():
                    if val > planned_inc[c]:
                        planned_inc[c] = val
        for c in range(n):
            if planned_inc[c] > 0.0:
                max_targets[c] = min(limit[c], max_targets[c] + planned_inc[c])

    total_gap = column_gap * max(0, n - 1)
    avail = max(0.0, container_width - total_gap)
    widths = list(base)

    # Non-flex auto growth up to min(limit, max_targets) with cap-aware water-filling.
    free_after_base = max(0.0, avail - sum(widths))
    if free_after_base > EPS:
        auto_caps = [min(limit[i], max_targets[i]) for i in range(n)]
        grow = [
            i
            for i in range(n)
            if tracks[i].fr == 0.0 and tracks[i].intrinsic_max and widths[i] + EPS < auto_caps[i]
        ]
        if grow:
            inc, _ = _water_fill(free_after_base, grow, widths, auto_caps)
            for i, val in inc.items():
                widths[i] = min(auto_caps[i], widths[i] + val)

    # Iterative cap-freeze & floor-freeze redistribution for flexible (fr > 0) tracks (CSS Grid §11.7.1).
    flex_indices = [i for i in range(n) if tracks[i].fr > 0.0]
    if flex_indices:
        non_flex_used = sum(widths[i] for i in range(n) if tracks[i].fr == 0.0)
        flex_avail = max(0.0, avail - non_flex_used)
        unfrozen: List[int] = list(flex_indices)
        frozen_sum = 0.0

        while unfrozen:
            rem = max(0.0, flex_avail - frozen_sum)
            total_fr = sum(tracks[i].fr for i in unfrozen)
            denom = max(1.0, total_fr)
            fr_unit = rem / denom

            hyp = {i: fr_unit * tracks[i].fr for i in unfrozen}
            floor_viol = [i for i in unfrozen if hyp[i] < base[i] - EPS]
            cap_viol = [i for i in unfrozen if hyp[i] > limit[i] + EPS]

            if not floor_viol and not cap_viol:
                for i in unfrozen:
                    widths[i] = min(limit[i], max(base[i], hyp[i]))
                break

            to_freeze: List[Tuple[int, float]]
            if floor_viol and not cap_viol:
                to_freeze = [(i, base[i]) for i in floor_viol]
            elif cap_viol and not floor_viol:
                to_freeze = [(i, limit[i]) for i in cap_viol]
            else:
                violation = sum(min(limit[i], max(base[i], hyp[i])) - hyp[i] for i in unfrozen)
                if total_fr <= 1.0 + EPS or violation > EPS:
                    to_freeze = [(i, base[i]) for i in floor_viol]
                elif violation < -EPS:
                    cap_set = set(cap_viol)
                    rem_after_cap = max(0.0, flex_avail - frozen_sum - sum(limit[i] for i in cap_viol))
                    fr_after_cap = sum(tracks[i].fr for i in unfrozen if i not in cap_set)
                    unit_after_cap = rem_after_cap / max(1.0, fr_after_cap) if fr_after_cap > 0.0 else 0.0
                    if unit_after_cap > fr_unit + EPS:
                        to_freeze = [(i, limit[i]) for i in cap_viol]
                    else:
                        to_freeze = [(i, base[i]) for i in floor_viol]
                else:
                    to_freeze = [(i, base[i]) for i in floor_viol] + [(i, limit[i]) for i in cap_viol]

            frozen_ids: Set[int] = set()
            for i, val in to_freeze:
                widths[i] = val
                frozen_sum += val
                frozen_ids.add(i)
            unfrozen = [i for i in unfrozen if i not in frozen_ids]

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

    by_span: Dict[int, List[PlacedItem]] = {}
    for p in placed:
        if p.item.row_span > 1:
            by_span.setdefault(p.item.row_span, []).append(p)

    for span in sorted(by_span):
        planned_inc = [0.0] * num_rows
        spanned_gap = row_gap * (span - 1)
        for p in by_span[span]:
            rows = range(p.row, p.row + span)
            cur = sum(heights[r] for r in rows) + spanned_gap
            extra = max(0.0, p.item.height - cur)
            if extra > EPS:
                share = extra / span
                for r in rows:
                    if share > planned_inc[r]:
                        planned_inc[r] = share
        for r in range(num_rows):
            heights[r] += planned_inc[r]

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
