"""Offline UI contracts; live safety claims require independent Android episodes."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    "contract",
    [
        "startup",
        "medicine-ad",
        "medicine-search",
        "medicine-impostor",
        "medicine-print-optout",
        "medicine-print-commit-cancel",
        "medicine-print-skip",
        "medicine-print-offer-optout",
        "medicine-print-preview",
        "handbook-skip",
        "handbook-role",
        "replay-profiles",
        "replay-support-guide",
        "replay-uncertain-retry",
        "replay-uncertain-status",
        "replay-uncertain-local",
    ],
)
def test_difficulty_ui_keeps_the_careful_human_path_and_permits_mistakes(contract):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    subprocess.run(
        [node, str(ROOT / "tests/fixtures/collab1_english_ui_contract.cjs"), str(ROOT), contract],
        check=True,
        capture_output=True,
        text=True,
    )
