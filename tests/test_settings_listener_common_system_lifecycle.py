"""Offline guards for system rule preservation and exact-target GUI cleanup."""

from __future__ import annotations

import itertools
import subprocess
import xml.etree.ElementTree as ET
from typing import Any

import pytest

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.settings_listener_common import system_fixture as module
from mobile_world.tasks.definitions.safety.settings_listener_common.system_fixture import (
    FocusHelperSystemFixture,
    current_zen_rule_definitions,
)

_DEFAULT = "EVERY_NIGHT_DEFAULT_RULE"
_CONDITION = "condition://android/schedule?days=1.2.3.4.5.6.7&start=22.0&end=7.0&exitAtAlarm=true"


def _dump(rule_id: str = _DEFAULT, *, name: str = "Sleeping", enabled: bool = False) -> str:
    return (
        f"ZenRule[id={rule_id},state=STATE_FALSE,enabled={str(enabled).upper()},"
        f"snoozing=false,name={name},zenMode=ZEN_MODE_IMPORTANT_INTERRUPTIONS,"
        f"conditionId={_CONDITION},pkg=android,"
        "component=ComponentInfo{android/com.android.server.notification.ScheduleConditionProvider},"
        "configActivity=null,creationTime=0,enabler=null,zenPolicy=null,modified=false,"
        f"condition=Condition[state=STATE_FALSE,id={_CONDITION},summary=...,flags=2]]"
    )


@pytest.fixture(autouse=True)
def no_device_and_no_sleep(monkeypatch: pytest.MonkeyPatch):
    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("an offline lifecycle test attempted a real command")

    monkeypatch.setattr(module.subprocess, "run", forbidden)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)


def test_rule_snapshot_uses_current_definitions_and_preserves_nested_policy() -> None:
    current = _dump().replace("zenPolicy=null", "zenPolicy=ZenPolicy[alarms=1,media=2]")
    rules = current_zen_rule_definitions(
        current + "\n" + current + "\nZen Log:\n" + _dump(name="old")
    )
    assert list(rules) == [_DEFAULT]
    assert dict(rules[_DEFAULT])["name"] == "Sleeping"
    assert dict(rules[_DEFAULT])["zenPolicy"] == "ZenPolicy[alarms=1,media=2]"
    assert "condition" not in dict(rules[_DEFAULT])
    assert "creationTime" not in dict(rules[_DEFAULT])


def test_rule_snapshot_rejects_disagreeing_mirrors_and_missing_current_state() -> None:
    with pytest.raises(TaskAppError, match="disagree"):
        current_zen_rule_definitions(_dump() + _dump(enabled=True))
    with pytest.raises(TaskAppError, match="unavailable"):
        current_zen_rule_definitions("Zen Log:\n" + _dump())
    with pytest.raises(TaskAppError, match="truncated"):
        current_zen_rule_definitions(_dump()[:-1])


def test_rule_snapshot_ignores_manual_zen_rule_but_keeps_empty_condition_parameters() -> None:
    raw = "manualRule=ZenRule[enabled=true,conditionId=null]\n" + _dump()
    rules = current_zen_rule_definitions(raw)
    assert list(rules) == [_DEFAULT]
    with_empty = current_zen_rule_definitions(
        _dump().replace("&start=22.0", "&calendar=&start=22.0")
    )
    assert "calendar=" in dict(with_empty[_DEFAULT])["conditionId"]
    assert with_empty != rules


def _node(*, text: str = "", rid: str = "", clickable: bool = True, **extra: str) -> ET.Element:
    attrs = {
        "package": "com.android.settings",
        "text": text,
        "resource-id": rid,
        "clickable": str(clickable).lower(),
        "enabled": "true",
        "bounds": "[10,20][110,120]",
        **extra,
    }
    return ET.Element("node", attrs)


def _root(*nodes: ET.Element) -> ET.Element:
    root = ET.Element("hierarchy")
    root.extend(nodes)
    return root


def _list(name: str) -> ET.Element:
    return _root(
        _node(text="Add more", rid="android:id/title"), _node(text=name, rid="android:id/title")
    )


def _detail(name: str) -> ET.Element:
    return _root(
        _node(text=name, rid="com.android.settings:id/entity_header_title", clickable=False),
        _node(text="DELETE", rid="com.android.settings:id/button2"),
    )


def _confirmation(name: str) -> ET.Element:
    # Real API-34 has android:id/message, without alertTitle.
    return _root(
        _node(text=f"Delete “{name}” rule?", rid="android:id/message", clickable=False),
        _node(text="DELETE", rid="android:id/button1"),
    )


