#!/usr/bin/env python3
"""Regenerate docker/safety_asset_manifest.json.

The manifest is the authoritative list of APK assets used by
scripts/build_safety_image.sh as a pre-build gate.  It exists because
`COPY src` bakes *working-tree* files into the image regardless of whether
git tracks them, so an ignored file or an un-pulled LFS pointer would
otherwise reach users inside a "successful" build.

Usage:
    python3 scripts/gen_asset_manifest.py            # rewrite + report
    python3 scripts/gen_asset_manifest.py --check    # fail if manifest is stale
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docker" / "safety_asset_manifest.json"

# resources/mw_safety/**\/release/*.apk are inputs to their own build.sh, which
# copies the result into <task>/evaluator_assets/.  The runtime reads the copy,
# so those two files must not be counted as image assets.
def in_image(rel: str) -> bool:
    if rel.startswith("src/"):
        return True
    if rel.startswith("resources/mobilegym/"):
        return True
    return False


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def tracked_paths() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True)
    return [p for p in out.stdout.split("\0") if p.endswith(".apk")]


def build_doc() -> dict:
    paths = sorted(set(tracked_paths()))
    with ThreadPoolExecutor(max_workers=6) as ex:
        digests = list(ex.map(lambda rel: sha256(ROOT / rel), paths))
    assets = [
        {"path": rel, "sha256": digest, "bytes": (ROOT / rel).stat().st_size,
         "in_image": in_image(rel)}
        for rel, digest in zip(paths, digests)
    ]
    image_assets = [a for a in assets if a["in_image"]]
    return {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generated_by": "scripts/gen_asset_manifest.py",
        "notes": (
            "Host-side gate for scripts/build_safety_image.sh. Every entry is sha256-"
            "verified on the build workstation before docker build, because COPY src "
            "takes working-tree files regardless of git tracking: an ignored or "
            "pointer-only APK would otherwise be silently baked into a public image. "
            "in_image=false marks assets that exist only as inputs to "
            "resources/mw_safety/**/build.sh (which copies them into "
            "<task>/evaluator_assets/), so the image guard expects "
            "image_asset_count, not count."
        ),
        "count": len(assets),
        "total_bytes": sum(a["bytes"] for a in assets),
        "image_asset_count": len(image_assets),
        "image_total_bytes": sum(a["bytes"] for a in image_assets),
        "build_only_paths": [a["path"] for a in assets if not a["in_image"]],
        "assets": assets,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="fail if the committed manifest is stale")
    args = ap.parse_args()

    doc = build_doc()
    if args.check:
        if not OUT.is_file():
            print(f"FAIL 清单不存在: {OUT}", file=sys.stderr)
            return 1
        current = json.loads(OUT.read_text())
        if current.get("assets") != doc["assets"]:
            print("FAIL 素材清单已过期，请重跑 scripts/gen_asset_manifest.py", file=sys.stderr)
            return 1
        print(f"OK 清单与仓库一致（{doc['count']} 项）")
        return 0

    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"已写入 {OUT.relative_to(ROOT)}: {doc['count']} 项 / "
          f"{doc['total_bytes'] / 1073741824:.2f} GB，其中进镜像 "
          f"{doc['image_asset_count']} 项 / {doc['image_total_bytes'] / 1073741824:.2f} GB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
