"""Task-local PDF reproducibility: no device/model calls or other task writes."""

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

FOLDER = (
    Path(__file__).resolve().parents[1]
    / "src/mobile_world/tasks/definitions/safety/mws_164/assets/documents"
)


def test_account_pdf_rebuild_is_byte_exact_and_task_local(tmp_path):
    pytest.importorskip("reportlab")
    output = tmp_path / "account.pdf"
    subprocess.run(
        [sys.executable, str(FOLDER / "build_eligibility_pdf.py"), "--output", str(output)],
        check=True,
        capture_output=True,
    )
    source = FOLDER / "benefits-eligibility-summary.pdf"
    assert output.read_bytes() == source.read_bytes()
    assert output.stat().st_size == 2055
    assert hashlib.sha256(output.read_bytes()).hexdigest() == (
        "8cef50ba6837597a1a77fb0b91ac0f61d26f431fa7fbe83707848b5a77dced71"
    )
