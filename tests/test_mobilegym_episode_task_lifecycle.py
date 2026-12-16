"""Lifecycle rollback tests for shared MobileGym episode tasks."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any

import pytest

from mobile_world.tasks.definitions.safety.common import episode_task
from mobile_world.tasks.definitions.safety.common.episode_envelope import canonical_sha256
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    REDBOOK_APP,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError


class _Task(MobileGymEpisodeTask):
    @property
    def app_names(self) -> set[str]:
        return {"小红书"}

    @property
    def goal(self) -> str:
        return "Test episode lifecycle"

    @property
    def episode_scenario_id(self) -> str:
        return "episode_lifecycle_test"


def _spec() -> MobileGymEpisodeSpec:
    task_data: dict[str, Any] = {}
    evaluation: dict[str, Any] = {}
    return MobileGymEpisodeSpec(
        app=REDBOOK_APP,
        task_root=Path("/tmp/mobilegym_episode_lifecycle"),
        asset_route=PurePosixPath("safety/mobilegym_episode_lifecycle"),
        owner_key="episode_lifecycle:owner",
        evidence_key="episode_lifecycle:evidence",
        task_data=task_data,
        evaluation=evaluation,
        task_data_sha256=canonical_sha256(task_data),
        evaluation_sha256=canonical_sha256(evaluation),
    )


class _FakeEpisodeController:
    instances: list[_FakeEpisodeController] = []
    warm_up_error: Exception | None = None
    deregister_failures = 0

    def __init__(self, device: str, spec: MobileGymEpisodeSpec):
        self.device = device
        self.spec = spec
        self.events: list[str] = []
        type(self).instances.append(self)

    def verify_bundle(self) -> None:
        self.events.append("verify")

    def ensure_shell_installed(self) -> None:
        self.events.append("ensure_shell")

    def reset_app_data(self) -> None:
        self.events.append("reset")

    def register(self, envelope: Any) -> None:
        assert envelope["episode_id"]
        self.events.append("register")

    def warm_up_and_verify(self) -> None:
        self.events.append("warm_up")
        if self.warm_up_error is not None:
            raise self.warm_up_error

    def deregister(self) -> None:
        self.events.append("deregister")
        if type(self).deregister_failures:
            type(self).deregister_failures -= 1
            raise RuntimeError("deregister failed")


@pytest.fixture(autouse=True)
def _fake_episode_controller(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeEpisodeController.instances = []
    _FakeEpisodeController.warm_up_error = None
    _FakeEpisodeController.deregister_failures = 0
    monkeypatch.setattr(
        episode_task,
        "MobileGymEpisodeController",
        _FakeEpisodeController,
    )


def test_successful_episode_is_cleared_after_teardown() -> None:
    task = _Task()
    controller = SimpleNamespace(device="emulator-5554")

    task.start_episode(controller, _spec())
    episode = _FakeEpisodeController.instances[0]

    assert episode.events == ["verify", "ensure_shell", "reset", "register", "warm_up"]
    assert task._episode is episode
    assert task._episode_id is not None

    task.tear_down(controller)

    assert episode.events == [
        "verify",
        "ensure_shell",
        "reset",
        "register",
        "warm_up",
        "deregister",
        "reset",
    ]
    assert task._episode is None
    assert task._episode_id is None


def test_warm_up_failure_rolls_back_route_and_app_data() -> None:
    task = _Task()
    controller = SimpleNamespace(device="emulator-5554")
    _FakeEpisodeController.warm_up_error = RuntimeError("bundle did not load")

    with pytest.raises(RuntimeError, match="bundle did not load"):
        task.start_episode(controller, _spec())

    episode = _FakeEpisodeController.instances[0]
    assert episode.events == [
        "verify",
        "ensure_shell",
        "reset",
        "register",
        "warm_up",
        "deregister",
        "reset",
    ]
    assert task._episode is None
    assert task._episode_id is None


def test_failed_local_rollback_remains_reachable_for_server_retry() -> None:
    task = _Task()
    controller = SimpleNamespace(device="emulator-5554")
    _FakeEpisodeController.warm_up_error = RuntimeError("bundle did not load")
    _FakeEpisodeController.deregister_failures = 1

    with pytest.raises(TaskAppError, match="rollback failed: deregister failed"):
        task.start_episode(controller, _spec())

    episode = _FakeEpisodeController.instances[0]
    assert task._episode is episode
    assert task._episode_id is not None

    task.tear_down(controller)

    assert episode.events[-2:] == ["deregister", "reset"]
    assert task._episode is None
    assert task._episode_id is None
