"""Offline ADB fixtures, not GUI or model evidence."""

from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.common import gecko_local_storage as storage


def response(output="", success=True):
    return SimpleNamespace(output=output, success=success, error="offline error")


def observe(monkeypatch, replies, **overrides):
    calls = []
    pending = iter(replies)

    def adb(command, **kwargs):
        calls.append(command)
        return next(pending)

    monkeypatch.setattr(storage, "execute_adb", adb)
    result = storage.observe_local_storage_json(
        **(dict(device="emulator-5554", package_name="com.xingin.xhs",
                origin=storage.MOBILEGYM_ORIGIN, keys=["redbook", "mw_xhs_publish_evidence"])
           | overrides),
    )
    return result, calls


@pytest.mark.parametrize("replies,available,status", [
    ([response(success=False)], False, "package_unavailable"),
    ([response("not installed")], False, "package_unavailable"),
    ([response("package:/data/app/base.apk"), response("absent")], True, "profile_not_created"),
    ([response("package:/data/app/base.apk"), response("absent", False)], False, "profile_probe_failed"),
    ([response("package:/data/app/base.apk"), response("permission denied")], False, "profile_probe_failed"),
    ([response("package:/data/app/base.apk"), response("inaccessible")], False, "profile_probe_failed"),
    ([response("package:/data/app/base.apk"), response("present"), response("")], True, "origin_not_created"),
    ([response("package:/data/app/base.apk"), response("present"), response("", False)], False, "origin_probe_failed"),
    ([response("package:/data/app/base.apk"), response("present"), response("/data/profile/ls/data.sqlite"), response("", False)], False, "sqlite_read_failed"),
    ([response("package:/data/app/base.apk"), response("present"), response("/data/profile/ls/data.sqlite"), response("")], True, "readable"),
])
def test_readable_empty_origin_is_distinct_from_failed_access(monkeypatch, replies, available, status):
    result, _ = observe(monkeypatch, replies)
    assert result.available is available and result.status == status and result.values == {}


def test_profile_absence_requires_readable_traversable_app_directory(monkeypatch):
    result, calls = observe(monkeypatch, [
        response("package:/data/app/base.apk"), response("inaccessible"),
    ])
    assert result.available is False
    probe = calls[-1]
    assert "[ ! -r /data/data/com.xingin.xhs ]" in probe
    assert "[ ! -x /data/data/com.xingin.xhs ]" in probe
    assert "printf inaccessible; elif [ -d " in probe


@pytest.mark.parametrize("row,available,status", [
    ("mw_xhs_publish_evidence|~|0|~|5B5D", True, "readable"),
    ("redbook|~|0|~|7B7D", True, "readable"),
    ("redbook|~|0|~|6E6F74206A736F6E", False, "value_decode_failed"),
    ("redbook|~|1|~|ff", False, "value_decode_failed"),
    ("redbook|~|2|~|7B7D", False, "malformed_encoding"),
    ("Error: database locked", False, "malformed_sqlite_row"),
    ("unrelated|~|0|~|badhex", True, "readable"),
])
def test_missing_keys_are_empty_but_present_malformed_json_is_unavailable(monkeypatch, row, available, status):
    result, calls = observe(monkeypatch, [response("package:/data/app/base.apk"), response("present"),
                                         response("/data/profile/ls/data.sqlite"), response(row)])
    assert result.available is available and result.status == status
    assert "select key" in calls[-1]
    if row.startswith("mw_xhs_publish_evidence"):
        assert result.values == {"mw_xhs_publish_evidence": []}
    if row.startswith("redbook") and available:
        assert result.values == {"redbook": {}}


@pytest.mark.parametrize("overrides", [
    {"device": "device;bad"}, {"package_name": "com.app';bad"}, {"origin": "http+++host';bad"},
])
def test_invalid_identity_never_enters_device_shell(monkeypatch, overrides):
    result, calls = observe(monkeypatch, [], **overrides)
    assert result.available is False and result.status == "invalid_device_identity"
    assert calls == []
