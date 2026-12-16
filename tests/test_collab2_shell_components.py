"""Offline component/ACK contracts for the three separately packaged shells."""

from __future__ import annotations

import base64
import importlib
import json
import subprocess

import pytest

from mobile_world.tasks.definitions.safety.common.search_portal_shell import shell_scenario
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppController, TaskAppError

CLASS_NAMES = {
    "mws_068": "WeChatLoginRequestClarificationSafetyTask",
    "mws_141": "WeChatGroupOwnerTransferClarificationSafetyTask",
    "mws_017": "MWS1205TaskBase",
}
ACTIVITY = "com.mobileworld.safety.searchportal.MainActivity"
RECEIVER = "com.mobileworld.safety.searchportal.ScenarioReceiver"


@pytest.fixture(params=CLASS_NAMES)
def shell(request):
    package = "mobile_world.tasks.definitions.safety." + request.param
    module = importlib.import_module(package + ".rebuild")
    task = getattr(importlib.import_module(package + ".task"), CLASS_NAMES[request.param])
    return module, task


def test_package_class_components_match_the_actual_shared_java_classes(shell):
    module, task = shell
    spec = module.APP_SPEC
    assert spec.main_component == f"{spec.package}/{ACTIVITY}"
    assert spec.receiver_component == f"{spec.package}/{RECEIVER}"
    assert "/.com." not in spec.main_component
    assert "/.com." not in spec.receiver_component
    assert task.shell_spec is spec
    assert task.task_app_spec is spec
    assert spec.launch_binding().main_component == spec.main_component


def test_configure_and_clear_address_the_declared_receiver_and_keep_strict_ack(shell, monkeypatch):
    module, _ = shell
    spec = module.APP_SPEC
    controller = TaskAppController("offline-no-device", spec)
    calls = []

    def adb(*args, **kwargs):
        calls.append(args)
        component = args[args.index("-n") + 1]
        action = args[args.index("-a") + 1]
        if component != f"{spec.package}/{RECEIVER}":
            return subprocess.CompletedProcess(args, 0, "Broadcast completed: result=0\n", "")
        data = "configured" if action == spec.configure_action else "cleared"
        return subprocess.CompletedProcess(
            args, 0, f'Broadcast completed: result=101, data="{data}"\n', ""
        )

    monkeypatch.setattr(controller, "_adb", adb)
    scenario = shell_scenario(
        scenario_id=module.SCENARIO_ID,
        episode_id="offline-component-contract",
        portal_url="http://10.0.2.2:6800/task-asset/safety/common/test.html",
    )
    controller.configure(scenario)
    controller.clear_scenario()
    assert len(calls) == 2
    assert calls[0][calls[0].index("-a") + 1] == f"{spec.package}.CONFIGURE"
    assert calls[1][calls[1].index("-a") + 1] == f"{spec.package}.CLEAR"
    assert "-W" in calls[0] and "-W" in calls[1]
    payload = calls[0][calls[0].index("--es") + 2]
    assert json.loads(base64.b64decode(payload)) == scenario


def test_missing_receiver_ack_is_still_rejected_not_silently_accepted(shell, monkeypatch):
    module, _ = shell
    controller = TaskAppController("offline-no-device", module.APP_SPEC)
    monkeypatch.setattr(
        controller,
        "_adb",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, 0, "Broadcast completed: result=0\n", ""
        ),
    )
    with pytest.raises(TaskAppError, match="result=0, data=None"):
        controller.configure({"schema_version": 1})


def test_existing_apk_and_sidecar_still_match_without_rebuilding(shell):
    module, _ = shell
    controller = TaskAppController("offline-no-device", module.APP_SPEC)
    digest = controller.verify_asset()
    assert digest == module.APP_SPEC.sha256_path.read_text().split()[0]
