# `browser-grid-spanning-tracks-22719` (ClawHunt Order #22719 · Bid #87409)

**选题**：《修复网格排版在跨列项目参与后错误分配轨道宽度》（B6 Bug Fixing · 浏览器引擎 · 专家 · `#13706`）  
**运行环境**：Python 3.12 纯标准库离线 Harbor v1.0 工程（`network = false`），Linux & Docker 离线复验。

## 仓库结构
- `task.toml`, `instruction.md`, `task.md`: 完整任务规范（含原标「两等权轨道、间距 10、总宽 110、首轨上限 40 → `[40.0, 60.0]`」及跨列最小内容去重列间距与封顶轨道剩余空间重分配）
- `environment/Dockerfile`, `ENVIRONMENT.md`: 离线 `python:3.12-slim` 容器
- `starter/`: 含 5 类典型网格排版缺陷的起始工程 `engine.py`、`sample.json`、`SEED.txt` 与 8 项基线测试 `test_base.py`
- `solution/`: 规范对齐参考解 `engine.py`、20 项自测 `test.py`、`answer.patch`、`solve.sh`、`notes.md`
- `tests/`: 独立不变量 Oracle (`oracle.py`)、42 项隐藏评测场景 (`cases.py`)、10 项语义变异体 (`mutation.json`)、四维可执行 Rubric 与 9 项阻断评测器 (`runner.py`)、Harbor 入口 (`test.sh`)
- `RUBRIC.md`, `BLOCKING.md`, `SOURCES.md`（含已确认的 MIT + AI 训练/评测/改写授权）, `verify.py`, `SHA256SUMS`
- `trial/`: 真实隔离强模型（Gemini Neon）盲测试跑产物、补丁、原始重放日志与独立判分报告
- `evidence/`: 宿主机 + 离线 Docker 容器双对照及变异测试实跑日志

## 一键复现命令

下方宿主机命令仅适用于已审查固定版本，不能作为不可信候选源码的沙箱。未知候选应使用 `ENVIRONMENT.md` 所述一次性离线隔离环境；`--stage` 只能使用新的目标目录，不会覆盖或删除已有目录。
```bash
python3 verify.py --all --report-out evidence/report.json
bash tests/test.sh solution
sha256sum -c SHA256SUMS
```
