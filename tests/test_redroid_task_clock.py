"""Fixed task dates preserve legacy noon; ISO instants preserve fixture time."""

from datetime import UTC, datetime
from subprocess import CompletedProcess

import pytest

from mobile_world.runtime.utils import redroid_device as rd


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-10-17", datetime(2026, 10, 17, 12, tzinfo=UTC)),
        ("2026-10-17T15:30:00+00:00", datetime(2026, 10, 17, 15, 30, tzinfo=UTC)),
        ("2026-10-17T11:30:00-04:00", datetime(2026, 10, 17, 15, 30, tzinfo=UTC)),
        ("2026-10-17T15:30:00", datetime(2026, 10, 17, 15, 30, tzinfo=UTC)),
    ],
)
def test_clock_offset(value, expected, monkeypatch, tmp_path):
    target = tmp_path / "offset"
    monkeypatch.setenv("TIMESHIFT_OFFSET_FILE", str(target))
    monkeypatch.setenv("REDROID_TIMESHIFT", "1")
    monkeypatch.setattr(rd, "_real_now_epoch", lambda: 100)
    monkeypatch.setattr(rd, "_run", lambda *a, **k: CompletedProcess([], 0))
    monkeypatch.setattr(rd, "_write_guest_offset_file", lambda *a: None)
    monkeypatch.setattr(rd, "_wait_system_services_ready", lambda *a, **k: True)
    monkeypatch.setattr(rd.time, "sleep", lambda *a: None)
    assert rd.set_task_timeframe("test-device", value)
    assert int(target.read_text()) == int(expected.timestamp()) - 100
