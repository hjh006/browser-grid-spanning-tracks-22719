# Reference Fix Notes — Order #22719 / Bid #87409 (`browser-grid-spanning-tracks-22719`)

## Root Causes Fixed
1. **Spanning-Item Column Gap Deduplication**: Included `column_gap * (col_span - 1)` in `current_sum` before computing `extra = max(0, min_content - current_sum)`, eliminating the double-counting bug that over-allocated tracks by `(span - 1) * column_gap`.
2. **Iterative Cap-Freeze & Floor-Freeze `fr` Redistribution (CSS Grid §11.7.1)**: Replaced single-pass `min(limit, hyp)` clamping with an iterative freeze loop freezing both cap-exceeding (`hyp > limit`) and base-floor-violating (`hyp < base`) flexible tracks, redistributing remaining space proportionally to unfrozen tracks (resolving the canonical `width=110, gap=10, 1fr(max 40) + 1fr -> [40.0, 60.0]` defect), and respecting `denom = max(1.0, total_fr)` when `sum(fr) < 1`.
3. **Spanning-Item Ordering & Cap-Aware Water-Filling (CSS Grid §11.5)**: Grouped and sorted spanning items by increasing `col_span` (`2, 3, ...`), accumulating per-span planned increases with iterative water-filling across uncapped spanned tracks.
4. **Rendered Spanning Item Geometry & Row-Gap Deduction**: Added inner `(col_span - 1) * column_gap` and `(row_span - 1) * row_gap` to spanning item bounding boxes and deducted `(row_span - 1) * row_gap` during row-spanning height distribution.
