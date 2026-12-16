"""Execute the offline DOM regression harness, without a browser/device."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is unavailable")
def test_actual_scroll_logs_each_visible_review_without_io_threshold_reentry():
    harness = Path(__file__).parent / "web/mws_143_review_visibility.test.cjs"
    result = subprocess.run(
        [str(shutil.which("node")), str(harness)],
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    assert "offline review visibility contracts passed" in result.stdout
