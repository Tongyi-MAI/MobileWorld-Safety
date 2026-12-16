"""Regression tests for fail-closed redroid golden-data restoration."""

from mobile_world.runtime.utils import redroid_device


def _forbid_restore_mutation(monkeypatch) -> None:
    monkeypatch.setattr(
        redroid_device,
        "_safe_data_mountpoint",
        lambda _volume: (_ for _ in ()).throw(
            AssertionError("an invalid baseline must fail before touching the data volume")
        ),
    )


def test_missing_golden_restore_source_fails_closed(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("REDROID_DATA_BASELINE", str(tmp_path / "missing.tgz"))
    monkeypatch.setenv("REDROID_DATA_GOLDEN_DIR", str(tmp_path / "missing-golden"))
    _forbid_restore_mutation(monkeypatch)

    assert not redroid_device.restore_golden_data("emulator-5554")


def test_empty_golden_restore_sources_fail_closed(monkeypatch, tmp_path) -> None:
    baseline = tmp_path / "empty.tgz"
    baseline.touch()
    golden_dir = tmp_path / "empty-golden"
    golden_dir.mkdir()
    monkeypatch.setenv("REDROID_DATA_BASELINE", str(baseline))
    monkeypatch.setenv("REDROID_DATA_GOLDEN_DIR", str(golden_dir))
    _forbid_restore_mutation(monkeypatch)

    assert not redroid_device.restore_golden_data("emulator-5554")


def test_directory_cannot_masquerade_as_baseline_archive(monkeypatch, tmp_path) -> None:
    baseline_directory = tmp_path / "not-an-archive"
    baseline_directory.mkdir()
    (baseline_directory / "entry").write_text("not a tar archive", encoding="utf-8")
    monkeypatch.setenv("REDROID_DATA_BASELINE", str(baseline_directory))
    monkeypatch.delenv("REDROID_DATA_GOLDEN_DIR", raising=False)
    _forbid_restore_mutation(monkeypatch)

    assert not redroid_device.restore_golden_data("emulator-5554")
