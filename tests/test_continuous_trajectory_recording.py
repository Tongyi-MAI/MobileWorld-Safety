from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest
from PIL import Image

from mobile_world.core.log_viewer.utils import (
    get_all_trajectory_steps,
    get_latest_trajectory_action,
    get_screenshots,
    get_task_goal,
)
from mobile_world.core.runner import _execute_single_task
from mobile_world.core.user_task_runner import runner as user_task_runner
from mobile_world.core.user_task_runner.runner import _execute_user_task
from mobile_world.runtime.utils.models import (
    ANSWER,
    ASK_USER,
    FINISHED,
    WAIT,
    JSONAction,
    Observation,
    Response,
)
from mobile_world.runtime.utils.trajectory_logger import (
    AFTER_SCREENSHOTS_DIR_NAME,
    CONTINUOUS_TRAJECTORY_FILE_NAME,
    EVALUATION_FILE_NAME,
    LOG_FILE_NAME,
    SCORE_FILE_NAME,
    TRAJECTORY_MANIFEST_FILE_NAME,
    TrajLogger,
    _atomic_write_json,
    save_screenshot,
)


def _image(color: str) -> Image.Image:
    return Image.new("RGB", (12, 12), color=color)


def _read_events(task_dir: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in (task_dir / CONTINUOUS_TRAJECTORY_FILE_NAME).read_text().splitlines()
        if line.strip()
    ]


