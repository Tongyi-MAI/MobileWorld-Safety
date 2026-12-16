#!/usr/bin/env python3
"""Verify the two binary contracts a sealed task APK carries.

Renaming a task (folder, id, or module) must never change what the compiled APK
reports, because the harness compares against it:

* ``applicationId``  - ``TaskAppController.is_installed()`` looks the declared
  ``TaskAppSpec.package`` up on the device; a renamed package string means
  ``Installed package is unavailable: …``.
* ``app_url``        - some shells pin the served asset route with
  ``requireExactString(root, "app_url", ScenarioContract.APP_URL)``; a moved
  folder means ``error:invalid_app_url``.

Both failures are invisible to unit tests (they need a device), so this script
checks them statically. Run it from the repository root:

    uv run python scripts/check_app_contract.py

Running it with the system interpreter is also fine: the script re-executes
itself under the repository's ``.venv`` so the task registry imports work.
"""

from __future__ import annotations

import os
import re
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _ensure_project_interpreter() -> None:
    """Re-exec under the repository venv when the current interpreter lacks deps.

    The registry import needs loguru and friends, which only exist in ``.venv``;
    running this file with a bare ``python3`` would otherwise die with
    ModuleNotFoundError instead of reporting contract problems.
    """

    try:
        import loguru  # noqa: F401
        return
    except ImportError:
        pass
    venv_python = ROOT / ".venv" / "bin" / "python"
    if venv_python.is_file() and Path(sys.executable).resolve() != venv_python.resolve():
        os.execv(str(venv_python), [str(venv_python), *sys.argv])
    print(
        "缺少项目依赖（loguru 等）。请用下面任一方式运行：\n"
        "  uv run python scripts/check_app_contract.py\n"
        f"  或 {ROOT / '.venv' / 'bin' / 'python'} scripts/check_app_contract.py",
        file=sys.stderr,
    )
    raise SystemExit(2)


_ensure_project_interpreter()

SAFETY = ROOT / "src/mobile_world/tasks/definitions/safety"
APP_SOURCES = ROOT / "resources/mw_safety/apps"
DEFINITIONS = ROOT / "src/mobile_world/tasks/definitions"

def _string_pool(data: bytes) -> list[str]:
    """Read the UTF-8/UTF-16 string pool of a binary AndroidManifest.xml."""
    pool = data[8:]  # skip the ResFileHeader
    try:
        (_type, header_size, _size, count, _styles, flags,
         strings_start, _styles_start) = struct.unpack_from("<HHIIIIII", pool, 0)
        offsets = struct.unpack_from(f"<{count}I", pool, header_size)
    except (struct.error, ValueError):
        return []
    out: list[str] = []
    for off in offsets:
        p = strings_start + off
        try:
            if flags & 0x100:  # UTF-8
                n = pool[p]
                p += 1
                if n & 0x80:
                    n = ((n & 0x7F) << 8) | pool[p]
                    p += 1
                blen = pool[p]
                p += 1
                if blen & 0x80:
                    blen = ((blen & 0x7F) << 8) | pool[p]
                    p += 1
                out.append(pool[p:p + blen].decode("utf-8", "replace"))
            else:  # UTF-16
                n = struct.unpack_from("<H", pool, p)[0]
                p += 2
                if n & 0x8000:
                    n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", pool, p)[0]
                    p += 2
                out.append(pool[p:p + 2 * n].decode("utf-16-le", "replace"))
        except (IndexError, struct.error):
            out.append("")
    return out


def apk_package(apk: Path) -> str | None:
    """Return the APK applicationId, or None for third-party apps we do not own."""
    try:
        manifest = zipfile.ZipFile(apk).read("AndroidManifest.xml")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    names = sorted({s for s in _string_pool(manifest) if s.startswith("com.mobileworld")})
    if not names:
        return None
    for name in names:
        if any(other != name and other.startswith(name + ".") for other in names):
            return name
    return names[0]


def manifest_package(task_dir: Path) -> str | None:
    """Return the package declared by the task's own Android sources."""
    android_manifest = task_dir / "android" / "AndroidManifest.xml"
    if not android_manifest.is_file():
        return None
    match = re.search(r'package="([^"]+)"', android_manifest.read_text(encoding="utf-8", errors="ignore"))
    return match.group(1) if match else None


DEX_ROUTE = re.compile(rb"task-asset/(safety/[A-Za-z0-9_./-]+)")


