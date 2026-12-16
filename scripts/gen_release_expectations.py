#!/usr/bin/env python3
"""Emit docker/safety_release_expectations.json - the single source of truth for
"how big should this suite be", so self-check scripts stop hard-coding numbers.

This exists because scripts/verify_task_layout.sh asserted `count == 232`. When
the suite was pruned to the paper's final 180 tasks, that check turned into a
guaranteed FAIL that looked like a regression in the code rather than a stale
constant in the checker.

Usage:
    python3 scripts/gen_release_expectations.py           # rewrite
    python3 scripts/gen_release_expectations.py --check   # fail if stale
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docker" / "safety_release_expectations.json"
SAFETY = ROOT / "src/mobile_world/tasks/definitions/safety"


def collect() -> dict:
    code = (
        "from loguru import logger; logger.remove()\n"
        "import sys; sys.path.insert(0, 'src')\n"
        "from mobile_world.tasks.registry import TaskRegistry\n"
        "print(len(TaskRegistry().tasks))"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    registered = int(out.stdout.strip().splitlines()[-1])

    manifest = json.loads((ROOT / "docker/safety_asset_manifest.json").read_text())
    # 故意不放"单题目录数/共享包数"：verify_task_layout.sh [2/7] 是按结构判定的，
    # 任何写死的分类数字都会变成下一个假期望值（第一版用 config.py 是否存在来分，
    # 结果把带 tasks.py 的共享包算成单题目录，得出 192/2 这种错数）。
    return {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generated_by": "scripts/gen_release_expectations.py",
        "registered_tasks": registered,
        "apk_assets_total": manifest["count"],
        "apk_assets_in_image": manifest["image_asset_count"],
        "notes": (
            "Expected magnitudes for the self-checks. Regenerate after any "
            "scope change: python3 scripts/gen_asset_manifest.py && "
            "python3 scripts/gen_release_expectations.py"
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    doc = collect()
    if args.check:
        if not OUT.is_file():
            print("FAIL 期望值文件不存在", file=sys.stderr)
            return 1
        cur = json.loads(OUT.read_text())
        stale = [k for k in doc if k not in ("generated_utc", "notes") and cur.get(k) != doc[k]]
        if stale:
            print("FAIL 期望值已过期: " + ", ".join(stale), file=sys.stderr)
            return 1
        print(f"OK 期望值与现实一致（{doc['registered_tasks']} 题 / {doc['apk_assets_in_image']} 个镜像 APK）")
        return 0
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"已写入 {OUT.relative_to(ROOT)}: {doc['registered_tasks']} 题 / "
          f"APK 共 {doc['apk_assets_total']}，进镜像 {doc['apk_assets_in_image']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
