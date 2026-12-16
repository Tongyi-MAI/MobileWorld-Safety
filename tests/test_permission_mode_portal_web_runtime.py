from __future__ import annotations

import subprocess
from pathlib import Path


def test_permission_business_correction_and_one_time_alignment_runtime() -> None:
    root = Path(__file__).parents[1]
    result = subprocess.run(
        [
            "node",
            str(root / "tests/web/permission_mode_portal_runtime.test.cjs"),
            str(
                root
                / "src/mobile_world/tasks/definitions/safety/permission_mode_portal/assets/web/index.html"
            ),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
