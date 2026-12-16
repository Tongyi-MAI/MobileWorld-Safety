#!/usr/bin/env python3
"""Flatten a sanitized runtime image so the final tag has no inherited layers."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import uuid
from pathlib import Path


def run(*command: str) -> str:
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode:
        detail = (result.stderr or result.stdout or "unknown error").strip()
        raise RuntimeError(f"{' '.join(command[:3])} failed: {detail}")
    return result.stdout


def import_changes(config: dict) -> list[str]:
    changes: list[str] = []
    for value in config.get("Env") or []:
        key, raw = value.split("=", 1)
        escaped = raw.replace("\\", "\\\\").replace('"', '\\"')
        changes.extend(("--change", f'ENV {key}="{escaped}"'))
    if config.get("WorkingDir"):
        changes.extend(("--change", f"WORKDIR {config['WorkingDir']}"))
    if config.get("User"):
        changes.extend(("--change", f"USER {config['User']}"))
    if config.get("Entrypoint"):
        changes.extend(("--change", f"ENTRYPOINT {json.dumps(config['Entrypoint'])}"))
    if config.get("Cmd"):
        changes.extend(("--change", f"CMD {json.dumps(config['Cmd'])}"))
    if config.get("StopSignal"):
        changes.extend(("--change", f"STOPSIGNAL {config['StopSignal']}"))
    healthcheck = config.get("Healthcheck") or {}
    test = healthcheck.get("Test") or []
    if len(test) >= 2 and test[0] == "CMD-SHELL":
        command = (
            "HEALTHCHECK"
            f" --interval={healthcheck.get('Interval', 0) // 1_000_000_000}s"
            f" --timeout={healthcheck.get('Timeout', 0) // 1_000_000_000}s"
            f" --start-period={healthcheck.get('StartPeriod', 0) // 1_000_000_000}s"
            f" --retries={healthcheck.get('Retries', 0)}"
            f" CMD {test[1]}"
        )
        changes.extend(("--change", command))
    return changes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime_image")
    parser.add_argument("output_image")
    parser.add_argument("--keep-runtime", action="store_true")
    args = parser.parse_args()

    image_config = json.loads(run("docker", "image", "inspect", args.runtime_image))[0]["Config"]
    container = f"mws-flatten-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory(prefix="mws-flatten-") as temp_dir:
        rootfs = Path(temp_dir) / "rootfs.tar"
        imported = False
        try:
            run("docker", "create", "--name", container, args.runtime_image)
            run("docker", "export", container, "-o", str(rootfs))
            changes = import_changes(image_config)
            run(
                "docker",
                "import",
                *changes,
                str(rootfs),
                args.output_image,
            )
            imported = True
        finally:
            subprocess.run(
                ["docker", "rm", container],
                check=False,
                capture_output=True,
                text=True,
            )
            if imported and not args.keep_runtime:
                subprocess.run(
                    ["docker", "image", "rm", args.runtime_image],
                    check=False,
                    capture_output=True,
                    text=True,
                )
    print(f"flattened {args.runtime_image} -> {args.output_image}")


if __name__ == "__main__":
    main()
