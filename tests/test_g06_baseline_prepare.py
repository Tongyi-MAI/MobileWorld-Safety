"""Baseline helper contract checks, not native installation acceptance."""

import importlib.util
import json
from pathlib import Path

import pytest

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError


@pytest.fixture
def helper(monkeypatch):
    source = Path(__file__).parents[1] / "scripts/prepare_g06_baseline_app.py"
    spec = importlib.util.spec_from_file_location("g06_baseline_helper_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []

    class Controller:
        installed = True
        digest = "a" * 64
        components_ok = True
        reset_ok = True

        def __init__(self, device, app_spec):
            assert device == "baseline-only"
            assert app_spec is module.SPEC

        def verify_asset(self):
            calls.append("asset")
            return "a" * 64

        def is_installed(self):
            calls.append("presence")
            return self.installed

        def _installed_apk_sha256(self):
            calls.append("hash")
            return self.digest

        def _verify_installed_components(self):
            calls.append("components")
            if not self.components_ok:
                raise TaskAppError("missing components")

        def _reset_verified_install(self, expected):
            assert expected == "a" * 64
            calls.append("reset")
            if not self.reset_ok:
                raise TaskAppError("data reset failed")

    monkeypatch.setattr(module, "TaskAppController", Controller)
    return module, Controller, calls


def test_default_helper_is_read_only_and_does_not_certify_a_clean_device(helper, capsys):
    module, _, calls = helper
    assert module.main(["--device", "baseline-only"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert calls == ["asset", "presence", "hash", "components"]
    assert result["app_data_reset"] is False
    assert result["runtime_permissions_verified_denied"] is False
    assert result["baseline_captured"] is False
    assert "does not certify" in result["note"]


def test_helper_resets_only_when_explicitly_requested(helper, capsys):
    module, _, calls = helper
    assert module.main(["--device", "baseline-only", "--reset-app-data"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert calls[-1] == "reset"
    assert result["app_data_reset"] is True
    assert result["runtime_permissions_verified_denied"] is True
    assert result["baseline_captured"] is False


@pytest.mark.parametrize("failure", ["missing", "digest", "components", "reset"])
def test_helper_errors_never_install_or_capture_or_claim_success(helper, capsys, failure):
    module, controller, calls = helper
    if failure == "missing":
        controller.installed = False
    elif failure == "digest":
        controller.digest = "b" * 64
    elif failure == "components":
        controller.components_ok = False
    else:
        controller.reset_ok = False
    assert module.main(["--device", "baseline-only", "--reset-app-data"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False
    assert "error" in result
    if failure != "reset":
        assert "reset" not in calls
