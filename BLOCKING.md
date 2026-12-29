# Hard Blocking Failure Definitions (`BLOCKING.md`) — Order #22719

| Blocker Code | Trigger Condition |
| :--- | :--- |
| `B0_LOAD_OR_CRASH` | `engine.py` missing, fails to import, lacks callable `run(workload)`, or raises unhandled exception. |
| `B1_SCHEMA` | Output is not a JSON `dict`, `status != "ok"`, missing required top-level key, or mismatched track array lengths. |
| `B2_SPANNING_GAP_DEDUP` | Spanning-item intrinsic sizing double-counts `column_gap * (col_span - 1)`, processes spans out of increasing `col_span` order, or fails cap-aware water-filling. |
| `B3_CAP_AND_BOUND_VIOLATION` | Negative track width, track exceeds `growth_limit`, or capped `fr` track fails to redistribute leftover free space to unfrozen tracks (e.g. `110 / gap=10 / cap=40` != `[40.0, 60.0]`). |
| `B4_FLOOR_PRESERVATION` | Track width crushed below its intrinsic `base_size` floor during flexible distribution. |
| `B5_WIDTH_CONSERVATION` | `total_used_width != sum(column_widths) + column_gap * max(0, len(column_widths) - 1)` or diverges from spec accounting. |
| `B6_SPAN_GEOMETRY` | Spanning item rendered `width`/`height` omits inner `(span - 1) * gap`, row-spanning height double-counts `row_gap`, or placement coordinates diverge. |
| `B7_DETERMINISM` | Repeated invocations on deep-copied identical inputs diverge. |
| `B8_STDLIB_AND_SCOPE` | Non-stdlib third-party imports, hardcoded test-case cheat literals, or tampering with test harness files. |