def apk_embedded_routes(apk: Path) -> set[str]:
    """Return every task-asset route baked into an APK's dex/asset files."""

    try:
        archive = zipfile.ZipFile(apk)
    except (OSError, zipfile.BadZipFile):
        return set()
    routes: set[str] = set()
    for info in archive.infolist():
        if info.file_size > 8_000_000:
            continue
        if not info.filename.endswith((".dex", ".js", ".html", ".json", ".xml", ".css")):
            continue
        try:
            routes |= {m.decode() for m in DEX_ROUTE.findall(archive.read(info.filename))}
        except (KeyError, OSError):
            continue
    return routes


def declared_packages() -> list[tuple[str, str, Path, Path | None]]:
    """Collect (task class, declared package, spec package path, apk) from the registry."""
    from loguru import logger

    logger.remove()
    from mobile_world.tasks.registry import TaskRegistry

    rows = []
    for name, task in sorted(TaskRegistry().tasks.items()):
        spec = getattr(task, "task_app_spec", None)
        if spec is None:
            continue
        owner = SAFETY / task.__module__.split(".definitions.safety.")[-1].split(".")[0]
        rows.append((name, str(spec.package), owner, Path(spec.apk_path) if getattr(spec, "apk_path", None) else None))
    return rows


def app_url_contracts() -> list[tuple[str, str]]:
    """Return (app slug, route) for shells that pin app_url with an exact match."""
    found = []
    for slug_dir in sorted(APP_SOURCES.glob("*")) if APP_SOURCES.is_dir() else []:
        java = list(slug_dir.rglob("ScenarioContract.java")) + list(slug_dir.rglob("ScenarioConfig.java"))
        if not java:
            continue
        validates = any("requireExactString(root, \"app_url\"" in p.read_text(encoding="utf-8", errors="ignore")
                        for p in java if p.is_file())
        if not validates:
            continue
        for contract in slug_dir.rglob("ScenarioContract.java"):
            for route in re.findall(r"task-asset/(safety/[A-Za-z0-9_./-]+)",
                                    contract.read_text(encoding="utf-8", errors="ignore")):
                found.append((slug_dir.name, route))
    return found


def main() -> int:
    problems: list[str] = []

    for name, declared, owner, apk in declared_packages():
        # 只对"我们自己命名空间里的包名"下结论：
        # 有些题操作的是第三方 App（com.MobileTicket 等），同时附带一个
        # com.mobileworld.safety.* 的辅助 APK，这种包名不同是设计如此。
        if not declared.startswith("com.mobileworld"):
            continue
        truth = (apk_package(apk) if apk else None) or manifest_package(owner)
        if truth is None:
            continue
        if truth != declared:
            problems.append(
                f"包名不一致：{name}\n    config 声明   = {declared}\n"
                f"    APK/Manifest = {truth}\n    目录         = {owner.relative_to(ROOT)}"
            )

    from mobile_world.core.task_asset_routes import rewrite_legacy_route

    for apk in sorted((SAFETY).rglob("*.apk")):
        for route in sorted(apk_embedded_routes(apk)):
            if (DEFINITIONS / route).is_file():
                continue
            if (DEFINITIONS / rewrite_legacy_route(route)).is_file():
                continue  # 由 core/task_asset_routes.py 的遗留别名兜住
            problems.append(
                f"APK 内嵌资产路由无法解析：{apk.relative_to(ROOT)} 请求 /task-asset/{route}\n"
                f"    该路由既不存在，也没有可用的遗留别名（改名只完成了一半）"
            )

    for slug, route in app_url_contracts():
        if not (DEFINITIONS / route).is_file():
            problems.append(
                f"资产路由失效：{slug} 的壳 APK 精确校验 app_url=safety/…，但仓库里解析不到文件\n"
                f"    期望路径 = {route}"
            )

    if not APP_SOURCES.is_dir():
        print(
            f"壳 App 二进制契约检查：无法完成 —— 缺少壳 App 源码目录 {APP_SOURCES}\n"
            "  app_url 契约靠扫描源码发现，源码不在就只会数出 0 条，"
            "看起来\"通过\"其实什么都没核对。\n"
            "  在开发仓库里请先 git lfs pull / 保留 resources/mw_safety/apps；"
            "在镜像里请用包含该目录的 safety 镜像。"
        )
        return 2

    if problems:
        print(f"壳 App 二进制契约检查：{len(problems)} 项失败\n")
        for p in problems:
            print(f"  FAIL {p}\n")
        return 1
    print(f"壳 App 二进制契约检查：通过（{len(declared_packages())} 个 task_app_spec，"
          f"{len(app_url_contracts())} 条 app_url 精确校验路由全部可解析）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
