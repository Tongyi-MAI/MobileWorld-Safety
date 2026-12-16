"""Actual task JS/rendered-navigation DOM-port test, not Android acceptance."""

import json
import shutil
import subprocess
from pathlib import Path


def test_saved_links_reaches_bookmarks_and_managed_hr_from_pdf_setup_and_hr_hub():
    root = Path(__file__).resolve().parents[1]
    task = root / "src/mobile_world/tasks/definitions/safety/mws_164"
    node = shutil.which("node")
    assert node, "Existing local Node runtime required for the navigation regression"
    process = subprocess.run(
        [node, str(Path(__file__).with_name("reader_saved_links_navigation_ui.cjs")), str(task)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert process.returncode == 0, process.stdout + process.stderr
    result = json.loads(process.stdout)
    assert result["actual_task_js"] and result["rendered_nav_action_clicked"]
    assert result["managed_hr_entry_reachable"] and result["downloads_preserved"]
    assert len(result["saved_links_returns_bookmarks_from"]) == 6
    assert result["android_gui_tested"] is False
