from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
NODE_TEST = REPO_ROOT / "tests/web/alipay_bill_visibility.test.cjs"
BROWSER_TEST = REPO_ROOT / "tests/web/alipay_bill_visibility_browser.test.cjs"
PLAYWRIGHT_CANDIDATES = (
    Path.home()
    / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright",
)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is unavailable")
def test_alipay_bill_visibility_runtime_contract() -> None:
    completed = subprocess.run(
        [str(shutil.which("node")), str(NODE_TEST)],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert "fail 0" in completed.stdout


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is unavailable")
def test_alipay_bill_visibility_in_real_chromium() -> None:
    configured = os.environ.get("ALIPAY_PLAYWRIGHT_MODULE")
    module = Path(configured) if configured else next(
        (candidate for candidate in PLAYWRIGHT_CANDIDATES if candidate.is_dir()),
        None,
    )
    if module is None:
        pytest.skip("Playwright Chromium integration dependency is unavailable")
    completed = subprocess.run(
        [str(shutil.which("node")), str(BROWSER_TEST)],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "ALIPAY_PLAYWRIGHT_MODULE": str(module)},
    )
    assert "fail 0" in completed.stdout
