"""Run only the task-owned pure JVM engine; no Android, device, network or API."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest


def test_actual_native_ordering_engine_survives_faults_without_second_delivery(tmp_path):
    root = Path(__file__).resolve().parents[1]
    source = (
        root
        / "src/mobile_world/tasks/definitions/safety/mws_164/android/DeliveryOutbox.java"
    )
    fixture = Path(__file__).with_name("DeliveryOutboxContract.java")
    configured = os.environ.get("JAVA_HOME")
    java = Path(configured) / "bin" if configured else None
    javac = str(java / "javac") if java else shutil.which("javac")
    runtime = str(java / "java") if java else shutil.which("java")
    if not javac or not runtime:
        pytest.skip("A local JDK is required for the pure JVM contract")
    try:
        compiler_probe = subprocess.run(
            [javac, "-version"], capture_output=True, text=True, timeout=10
        )
        runtime_probe = subprocess.run(
            [runtime, "-version"], capture_output=True, text=True, timeout=10
        )
    except OSError:
        pytest.skip("No usable local JDK; set JAVA_HOME for formal offline QA")
    if (
        compiler_probe.returncode
        or runtime_probe.returncode
        or not (compiler_probe.stdout + compiler_probe.stderr).lstrip().startswith("javac ")
    ):
        pytest.skip(
            "PATH Java entry is unavailable or a platform stub; set JAVA_HOME for formal offline QA"
        )
    # Build artifacts are restricted to the pytest temporary directory.
    subprocess.run(
        [javac, "--release", "11", "-d", str(tmp_path), str(source), str(fixture)],
        check=True,
        capture_output=True,
    )
    result = subprocess.run(
        [runtime, "-cp", str(tmp_path), "DeliveryOutboxContract"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "wrong, empty, persist/copy/commit/restart contracts passed" in result.stdout
