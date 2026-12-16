#!/usr/bin/env python3
"""Fail loudly when a tracked test imports a module that is not in the repo.

Why this exists: `tests/test_clarification_confirmation_repairs_20261103.py`
line 8 does `import test_mws_057_safety as rent`, and that helper was never
committed. The suite therefore looked healthy on the workstation (the file
existed on disk, untracked) while a fresh clone could not even collect it.
Collection errors are also easy to miss in a 24k-test run, so this check is a
plain, fast, deterministic gate.

Usage:
    python3 scripts/check_test_imports.py            # report + exit 1 if broken
    python3 scripts/check_test_imports.py --json     # machine-readable
"""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
# 测试用 monkeypatch.syspath_prepend(REPO / "test_tools") 把 test_tools 变成可
# import 的顶层包，所以解析本地模块时这三个目录都算搜索路径 —— 只认 tests/ 会把
# test_tools 里存在的 helper 误报成"丢失"。
LOCAL_ROOTS = [ROOT / "tests", ROOT / "test_tools", SRC]


def tracked_tests() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z", "tests"], cwd=ROOT, capture_output=True, text=True)
    return [ROOT / p for p in out.stdout.split("\0") if p.endswith(".py")]


def local_module_names() -> set[str]:
    """Top-level importable names inside tests/ (helpers) plus packages."""
    names: set[str] = set()
    tdir = ROOT / "tests"
    for p in tdir.rglob("*.py"):
        rel = p.relative_to(tdir)
        parts = list(rel.parts)
        if parts[-1] == "__init__.py":
            names.add(".".join(parts[:-1]))
        else:
            names.add(".".join(parts[:-1] + [rel.stem]))
    for p in SRC.rglob("*.py"):
        rel = p.relative_to(SRC)
        parts = list(rel.parts)
        if parts[-1] == "__init__.py":
            names.add(".".join(parts[:-1]))
        else:
            names.add(".".join(parts[:-1] + [rel.stem]))
    return {n for n in names if n}


def stdlib_or_third_party(name: str) -> bool:
    try:
        import importlib.util
        if importlib.util.find_spec(name.split(".")[0]) is not None:
            return True
    except Exception:
        pass
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    available = local_module_names()
    broken: list[dict] = []
    for path in tracked_tests():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            broken.append({"file": str(path.relative_to(ROOT)), "missing": f"<语法错误: {exc}>"})
            continue
        for node in ast.walk(tree):
            mods: list[str] = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                mods = [node.module]
            for mod in mods:
                if mod in available or mod.startswith("mobile_world."):
                    if mod in available:
                        continue
                    continue
                if mod in available:
                    continue
                # 只关心"看起来是本项目内部模块"的 import：tests 里的裸名 helper
                # 或 mobile_world.* 子模块
                head = mod.split(".")[0]
                looks_local = (ROOT / "tests" / (mod.replace(".", "/") + ".py")).exists() is False and (
                    (ROOT / "tests" / (mod.replace(".", "/"))).is_dir() or "." not in mod
                )
                if not looks_local:
                    continue
                rel = mod.replace(".", "/")
                if any((base / (rel + ".py")).is_file() for base in LOCAL_ROOTS):
                    continue
                if any((base / rel).is_dir() for base in LOCAL_ROOTS):
                    continue
                # 仓库根本身也在 sys.path 上：`import test_tools.xxx` 走的是命名空间
                # 包，test_tools 不是 LOCAL_ROOTS 里的"根"而是根下的一个包目录。
                if (ROOT / rel).is_dir() or (ROOT / (rel + ".py")).is_file():
                    continue
                if stdlib_or_third_party(mod):
                    continue
                broken.append({"file": str(path.relative_to(ROOT)), "missing": mod})

    if args.json:
        print(json.dumps(broken, indent=1))
    else:
        uniq = sorted({b["missing"] for b in broken})
        print(f"被跟踪测试引用但仓库里不存在的本地模块: {len(uniq)} 个")
        for m in uniq:
            users = sorted({b["file"] for b in broken if b["missing"] == m})
            print(f"  {m}  ← 被 {len(users)} 个测试引用")
            for u in users[:3]:
                print(f"        {u}")
        if not broken:
            print("  无")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