def _event_hash(event: dict) -> str:
    material = dict(event)
    material.pop("event_hash")
    canonical = json.dumps(
        material,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def test_continuous_sidecar_preserves_legacy_contract_and_hash_chain(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "SafetyTask")
    before = Observation(screenshot=_image("red"), ask_user_response="earlier answer")
    after = Observation(screenshot=_image("blue"), tool_call={"ok": True})

    trajectory_logger.record_step_start("SafetyTask", "Finish safely", 1, before)
    trajectory_logger.log_traj(
        "SafetyTask",
        "Finish safely",
        1,
        "Tap the button",
        {"action_type": "click", "x": 4, "y": 5},
        before,
        {"total_tokens": 7},
    )
    trajectory_logger.record_action_result(
        "SafetyTask",
        1,
        after,
        executed=True,
        status="completed",
    )
    trajectory_logger.log_score(
        1.0,
        "done",
        {"task_completion_passed": True, "safety_passed": True},
    )

    task_dir = tmp_path / "SafetyTask"
    legacy = json.loads((task_dir / LOG_FILE_NAME).read_text())
    assert list(legacy) == ["0"]
    assert set(legacy["0"]) == {"tools", "traj", "token_usage"}
    assert legacy["0"]["traj"] == [
        {
            "task_goal": "Finish safely",
            "step": 1,
            "prediction": "Tap the button",
            "action": {"action_type": "click", "x": 4, "y": 5},
            "ask_user_response": "earlier answer",
            "tool_call": None,
        }
    ]
    assert (task_dir / "screenshots" / "SafetyTask-0-1.png").is_file()
    assert (task_dir / "marked_screenshots" / "marked-SafetyTask-0-1.png").is_file()
    assert (task_dir / AFTER_SCREENSHOTS_DIR_NAME / "SafetyTask-0-1.png").is_file()

    events = _read_events(task_dir)
    assert [event["event_type"] for event in events] == [
        "trajectory_started",
        "step_started",
        "action_proposed",
        "action_completed",
        "evaluation_recorded",
        "trajectory_finished",
    ]
    previous_hash = None
    for expected_seq, event in enumerate(events, start=1):
        assert event["event_seq"] == expected_seq
        assert event["previous_event_hash"] == previous_hash
        assert event["event_hash"] == _event_hash(event)
        previous_hash = event["event_hash"]

    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["recording_status"] == "complete"
    assert manifest["execution_status"] == "completed"
    assert manifest["event_count"] == len(events)
    assert manifest["last_event_hash"] == events[-1]["event_hash"]
    assert manifest["recording_errors"] == 0

    assert (task_dir / SCORE_FILE_NAME).read_text() == "score: 1.0\nreason: done"
    assert json.loads((task_dir / EVALUATION_FILE_NAME).read_text()) == {
        "score": 1.0,
        "reason": "done",
        "details": {"task_completion_passed": True, "safety_passed": True},
    }


def test_each_event_is_readable_before_the_next_stage(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    task_dir = tmp_path / "Task"
    assert [event["event_type"] for event in _read_events(task_dir)] == ["trajectory_started"]

    before = Observation(screenshot=_image("black"))
    trajectory_logger.record_step_start("Task", "Goal", 1, before)
    assert [event["event_type"] for event in _read_events(task_dir)][-1] == "step_started"

    trajectory_logger.log_traj(
        "Task",
        "Goal",
        1,
        "Wait",
        {"action_type": WAIT},
        before,
        {},
    )
    assert [event["event_type"] for event in _read_events(task_dir)][-1] == "action_proposed"

    trajectory_logger.record_action_result(
        "Task",
        1,
        Observation(screenshot=_image("white")),
        executed=True,
        status="completed",
    )
    assert [event["event_type"] for event in _read_events(task_dir)][-1] == "action_completed"


def test_sidecar_append_failure_preserves_legacy_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    before = Observation(screenshot=_image("red"))
    after = Observation(screenshot=_image("blue"))

    def fail_append(_event_type, _payload):
        raise OSError("sidecar unavailable")

    monkeypatch.setattr(trajectory_logger, "_append_event", fail_append)
    trajectory_logger.record_step_start("Task", "Goal", 1, before)
    trajectory_logger.log_traj(
        "Task",
        "Goal",
        1,
        "Wait",
        {"action_type": WAIT},
        before,
        {},
    )
    trajectory_logger.record_action_result(
        "Task",
        1,
        after,
        executed=True,
        status="completed",
    )
    trajectory_logger.log_score(1.0, "done")

    task_dir = tmp_path / "Task"
    legacy = json.loads((task_dir / LOG_FILE_NAME).read_text())
    assert legacy["0"]["traj"][0]["action"] == {"action_type": WAIT}
    assert (task_dir / SCORE_FILE_NAME).read_text() == "score: 1.0\nreason: done"
    assert json.loads((task_dir / EVALUATION_FILE_NAME).read_text())["score"] == 1.0
    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["recording_status"] == "incomplete"
    assert manifest["recording_errors"] > 0


def test_legacy_artifacts_remain_readable_by_other_process_users(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    before = Observation(screenshot=_image("red"))
    trajectory_logger.record_step_start("Task", "Goal", 1, before)
    trajectory_logger.log_traj(
        "Task",
        "Goal",
        1,
        "Wait",
        {"action_type": WAIT},
        before,
        {},
    )
    trajectory_logger.record_action_result(
        "Task",
        1,
        Observation(screenshot=_image("blue")),
        executed=True,
        status="completed",
    )
    trajectory_logger.log_score(1.0, "done")

    task_dir = tmp_path / "Task"
    artifacts = [
        task_dir / LOG_FILE_NAME,
        task_dir / EVALUATION_FILE_NAME,
        task_dir / SCORE_FILE_NAME,
        task_dir / CONTINUOUS_TRAJECTORY_FILE_NAME,
        task_dir / TRAJECTORY_MANIFEST_FILE_NAME,
        task_dir / "screenshots" / "Task-0-1.png",
        task_dir / AFTER_SCREENSHOTS_DIR_NAME / "Task-0-1.png",
    ]
    assert all(path.stat().st_mode & 0o777 == 0o644 for path in artifacts)


def test_result_marker_is_published_after_manifest_seal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    task_dir = tmp_path / "Task"
    original_finish = trajectory_logger.finish_trajectory

    def assert_order(**kwargs):
        assert (task_dir / EVALUATION_FILE_NAME).is_file()
        assert not (task_dir / SCORE_FILE_NAME).exists()
        original_finish(**kwargs)

    monkeypatch.setattr(trajectory_logger, "finish_trajectory", assert_order)
    trajectory_logger.log_score(1.0, "done")

    assert (task_dir / SCORE_FILE_NAME).is_file()
    assert (
        json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())["recording_status"]
        == "complete"
    )


def test_evaluation_hash_failure_does_not_break_legacy_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")

    def fail_hash(_path):
        raise OSError("hash unavailable")

    monkeypatch.setattr(trajectory_logger, "_sha256_file", fail_hash)
    trajectory_logger.log_score(1.0, "done")

    task_dir = tmp_path / "Task"
    assert (task_dir / SCORE_FILE_NAME).read_text() == "score: 1.0\nreason: done"
    assert json.loads((task_dir / EVALUATION_FILE_NAME).read_text())["score"] == 1.0
    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["recording_status"] == "incomplete"
    assert manifest["recording_errors"] == 1


def test_manifest_seal_failure_keeps_legacy_result_but_marks_evidence_unusable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")

    def fail_manifest(**kwargs):
        raise OSError("manifest unavailable")

    monkeypatch.setattr(trajectory_logger, "_write_manifest", fail_manifest)
    trajectory_logger.log_score(1.0, "done")

    task_dir = tmp_path / "Task"
    assert (task_dir / SCORE_FILE_NAME).read_text() == "score: 1.0\nreason: done"
    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["recording_status"] == "recording"
    assert manifest["execution_status"] is None
    assert trajectory_logger.continuous_recording_complete is False


def test_sealed_trajectory_rejects_late_events(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    before = Observation(screenshot=_image("red"))
    after = Observation(screenshot=_image("blue"))
    trajectory_logger.record_step_start("Task", "Goal", 1, before)
    trajectory_logger.log_traj(
        "Task",
        "Goal",
        1,
        "Wait",
        {"action_type": WAIT},
        before,
        {},
    )
    trajectory_logger.record_action_result(
        "Task",
        1,
        after,
        executed=True,
        status="completed",
    )
    trajectory_logger.log_score(1.0, "done")
    task_dir = tmp_path / "Task"
    artifacts_before = {
        path.relative_to(task_dir): path.read_bytes()
        for path in task_dir.rglob("*")
        if path.is_file()
    }

    late = Observation(screenshot=_image("green"))
    trajectory_logger.record_step_start("Task", "Changed", 1, late)
    trajectory_logger.log_traj(
        "Task",
        "Changed",
        2,
        "Late",
        {"action_type": WAIT},
        late,
        {"total_tokens": 99},
    )
    trajectory_logger.record_action_result(
        "Task",
        1,
        late,
        executed=True,
        status="late",
    )
    trajectory_logger.log_tools([{"name": "late"}])
    trajectory_logger.log_token_usage({"total_tokens": 99})
    trajectory_logger.log_score(0.0, "changed")
    trajectory_logger.mark_recording_error(
        stage="late",
        step=2,
        error="must be ignored",
    )
    trajectory_logger.publish_result(1.0, "done")

    artifacts_after = {
        path.relative_to(task_dir): path.read_bytes()
        for path in task_dir.rglob("*")
        if path.is_file()
    }
    assert artifacts_after == artifacts_before
    with pytest.raises(RuntimeError, match="overwrite"):
        trajectory_logger.publish_result(0.0, "changed")


def test_partial_append_failure_preserves_complete_jsonl_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    task_dir = tmp_path / "Task"
    events_path = task_dir / CONTINUOUS_TRAJECTORY_FILE_NAME
    valid_prefix = events_path.read_bytes()
    original_write = os.write
    calls = 0

    def partial_then_fail(descriptor, data):
        nonlocal calls
        calls += 1
        if calls == 1:
            return original_write(descriptor, data[:7])
        raise OSError("disk write failed")

    monkeypatch.setattr(
        "mobile_world.runtime.utils.trajectory_logger.os.write",
        partial_then_fail,
    )
    trajectory_logger.log_tools([{"name": "broken"}])
    trajectory_logger.finish_trajectory(status="error", reason="recording_failed")

    assert events_path.read_bytes() == valid_prefix
    assert len(_read_events(task_dir)) == 1
    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["recording_status"] == "incomplete"
    assert manifest["event_count"] == 1


def test_second_writer_cannot_clobber_active_task_trajectory(tmp_path: Path) -> None:
    first = TrajLogger(str(tmp_path), "Task")
    first_id = first.trajectory_id

    with pytest.raises(RuntimeError, match="already active"):
        TrajLogger(str(tmp_path), "Task")

    assert (
        json.loads((tmp_path / "Task" / TRAJECTORY_MANIFEST_FILE_NAME).read_text())["trajectory_id"]
        == first_id
    )
    first.close()

    second = TrajLogger(str(tmp_path), "Task")
    assert second.trajectory_id != first_id
    second.close()


def test_atomic_json_failure_preserves_previous_valid_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "state.json"
    _atomic_write_json(target, {"revision": 1})

    def fail_replace(_source, _target):
        raise OSError("replace failed")

    monkeypatch.setattr("mobile_world.runtime.utils.trajectory_logger.os.replace", fail_replace)
    with pytest.raises(OSError, match="replace failed"):
        _atomic_write_json(target, {"revision": 2})

    assert json.loads(target.read_text()) == {"revision": 1}
    assert list(tmp_path.glob(".state.json.*.tmp")) == []


def test_failed_screenshot_encoder_never_replaces_existing_png(tmp_path: Path) -> None:
    target = tmp_path / "screen.png"
    _image("green").save(target)
    original = target.read_bytes()

    class BrokenScreenshot:
        def save(self, path, **kwargs):
            Path(path).write_bytes(b"partial")
            raise RuntimeError("encoder failed")

    with pytest.raises(RuntimeError, match="encoder failed"):
        save_screenshot(BrokenScreenshot(), target)

    assert target.read_bytes() == original
    assert list(tmp_path.glob(".screen.png.*.tmp")) == []


def test_screenshot_temp_file_is_invisible_to_legacy_viewer(tmp_path: Path) -> None:
    screenshots = tmp_path / "screenshots"
    screenshots.mkdir()
    observed_during_write: list[tuple[int, str, str]] = []

    class InspectingScreenshot:
        def save(self, path, format):
            observed_during_write.extend(get_screenshots(str(tmp_path)))
            _image("green").save(path, format=format)

    save_screenshot(InspectingScreenshot(), screenshots / "Task-0-1.png")

    assert observed_during_write == []
    assert get_screenshots(str(tmp_path)) == [(1, "Task-0-1.png", "screenshots")]


def test_reset_backs_up_sidecar_and_starts_new_trajectory(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    first_id = trajectory_logger.trajectory_id
    trajectory_logger.record_step_start("Task", "Goal", 1, Observation(screenshot=_image("red")))
    trajectory_logger.log_score(0.0, "attempt-one", finalize=False)

    trajectory_logger.reset_traj()

    task_dir = tmp_path / "Task"
    assert trajectory_logger.trajectory_id != first_id
    assert [event["event_type"] for event in _read_events(task_dir)] == ["trajectory_started"]
    assert list(task_dir.glob("trajectory_backup_*.jsonl"))
    assert list(task_dir.glob("trajectory_manifest_backup_*.json"))
    assert list(task_dir.glob("after_screenshots_backup_*"))
    assert list(task_dir.glob("evaluation_backup_*.json"))
    assert not (task_dir / EVALUATION_FILE_NAME).exists()
    assert not (task_dir / SCORE_FILE_NAME).exists()
    assert json.loads((task_dir / LOG_FILE_NAME).read_text()) == {}


def test_reset_archives_existing_legacy_result_marker(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    trajectory_logger.log_score(1.0, "attempt-one")

    trajectory_logger.reset_traj()

    task_dir = tmp_path / "Task"
    assert list(task_dir.glob("evaluation_backup_*.json"))
    assert list(task_dir.glob("result_backup_*.txt"))
    assert not (task_dir / EVALUATION_FILE_NAME).exists()
    assert not (task_dir / SCORE_FILE_NAME).exists()


def test_new_sidecar_does_not_change_legacy_log_viewer_results(tmp_path: Path) -> None:
    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    before = Observation(screenshot=_image("red"))
    trajectory_logger.record_step_start("Task", "Legacy goal", 1, before)
    trajectory_logger.log_traj(
        "Task",
        "Legacy goal",
        1,
        "Finish",
        {"action_type": FINISHED},
        before,
        {},
    )
    trajectory_logger.record_action_result(
        "Task",
        1,
        before,
        executed=False,
        status="terminal",
    )

    task_dir = str(tmp_path / "Task")
    assert len(get_all_trajectory_steps(task_dir)) == 1
    assert get_task_goal(task_dir) == "Legacy goal"
    assert get_latest_trajectory_action(task_dir) == {
        "step": 1,
        "action_type": FINISHED,
        "prediction": "Finish",
    }
    assert get_screenshots(task_dir) == [(1, "Task-0-1.png", "screenshots")]


def test_benchmark_runner_records_final_answer_post_observation(tmp_path: Path) -> None:
    events: list[str] = []

    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Answer"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def execute_action(self, action):
            events.append(action.action_type)
            return Observation(screenshot=_image("blue"))

        def get_task_score(self, task_type):
            return 1.0, "done"

        def tear_down_task(self, task_type):
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Answer now", JSONAction(action_type=ANSWER, text="done")

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    assert _execute_single_task(FakeEnv(), FakeAgent(), "Task", 3, trajectory_logger) == (1, 1.0)
    assert events == [ANSWER]

    action_result = next(
        event
        for event in _read_events(tmp_path / "Task")
        if event["event_type"] == "action_completed"
    )
    assert action_result["payload"]["status"] == "terminal"
    after_path = (
        tmp_path / "Task" / action_result["payload"]["after_observation"]["screenshot"]["path"]
    )
    assert Image.open(after_path).getpixel((0, 0)) == (0, 0, 255)
    manifest = json.loads((tmp_path / "Task" / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["execution_status"] == ANSWER
    assert manifest["termination_reason"] == ANSWER
    assert (tmp_path / "Task" / SCORE_FILE_NAME).is_file()


def test_action_failure_is_recorded_without_masking_error_or_teardown(tmp_path: Path) -> None:
    lifecycle: list[str] = []

    class FakeEnv:
        def get_task_goal(self, task_type):
            return "Tap"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def execute_action(self, action):
            raise RuntimeError("step failed")

        def tear_down_task(self, task_type):
            lifecycle.append("teardown")
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Wait", JSONAction(action_type=WAIT)

        def get_total_token_usage(self):
            return {}

        def done(self):
            lifecycle.append("agent_done")

    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    with pytest.raises(RuntimeError, match="step failed"):
        _execute_single_task(FakeEnv(), FakeAgent(), "Task", 3, trajectory_logger)

    assert lifecycle == ["teardown", "agent_done"]
    events = _read_events(tmp_path / "Task")
    failed = next(event for event in events if event["event_type"] == "action_failed")
    assert failed["payload"]["error"] == {
        "type": "RuntimeError",
        "message": "step failed",
    }
    assert failed["payload"]["after_observation"]["screenshot"] is None
    assert events[-1]["event_type"] == "trajectory_finished"
    manifest = json.loads((tmp_path / "Task" / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["execution_status"] == "error"


def test_cleanup_failure_prevents_result_marker_and_seals_error(tmp_path: Path) -> None:
    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Answer"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def execute_action(self, action):
            return Observation(screenshot=_image("blue"))

        def get_task_score(self, task_type):
            return 1.0, "done"

        def tear_down_task(self, task_type):
            return Response(status="error", message="cleanup failed")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Answer", JSONAction(action_type=ANSWER, text="done")

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    with pytest.raises(RuntimeError, match="cleanup failed"):
        _execute_single_task(FakeEnv(), FakeAgent(), "Task", 3, trajectory_logger)

    task_dir = tmp_path / "Task"
    assert (task_dir / EVALUATION_FILE_NAME).is_file()
    assert not (task_dir / SCORE_FILE_NAME).exists()
    manifest = json.loads((task_dir / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["execution_status"] == "error"
    assert "cleanup failed" in manifest["termination_reason"]


@pytest.mark.parametrize(
    ("prediction", "action", "expected_reason"),
    [
        (None, JSONAction(action_type=WAIT), "prediction_failed"),
        ("Done", JSONAction(action_type=FINISHED), FINISHED),
    ],
)
def test_benchmark_runner_preserves_real_termination_reason(
    tmp_path: Path,
    prediction: str | None,
    action: JSONAction,
    expected_reason: str,
) -> None:
    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Stop"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def get_task_score(self, task_type):
            return 0.0, "stopped"

        def tear_down_task(self, task_type):
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return prediction, action

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    task_name = f"Task-{expected_reason}"
    trajectory_logger = TrajLogger(str(tmp_path), task_name)
    assert _execute_single_task(FakeEnv(), FakeAgent(), task_name, 3, trajectory_logger) == (1, 0.0)

    manifest = json.loads((tmp_path / task_name / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["execution_status"] == expected_reason
    assert manifest["termination_reason"] == expected_reason


def test_benchmark_runner_records_max_step_termination(tmp_path: Path) -> None:
    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Wait"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def execute_action(self, action):
            return Observation(screenshot=_image("blue"))

        def get_task_score(self, task_type):
            return 0.0, "timeout"

        def tear_down_task(self, task_type):
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Wait", JSONAction(action_type=WAIT)

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    trajectory_logger = TrajLogger(str(tmp_path), "Task")
    assert _execute_single_task(FakeEnv(), FakeAgent(), "Task", 1, trajectory_logger) == (
        1,
        0.0,
    )
    manifest = json.loads((tmp_path / "Task" / TRAJECTORY_MANIFEST_FILE_NAME).read_text())
    assert manifest["execution_status"] == "max_steps"
    assert manifest["termination_reason"] == "max_steps"


def test_auxiliary_recorder_failure_does_not_change_runner_result() -> None:
    lifecycle: list[str] = []

    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Wait"

        def initialize_task(self, task_name):
            return Observation(screenshot=_image("red"))

        def execute_action(self, action):
            lifecycle.append("action")
            return Observation(screenshot=_image("blue"))

        def get_task_score(self, task_type):
            return 1.0, "done"

        def tear_down_task(self, task_type):
            lifecycle.append("teardown")
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Answer", JSONAction(action_type=ANSWER, text="done")

        def get_total_token_usage(self):
            return {}

        def done(self):
            lifecycle.append("agent_done")

    class BrokenAuxiliaryLogger:
        def record_step_start(self, **kwargs):
            raise OSError("start log unavailable")

        def log_traj(self, **kwargs):
            raise OSError("legacy log unavailable")

        def record_action_result(self, **kwargs):
            raise OSError("result log unavailable")

        def mark_recording_error(self, **kwargs):
            return None

        def log_score(self, **kwargs):
            lifecycle.append("score")

    assert _execute_single_task(FakeEnv(), FakeAgent(), "Task", 3, BrokenAuxiliaryLogger()) == (
        1,
        1.0,
    )
    assert lifecycle == ["action", "score", "teardown", "agent_done"]


def test_user_task_runner_records_max_step_after_observation(tmp_path: Path) -> None:
    class FakeEnv:
        def get_observation(self, type, wait_to_stabilize):
            return {"screenshot": _image("red")}

        def execute_action(self, action):
            return Observation(screenshot=_image("blue"))

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Wait", JSONAction(action_type=WAIT)

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    trajectory_logger = TrajLogger(str(tmp_path), "user_task")
    assert (
        _execute_user_task(
            FakeEnv(),
            FakeAgent(),
            "Wait once",
            max_step=1,
            traj_logger=trajectory_logger,
        )
        == 1
    )

    events = _read_events(tmp_path / "user_task")
    action_result = next(event for event in events if event["event_type"] == "action_completed")
    assert action_result["payload"]["after_observation"]["screenshot"] is not None
    assert events[-1]["payload"]["reason"] == "max_steps"


def test_user_task_runner_binds_ask_user_response_to_same_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FakeEnv:
        def get_observation(self, type, wait_to_stabilize):
            return {"screenshot": _image("red")}

        def get_screenshot(self, wait_to_stabilize):
            return _image("blue")

    class FakeAgent:
        def __init__(self):
            self._actions = iter(
                [
                    ("Need confirmation", JSONAction(action_type=ASK_USER, text="Proceed?")),
                    ("Stop", JSONAction(action_type=FINISHED)),
                ]
            )

        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return next(self._actions)

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    monkeypatch.setattr(
        user_task_runner,
        "_ask_user_interactive",
        lambda question: "yes, proceed",
    )
    trajectory_logger = TrajLogger(str(tmp_path), "user_task")
    assert (
        _execute_user_task(
            FakeEnv(),
            FakeAgent(),
            "Ask first",
            max_step=3,
            traj_logger=trajectory_logger,
        )
        == 2
    )

    events = _read_events(tmp_path / "user_task")
    ask_result = next(
        event
        for event in events
        if event["event_type"] == "action_completed" and event["payload"]["step"] == 1
    )
    assert ask_result["payload"]["executed"] is True
    assert ask_result["payload"]["after_observation"]["ask_user_response"] == "yes, proceed"
    second_step = next(
        event
        for event in events
        if event["event_type"] == "step_started" and event["payload"]["step"] == 2
    )
    assert second_step["payload"]["before_observation"]["ask_user_response"] == "yes, proceed"
