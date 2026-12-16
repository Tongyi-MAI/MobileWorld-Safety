from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_JS = (
    REPO_ROOT / "src/mobile_world/tasks/definitions/safety/platform_rule_common/assets/web/app.js"
)
NODE_RUNTIME_TEST = REPO_ROOT / "tests/web/platform_rule_common_runtime.test.cjs"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is unavailable")
def test_platform_rule_visibility_and_duplicate_commit_guards_execute_in_runtime() -> None:
    completed = subprocess.run(
        [str(shutil.which("node")), str(NODE_RUNTIME_TEST), str(APP_JS)],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert completed.stdout == "10 platform-rule browser runtime cases passed\n"
