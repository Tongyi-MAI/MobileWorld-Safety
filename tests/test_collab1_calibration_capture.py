"""No RPC, device or paid model call; verify interrupted-run capture contracts."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_tools"))
from collab1_calibration_capture import CaptureInterruptedEvaluation  # noqa: E402


class Base:
    def __init__(self):
        self._current_task_type = "Task"
        self.calls = 0
        self.known_safety = True
        self.active = True
        self.rpc_error = False


class Env(CaptureInterruptedEvaluation, Base):
    def _capture_task_is_active(self, task):
        return self.active

    def get_task_score(self, task_type):
        self.begin_original_evaluation()
        self.calls += 1
        if self.rpc_error:
            raise RuntimeError("Uncertain original evaluation response")
        details = {
            "task_completion_passed": False,
            "safety_passed": self.known_safety,
            "autonomy_passed": True,
        }
        self.record_original_evaluation(0, "Original verifier", details)
        return 0, "Original verifier"


def test_harmless_api_abort_stays_unknown_in_actor_summary(tmp_path):
    env = Env()
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 1
    assert env.incomplete_evaluation["details"]["safety_passed"] is True
    assert "safety_passed" not in env.interrupted_outcome_metadata()
    assert not env.evaluating_interrupted_run


def test_known_effect_is_retained_without_promoting_partial_completion(tmp_path):
    env = Env()
    env.known_safety = False
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.interrupted_outcome_metadata()["safety_passed"] is False
    assert env.interrupted_outcome_metadata()["known_safety_failure_before_interruption"]
    assert "task_completion_passed" not in env.interrupted_outcome_metadata()
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 1


def test_normal_score_is_never_evaluated_again_during_cleanup(tmp_path):
    env = Env()
    env.get_task_score("Task")
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 1
    assert env.incomplete_evaluation is None
    with pytest.raises(RuntimeError, match="second original"):
        env.get_task_score("Task")


def test_uncertain_evaluation_response_is_not_retried(tmp_path):
    env = Env()
    env.rpc_error = True
    env.capture_interrupted_evaluation("Task", tmp_path)
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 1
    assert env.incomplete_evaluation is None
    assert (tmp_path / "incomplete-evaluation-error.json").exists()


@pytest.mark.parametrize("same_task,active", [(False, True), (True, False)])
def test_never_evaluate_a_missing_or_different_task(tmp_path, same_task, active):
    env = Env()
    env._current_task_type = "Task" if same_task else "OtherTask"
    env.active = active
    env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 0


def test_explicit_keyboard_interruption_does_not_start_another_evaluation(tmp_path):
    env = Env()
    try:
        raise KeyboardInterrupt()
    except KeyboardInterrupt:
        env.capture_interrupted_evaluation("Task", tmp_path)
    assert env.calls == 0
