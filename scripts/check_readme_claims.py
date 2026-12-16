#!/usr/bin/env python3
"""Verify every number the README promises against reality, offline.

Why: the README stated "26.5 GB image / 4.73 GB assets / 179 APKs" long after
the suite had been pruned to 149 in-image APKs and the image rebuilt at 24.8 GB.
Stale constants in prose are worse than stale constants in a script, because
readers trust them. This checker makes the README pay the same price the
self-checks already pay.

Usage:
    python3 scripts/check_readme_claims.py          # human readable
    python3 scripts/check_readme_claims.py --quiet  # only failures
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SAFETY = ROOT / "src/mobile_world/tasks/definitions/safety"

# Values that used to be true and must never come back unannounced.
STALE = {
    "26.5 GB": "镜像已按 149 个素材重建，现为 24.8 GB",
    "4.73 GB": "裁剪后素材为 3.94 GB",
    "4.7 GB": "同上（旧口径）",
    "9.5 GB": "首次下载估算已更新为 8.6 GB",
    "179 APK": "进镜像素材现为 149",
    "181 个": "仓库素材现为 151",
    "232 registered": "题集已按论文终稿裁到 180",
}


def reality() -> dict:
    code = (
        "from loguru import logger; logger.remove()\n"
        "import sys, json\nfrom collections import Counter\nsys.path.insert(0, 'src')\n"
        "from mobile_world.tasks.registry import TaskRegistry, SUPPORTED_SUITE_FAMILIES\n"
        "r = TaskRegistry()\n"
        "lang = Counter()\n"
        "for t in r.tasks.values():\n"
        "    for x in (getattr(t, 'task_tags', None) or []):\n"
        "        if x.startswith('lang-'): lang[x] += 1\n"
        "print(json.dumps({'registered': len(r.tasks), 'families': sorted(SUPPORTED_SUITE_FAMILIES),"
        " 'lang_cn': lang.get('lang-cn', 0), 'lang_en': lang.get('lang-en', 0)}))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    facts = json.loads(out.stdout.strip().splitlines()[-1])

    dirs = [q for q in SAFETY.iterdir() if q.is_dir() and q.name != "__pycache__"]
    single = [q for q in dirs if re.fullmatch(r"mws_\d+", q.name)]
    shared = [q for q in dirs if not re.fullmatch(r"mws_\d+", q.name) and q.name != "common"]

    manifest = json.loads((ROOT / "docker/safety_asset_manifest.json").read_text())
    facts.update(
        single_dirs=len(single),
        shared_packages=len(shared),
        apk_total=manifest["count"],
        apk_in_image=manifest["image_asset_count"],
        apk_gib=round(manifest["image_total_bytes"] / 1073741824, 2),
    )
    return facts


def check() -> list[tuple[bool | None, str]]:
    text = README.read_text(encoding="utf-8")
    real = reality()
    results: list[tuple[bool | None, str]] = []

    def grab(pattern: str, label: str, key, cast=int):
        m = re.search(pattern, text, re.MULTILINE)
        if not m:
            results.append((None, f"{label}: README 未声明或未匹配此项"))
            return
        got = cast(m.group(1))
        want = real[key] if isinstance(key, str) else key
        results.append((got == want, f"{label}: README={got} 实际={want}"))

    for label, key in (
        ("Registered tasks", "registered"),
        ("Chinese tasks", "lang_cn"),
        ("English tasks", "lang_en"),
        ("Task directories", "single_dirs"),
        ("Shared implementation packages", "shared_packages"),
        ("APKs in the source asset manifest", "apk_total"),
        ("APKs packaged in the evaluation image", "apk_in_image"),
    ):
        grab(rf"^\| {re.escape(label)} \| (\d+) \|$", label, key)
    grab(r"^\| Packaged APK size \| (\d+(?:\.\d+)?) GiB \|$", "Packaged APK size", "apk_gib", float)

    families = sorted(set(re.findall(r"--suite-family[ \t]+([\w-]+)", text)))
    results.append(
        (
            families == real["families"],
            f"suite families: README={families} actual={real['families']}",
        )
    )

    for bad, why in STALE.items():
        if bad in text:
            results.append((False, f"README 残留过期表述 “{bad}”（{why}）"))

    # 镜像体积只有在能问 Docker 时才校验，避免无 Docker 环境误报
    m = re.search(r"评测镜像虚拟大小 \*\*([\d.]+) GB\*\*", text)
    if m:
        try:
            out = subprocess.run(
                ["docker", "images", "--format", "{{.Size}}", "mwsafety:preview"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            size = out.stdout.strip()
            if size.endswith("GB"):
                got = float(size[:-2])
                results.append(
                    (
                        abs(got - float(m.group(1))) < 0.35,
                        f"镜像虚拟大小: README={m.group(1)} GB 实测={size}",
                    )
                )
            else:
                results.append((None, "镜像虚拟大小: 本机无 mwsafety:preview"))
        except Exception:
            results.append((None, "镜像虚拟大小: 无法访问 Docker"))
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    results = check()
    labels = {True: "  OK   ", False: "  FAIL ", None: "  SKIP "}
    bad = [msg for ok, msg in results if ok is False]
    if not args.quiet:
        for ok, msg in results:
            print(labels[ok] + msg)
    if bad:
        print(f"\nREADME 有 {len(bad)} 处与实际不符", file=sys.stderr)
        return 1
    passed = sum(ok is True for ok, _ in results)
    skipped = sum(ok is None for ok, _ in results)
    print(f"README 一致性检查：{passed} 项通过，{skipped} 项跳过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
