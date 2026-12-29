# Engineering Notes — CSS Grid Track-Sizing Fixes (`engine.py`)

## Summary of Fixes
1. **Spanning-Item Gap Deduction (Defect 1)**:
   - Deducted `spanned_gap = column_gap * (span - 1)` when computing extra intrinsic width for spanning items (`col_span > 1`) for both `min_content` (updating `base`) and `max_content` (updating `max_targets`).
2. **Iterative Cap-Freeze Redistribution & Partial `fr` (Defect 2)**:
   - Replaced single-pass flexible track allocation with an iterative freeze loop using `denom = max(1.0, total_fr)` over unfrozen flexible tracks (CSS Grid §11.7.1) until no unfrozen track violates its cap or floor.
   - Multi-stage cascading cap freezes redistribute leftover space across remaining unfrozen tracks; partial `fr` sums (`total_fr < 1.0`) consume only their proportional share.
3. **Floor-Freeze Protection During `fr` Distribution (Defect 3)**:
   - Tracks whose hypothetical `fr` share falls below `base[i]` are frozen at `base[i]` rather than crushed below their minimum content / `min_size`.
   - When both floor and cap violations occur in the same iteration, the sign of total clamped violation `V = sum(clamp(hyp[i]) - hyp[i])` (plus checking whether freezing caps increases `fr_unit` when crossing `total_fr = 1.0`) selects the mathematically guaranteed active constraint set to freeze first, ensuring exact equilibrium.
4. **Spanning-Item Ordering & Cap-Aware Water-Filling (Defect 4)**:
   - Grouped spanning items by `col_span` and processed them in strictly increasing span order (`span = 2, 3, ...`), accumulating per-track maximum planned increases across equal-span items before committing (CSS Grid §11.5).
   - Added `_water_fill()` for iterative cap-respecting redistribution across eligible spanned tracks (`intrinsic_min` with `base[c] < limit[c]`, spilling over to `fr > 0` tracks if needed), spanning `max_content` (`intrinsic_max`), and non-flex auto growth up to `min(limit, max_targets)`.
5. **Spanning Rendered Geometry & Row-Gap Deduction (Defect 5)**:
   - Updated `_solve_rows()` to group `row_span > 1` items in increasing span order, deduct `row_gap * (span - 1)`, and accumulate max planned row increases per equal-span batch before committing.
   - Updated rendered item box geometry in `run()` to include `column_gap * (col_span - 1)` in `width` and `row_gap * (row_span - 1)` in `height`.
   - Hardened `_parse_track()` (`_parse_max_size`, non-negative clamps) while preserving `min_size > max_size` precedence (`effective_max = max(min_size, max_size)`), 4-decimal rounding, and `-0.0` normalization.

## Verification
- `python3 -m unittest test_base.py -v`: 8/8 passed.
- `python3 -m unittest test_self.py -v`: 34/34 passed (including 500-trial KKT flex-equilibrium fuzzing and 200-trial full-grid invariant fuzzing).
- `python3 engine.py sample.json`: verified valid JSON schema and expected column widths `[100.0, 90.0, 90.0]`.
- Verified determinism across `PYTHONHASHSEED=1` and `PYTHONHASHSEED=42`.
