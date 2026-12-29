# 修复网格排版在跨列项目参与后错误分配轨道宽度（Order #22719 / Bid #87409）

## Overview

You are given a deterministic Python 3.12 CSS Grid track-sizing engine (`starter/engine.py`) that passes all 8 baseline smoke tests in `starter/test_base.py`, but fails when spanning items (`col_span > 1`) participate in intrinsic track sizing and when flexible tracks hit their maximum size caps (`max_size`).

Fix all five track-sizing defects in **`engine.py`** (Python 3.12 standard library only) while preserving the `run(workload)` API, CLI interface, output schema, and all 8 baseline tests.

## Input / Output Contract

`run(workload: dict) -> dict` accepts:
- `container_width`: non-negative float (e.g. `110`)
- `column_gap`: non-negative float (default `0.0`, e.g. `10`)
- `row_gap`: non-negative float (default `0.0`)
- `auto_flow`: `"row"` (sparse, default) or `"row dense"` (dense backfilling)
- `columns`: list of column track definitions:
  - Shorthand `"kind": "fixed"` (`px`), `"kind": "fr"` (`fr`, optional `min_size`, `max_size`, `intrinsic_min`), `"kind": "auto"` (optional `min_size`, `max_size`), or generic dict `{min_size, max_size, fr, intrinsic_min, intrinsic_max}`.
  - `max_size: null` (or omitted) means unbounded (`+inf`). If numeric `min_size > max_size`, CSS Grid §11.4 applies: **`min_size` wins** (`effective_max = max(min_size, max_size)`).
- `items`: list of grid items `{id, col_start?, row_start?, col_span=1, row_span=1, min_content=0, max_content=min_content, height=20}`.

Returns:
```json
{
  "status": "ok",
  "container_width": 110.0,
  "column_gap": 10.0,
  "row_gap": 0.0,
  "column_widths": [40.0, 60.0],
  "base_sizes": [0.0, 0.0],
  "growth_limits": [40.0, null],
  "row_heights": [30.0],
  "total_used_width": 110.0,
  "total_used_height": 30.0,
  "free_space_remaining": 0.0,
  "items": {
    "a": {"id": "a", "row": 0, "col": 0, "row_span": 1, "col_span": 1, "x": 0.0, "y": 0.0, "width": 40.0, "height": 30.0}
  }
}
```

## Five Defects to Fix

### 1. Spanning-Item Minimum Content Sizing Double-Counts Column Gaps
- For a spanning item covering `span = col_span > 1` columns `cols = [c, ..., c + span - 1]`, the interior column gaps already supply `spanned_gap = column_gap * (span - 1)`.
- Extra intrinsic width needed from the tracks themselves MUST be computed as:
  `extra = max(0.0, item.min_content - (sum(base[c] for c in cols) + spanned_gap))` (and analogously for `max_content`).
- Column gaps MUST NEVER be double-counted into track widths.

### 2. Iterative Cap-Freeze Remainder Redistribution for Flexible (`fr`) Tracks
- Net available track width is `avail = max(0.0, container_width - column_gap * max(0, ncols - 1))`.
- Free space for flexible tracks (`fr > 0`) is `flex_avail = max(0.0, avail - sum(non_flex_widths))`.
- Canonical example: two equal-weight `1fr` tracks, `column_gap = 10`, `container_width = 110`, first track `max_size = 40`, second track unbounded → `avail = 100`, track 0 freezes at cap `40`, remaining `60` redistributes to track 1 → **`column_widths = [40.0, 60.0]`** (NOT `[40.0, 50.0]`).
- Multi-stage freezes (freezing track A causes track B to exceed its cap in the next pass) MUST iterate until no unfrozen flexible track violates its floor or cap.
- Per CSS Grid §11.7.1, if the sum of unfrozen `fr` weights `total_fr < 1.0`, divide by `max(1.0, total_fr)` so partial fractions consume only their proportional fraction of remaining space.

### 3. Floor-Freeze Protection of Intrinsic `base_size` During `fr` Distribution
- During iterative `fr` allocation, if an unfrozen track's hypothetical share `hyp[i] < base[i]`, that track MUST be frozen at its floor `base[i]` (never crushed below its minimum content/min_size), with remaining space redistributed among unfrozen tracks.
- When both floor and cap violations occur in the same iteration, follow W3C CSS Flexbox §9.7 / CSS Grid §11.7.1 equilibrium: freeze only the guaranteed-active side determined by the sign of total clamped violation `V = sum(clamp(hyp[i], base[i], limit[i]) - hyp[i])` so a track whose post-cap share lifts above its floor is never prematurely frozen.

### 4. Spanning-Item Ordering (CSS Grid §11.5) & Cap-Aware Water-Filling
- Spanning items MUST be grouped and processed in **increasing `col_span` order** (`span = 2`, then `span = 3`, ...), accumulating the maximum planned increase per track across equal-span items before committing.
- Distributing `extra` across eligible spanned tracks (`intrinsic_min` tracks with `base[c] < limit[c]`, falling back to `fr > 0` tracks if needed) MUST use iterative cap-respecting water-filling: if any track hits `limit[c]`, freeze it at `limit[c]` and redistribute the remaining overflow equally across the remaining uncapped spanned tracks.

### 5. Spanning Item Rendered Geometry & Row-Gap Deduction
- Rendered box width for a spanning item MUST equal `sum(col_widths[col : col + col_span]) + column_gap * (col_span - 1)`.
- Row-spanning height distribution (`row_span > 1`) MUST deduct `row_gap * (row_span - 1)` before distributing extra height across spanned rows, and rendered box height MUST include `row_gap * (row_span - 1)`.
- Round numeric outputs to 4 decimal places (`-0.0` normalized to `0.0`).

## Constraints
- Python 3.12 standard library only.
- Edit only `engine.py`.
- 100% deterministic across repeated invocations.
