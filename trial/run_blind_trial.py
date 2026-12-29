#!/usr/bin/env python3
"""Blind trial staging and scoring harness for Order #22719 (Bid #87409)."""
from __future__ import annotations

import argparse
import difflib
import shutil
import subprocess
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parent.parent
TRIAL_DIR = BENCH_ROOT / "trial"


def stage_blind_bundle(dest: Path) -> None:
    # Never replace or recursively remove caller-owned paths. Atomically create
    # a fresh private directory; existing files, directories and symlinks fail.
    try:
        dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise SystemExit(f"Refusing to overwrite existing staging path: {dest}") from exc
    shutil.copy2(BENCH_ROOT / "task.md", dest / "task.md")
    for fname in ("engine.py", "test_base.py", "sample.json", "SEED.txt", "README.md"):
        shutil.copy2(BENCH_ROOT / "starter" / fname, dest / fname)
    print(f"Staged clean blind-trial bundle at {dest}")


def score_trial() -> None:
    cand_engine = TRIAL_DIR / "engine.py"
    if not cand_engine.exists():
        raise SystemExit("No trial/engine.py found.")
    s_lines = (BENCH_ROOT / "starter" / "engine.py").read_text(encoding="utf-8").splitlines(keepends=True)
    t_lines = cand_engine.read_text(encoding="utf-8").splitlines(keepends=True)
    patch = "".join(difflib.unified_diff(s_lines, t_lines, fromfile="starter/engine.py", tofile="trial/engine.py"))
    (TRIAL_DIR / "answer.patch").write_text(patch, encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(BENCH_ROOT / "verify.py"), "--candidate", str(TRIAL_DIR)],
        capture_output=True,
        text=True,
    )
    (TRIAL_DIR / "replay.stdout").write_text(proc.stdout, encoding="utf-8")
    (TRIAL_DIR / "replay.stderr").write_text(proc.stderr, encoding="utf-8")
    (TRIAL_DIR / "replay.exit").write_text(f"{proc.returncode}\n", encoding="utf-8")
    (TRIAL_DIR / "review.json").write_text(proc.stdout, encoding="utf-8")
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    raise SystemExit(proc.returncode)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="")
    ap.add_argument("--score", action="store_true")
    args = ap.parse_args()
    if args.stage:
        stage_blind_bundle(Path(args.stage).absolute())
    elif args.score:
        score_trial()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
