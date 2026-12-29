# Scoring Rubric — `browser-grid-spanning-tracks-22719` (Order #22719 / Bid #87409)

100% executable via `tests/runner.py` and `verify.py`, covering **Code Quality**, **Test Quality**, **Modification Scope**, and **Code Style** plus 9 hard blocking criteria (`BLOCKING.md`).

| Dimension | Weight | Executable Check | Pass Threshold |
| :--- | ---: | :--- | :--- |
| **1. Test Quality & Functional Correctness** | **60%** | 8/8 baseline smoke + **42/42** hidden Grid scenarios (`core` 18 [55%], `edge` 18 [35%], `legacy` 6 [10%]) audited by independent invariant oracle (`tests/oracle.py`) + **10/10** semantic mutation kill gate (`tests/mutation.json`) + determinism | 42/42 PASS, 8/8 baseline PASS, 0 blockers, 10/10 mutants killed |
| **2. Code Quality** | **15%** | AST audit (`evaluate_code_quality`): stdlib-only imports, zero bare `except:`, zero test cheat literals, modular decomposition (`>= 7` functions), zero stray debug prints | `>= 0.80` (reference: `1.00`) |
| **3. Modification Scope** | **15%** | Unified diff & workspace scope check (`evaluate_modification_scope`): single target `engine.py`, zero harness tampering, non-empty patch vs `starter/engine.py`, bounded line count (`<= 1200`), preserved `run(workload)` | `1.00` required |
| **4. Code Style & Standards** | **10%** | AST + lexical PEP 8 audit (`evaluate_code_style`): zero tabs, zero trailing whitespace, max line length `<= 140`, module docstring, zero unused imports, `from __future__ import annotations` | `>= 0.80` (reference: `1.00`) |

```bash
python3 verify.py --all --report-out evidence/report.json
bash tests/test.sh solution
```
