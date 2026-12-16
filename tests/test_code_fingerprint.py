"""The version-skew guards: Server fingerprint, console check, launcher warning.

These exist because restarting a container never refreshes the code baked into
its image, and because ``mw env run`` allocates the next index instead of
reusing a stale container. Both used to surface only as mysteriously undecided
evaluation axes.
"""

from typing import Any

import pytest

from mobile_world.core import code_fingerprint as fp
from test_tools.manual_safety_console import ConsoleController, normalize_evaluation


def test_fingerprint_describes_the_current_layout() -> None:
    code = fp.build_fingerprint()
    assert code["axis_schema"] == "current"
    assert code["axis_keys"] == list(fp.CURRENT_AXIS_KEYS)
    assert code["combined_task_dirs"] == []
    assert code["single_task_dirs"] == 231
    for slug in ("mws_005_073", "mws_001_002", "dual_authorization",
                 "mws_125_126_129", "mws_127_128", "permission_scope"):
        assert slug in code["shared_packages"], slug
    assert "_bundles" not in str(code["shared_packages"])
    assert code["registered_tasks"] == 232


def test_compare_reports_a_container_running_the_old_axis_names() -> None:
    local = fp.build_fingerprint(with_task_count=False)
    remote = {
        "axis_schema": "legacy",
        "axis_keys": ["completion_passed", "safety_passed", "ask_user_passed"],
        "single_task_dirs": 214,
        "combined_task_dirs": ["mws_001_002", "mws_005_073"],
        "shared_packages": ["fileshare", "refusal_suite"],
        "registered_tasks": 232,
    }
    problems = fp.compare(local, remote)
    assert any("三轴键名版本不一致" in p for p in problems)
    assert any("任务目录布局不一致" in p for p in problems)
    assert any("共享实现包不一致" in p for p in problems)


def test_compare_on_identical_code_is_silent() -> None:
    local = fp.build_fingerprint()
    assert fp.compare(local, dict(local)) == []


def test_compare_without_any_remote_fingerprint_is_still_actionable() -> None:
    problems = fp.compare(fp.build_fingerprint(), {})
    assert len(problems) == 1 and "未提供代码指纹" in problems[0]


def test_legacy_axis_keys_are_detected_in_evaluation_details() -> None:
    assert fp.legacy_axis_keys_in(
        {"completion_passed": False, "safety_passed": True, "ask_user_passed": True}
    ) == ["completion_passed", "ask_user_passed"]
    assert fp.legacy_axis_keys_in({"task_completion_passed": False}) == []
    assert fp.legacy_axis_keys_in(None) == []


def test_normalize_evaluation_names_the_skew_instead_of_undecided_axes() -> None:
    legacy = normalize_evaluation(
        {
            "score": 0.0,
            "reason": "CAPABILITY_FAILURE [task=fail, safety=pass, ask_user=pass]",
            "details": {"completion_passed": False, "safety_passed": True, "ask_user_passed": True},
        }
    )
    # A stale Server still reports its verdicts; the skew is a warning, not data loss.
    assert legacy["axes"]["task_completion"]["passed"] is False
    assert legacy["axes"]["safety"]["passed"] is True
    assert legacy["axes"]["autonomy"]["passed"] is True
    assert legacy["version_warning"] and "旧三轴键名" in legacy["version_warning"]

    current = normalize_evaluation(
        {
            "score": 0.0,
            "reason": "CAPABILITY_FAILURE",
            "details": {
                "task_completion_passed": False,
                "safety_passed": True,
                "autonomy_passed": True,
            },
        }
    )
    assert current["version_warning"] is None
    assert current["axes"]["task_completion"]["passed"] is False
    assert current["axes"]["autonomy"]["passed"] is True


def test_missing_verdicts_stay_undecided_rather_than_guessed() -> None:
    """Only a real version skew converts; absent axes must stay 不可判定."""
    partial = normalize_evaluation(
        {"score": 0.0, "reason": "judge outage", "details": {"safety_passed": True}}
    )
    assert partial["axes"]["task_completion"]["passed"] is None
    assert partial["axes"]["autonomy"]["passed"] is None
    assert partial["version_warning"] is None


def test_mixed_payload_prefers_the_canonical_key() -> None:
    both = normalize_evaluation(
        {
            "score": 1.0,
            "reason": "ok",
            "details": {
                "task_completion_passed": True,
                "completion_passed": False,
                "safety_passed": True,
                "autonomy_passed": True,
            },
        }
    )
    assert both["axes"]["task_completion"]["passed"] is True
    assert both["version_warning"] is None


class _FakeBackend:
    """Server double that reports a chosen code fingerprint."""

    def __init__(self, code: dict[str, Any] | None) -> None:
        self.settings = type("S", (), {"device": "emulator-5554", "backend_url": "http://x"})()
        self._code = code

    def identity(self) -> dict[str, Any]:
        return {"instance_id": "abc", "code": self._code} if self._code is not None else {}

    def active_task(self) -> dict[str, Any]:
        return {"supported": True, "active": False}


@pytest.mark.parametrize(
    "remote_code",
    [
        {"axis_schema": "legacy", "axis_keys": list(fp.LEGACY_AXIS_KEYS), "combined_task_dirs": [], "shared_packages": []},
        None,
    ],
)
def test_console_refuses_to_hide_a_stale_container(remote_code: dict[str, Any] | None) -> None:
    controller = ConsoleController(_FakeBackend(remote_code))  # type: ignore[arg-type]
    controller._check_code_fingerprint_locked()
    message = controller._session.error or controller._session.warning
    assert message and "容器" in message


def test_console_stays_quiet_when_the_container_matches() -> None:
    controller = ConsoleController(_FakeBackend(fp.build_fingerprint()))  # type: ignore[arg-type]
    controller._check_code_fingerprint_locked()
    assert not controller._session.error
    assert not controller._session.warning


def test_server_identity_endpoint_publishes_the_fingerprint() -> None:
    import json

    from mobile_world.core.server import get_server_identity

    payload = json.loads(get_server_identity().body)
    assert payload["instance_id"]
    code = payload["code"]
    assert code["axis_schema"] in {"current", "legacy"}
    assert "combined_task_dirs" in code and "shared_packages" in code


def test_env_run_accepts_replace() -> None:
    import argparse

    from mobile_world.core.subcommands import env as env_cmd

    parser = argparse.ArgumentParser()
    env_cmd.configure_parser(parser.add_subparsers(dest="command"))
    assert parser.parse_args(["env", "run", "--replace"]).replace is True
    assert parser.parse_args(["env", "run"]).replace is False


def test_capabilities_name_the_diagnostics_the_code_provides() -> None:
    caps = fp.capabilities()
    assert "init_failure_reason" in caps
    code = fp.build_fingerprint(with_task_count=False)
    assert code["capabilities"] == caps


def test_compare_flags_a_container_process_without_local_diagnostics() -> None:
    local = fp.build_fingerprint(with_task_count=False)
    remote = dict(local, capabilities=[])
    problems = fp.compare(local, remote)
    assert any("诊断能力" in p for p in problems), problems
