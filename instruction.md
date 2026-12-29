# Instruction — `browser-grid-spanning-tracks-22719`

Fix all five CSS Grid track-sizing bugs in `/workspace/engine.py` per `task.md`:
1. Deduct `column_gap * (col_span - 1)` when computing spanning-item intrinsic `min_content` / `max_content` track increases.
2. Implement CSS Grid §11.7.1 iterative cap-freeze and floor-freeze remainder redistribution for flexible (`fr`) tracks (including `sum(fr) < 1.0` partial fill and the `width=110, gap=10, 1fr(max 40) + 1fr -> [40.0, 60.0]` invariant).
3. Group spanning items in increasing `col_span` order with cap-aware water-filling across uncapped spanned tracks.
4. Preserve `min_size` precedence when `min_size > max_size` and protect non-flex `intrinsic_max` growth within free space.
5. Include inner `(col_span - 1) * column_gap` and `(row_span - 1) * row_gap` in rendered item boxes and row-spanning height calculation.

Verify baseline tests via `python3 -m unittest test_base.py -v` and `python3 engine.py sample.json`. Use Python 3.12 stdlib only.