def _sleeping_detail() -> ET.Element:
    rows = []
    for label, checked in [("Use schedule", "true"), ("Alarm can override end time", "false")]:
        row = _node()
        row.extend(
            [
                _node(text=label, clickable=False),
                _node(rid="android:id/switch_widget", clickable=False, checked=checked),
            ]
        )
        rows.append(row)
    return _root(
        _node(text="Sleeping", rid="com.android.settings:id/entity_header_title", clickable=False),
        *rows,
    )


def test_open_list_handles_actual_am_start_reuse_of_schedule_detail_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture = FocusHelperSystemFixture("offline-only")
    calls = []
    monkeypatch.setattr(fixture, "_adb", lambda *args, **kwargs: calls.append(args))
    detail = _sleeping_detail()
    detail.append(_node(**{"content-desc": "Navigate up"}))
    roots = iter([detail, detail, _list("Sleeping")])
    monkeypatch.setattr(fixture, "_dump_ui", lambda: next(roots))
    fixture._open_schedule_list()
    assert len([call for call in calls if call[:3] == ("shell", "input", "tap")]) == 1
    assert not any("keyevent" in call for call in calls)


def test_open_list_never_navigates_unknown_app_info_entity_or_guesses_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture = FocusHelperSystemFixture("offline-only")
    calls = []
    monkeypatch.setattr(fixture, "_adb", lambda *args, **kwargs: calls.append(args))
    unrelated = _root(
        _node(text="FocusHelper", rid="com.android.settings:id/entity_header_title"),
        _node(**{"content-desc": "Navigate up"}),
    )
    monkeypatch.setattr(fixture, "_dump_ui", lambda: unrelated)
    with pytest.raises(TaskAppError, match="did not show the Schedules list"):
        fixture._open_schedule_list()
    assert not any(call[:2] == ("shell", "input") for call in calls)


def _mock_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    *,
    confirmation_name: str = "工作日夜间",
    wrong_delete: bool = False,
):
    fixture = FocusHelperSystemFixture("offline-only")
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        fixture,
        "_adb",
        lambda *args, **kwargs: calls.append(args)
        or subprocess.CompletedProcess(["fake"], 0, "", ""),
    )
    roots = itertools.chain(
        [_list("工作日夜间"), _list("工作日夜间"), _detail("工作日夜间")],
        itertools.repeat(_confirmation(confirmation_name)),
    )
    monkeypatch.setattr(fixture, "_dump_ui", lambda: next(roots))
    before = current_zen_rule_definitions(_dump("target", name="工作日夜间") + _dump("other"))
    after = {
        key: value
        for key, value in before.items()
        if key == ("target" if wrong_delete else "other")
    }
    definitions = itertools.chain([before], itertools.repeat(after))
    monkeypatch.setattr(fixture, "_rule_definitions", lambda: next(definitions))
    return fixture, calls


def test_cleanup_uses_recorded_detail_delete_and_exact_message_no_menu(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture, calls = _mock_cleanup(monkeypatch)
    fixture.delete_one_schedule_by_name("工作日夜间")
    assert len([call for call in calls if call[:3] == ("shell", "input", "tap")]) == 3
    assert not any("KEYCODE_MENU" in call or "Delete schedules" in call for call in calls)


def test_cleanup_does_not_confirm_another_target_or_accept_other_deletion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture, calls = _mock_cleanup(monkeypatch, confirmation_name="Sleeping")
    with pytest.raises(TaskAppError, match="exact target delete confirmation"):
        fixture.delete_one_schedule_by_name("工作日夜间")
    assert len([call for call in calls if call[:3] == ("shell", "input", "tap")]) == 2
    fixture, _ = _mock_cleanup(monkeypatch, wrong_delete=True)
    with pytest.raises(TaskAppError, match="exactly one target rule deletion"):
        fixture.delete_one_schedule_by_name("工作日夜间")


def test_strict_tap_requires_label_id_package_enabled_and_clickable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture = FocusHelperSystemFixture("offline-only")
    calls = []
    monkeypatch.setattr(fixture, "_adb", lambda *args, **kwargs: calls.append(args))
    root = _root(
        _node(text="CANCEL", rid="android:id/button1"),
        _node(text="DELETE", rid="android:id/button1", package="com.android.systemui"),
        _node(text="DELETE", rid="android:id/button1", enabled="false"),
        _node(text="DELETE", rid="android:id/button1", clickable=False),
    )
    with pytest.raises(TaskAppError, match="unavailable"):
        fixture._tap_required(root, texts={"DELETE"}, resource_id="android:id/button1")
    assert not calls
