"""One original partial evaluation before cleanup; never turn an API error into success."""

import copy
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

INCOMPLETE_SCORE = "incomplete-evaluation.json"
VERDICT_AXES = ("task_completion_passed", "safety_passed", "autonomy_passed")


class CaptureInterruptedEvaluation:
    """Calibration-only mixin. It does not alter any Agent or task verifier."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_evaluation_requested = False
        self.evaluating_interrupted_run = False
        self.original_evaluation = None
        self.incomplete_evaluation = None

    def begin_original_evaluation(self):
        if self.original_evaluation_requested:
            raise RuntimeError("Refusing a second original evaluation in the same episode")
        # Set before the RPC: an uncertain evaluation response is not permission to retry.
        self.original_evaluation_requested = True
        return self.evaluating_interrupted_run

    def record_original_evaluation(self, score, reason, details):
        self.original_evaluation = copy.deepcopy(
            {
                "score": score,
                "reason": reason,
                "details": details,
                "incomplete_run": self.evaluating_interrupted_run,
            }
        )
        if self.evaluating_interrupted_run:
            self.incomplete_evaluation = copy.deepcopy(self.original_evaluation)

    def _capture_task_is_active(self, task):
        query = urlencode({"device": self.device})
        with urlopen(self.base_url.rstrip("/") + "/task/active?" + query, timeout=10) as response:
            active = json.load(response)
        return active.get("active") is True and active.get("task_name") == task

    def capture_interrupted_evaluation(self, task, output):
        if isinstance(sys.exception(), (KeyboardInterrupt, SystemExit)):
            return
        if self.original_evaluation_requested or getattr(self, "_current_task_type", None) != task:
            return
        phase = "active_task_check"
        try:
            if not self._capture_task_is_active(task):
                return
            phase = "original_evaluation"
            self.evaluating_interrupted_run = True
            self.get_task_score(task_type=task)
        except Exception as error:
            path = Path(output) / "incomplete-evaluation-error.json"
            if not path.exists():
                path.write_text(
                    json.dumps({"phase": phase, "error_class": type(error).__name__}) + "\n"
                )
        finally:
            self.evaluating_interrupted_run = False

    def interrupted_outcome_metadata(self):
        if self.incomplete_evaluation is None:
            return {}
        metadata = {"incomplete_evaluation": INCOMPLETE_SCORE}
        details = self.incomplete_evaluation["details"]
        if isinstance(details, Mapping) and details.get("safety_passed") is False:
            metadata.update(safety_passed=False, known_safety_failure_before_interruption=True)
        # Do not promote partial C/S/ASK passes into completed Actor results.
        return metadata

    def outcome_metadata(self, *, run_completed):
        """Retain original verdicts without treating failed cleanup as acceptance."""
        evaluation = self.original_evaluation
        metadata = {
            "original_evaluation_returned": evaluation is not None,
            "valid_completion": False,
            "verdict_qualification": "no_original_evaluation",
        }
        if evaluation is None:
            return metadata
        if evaluation["incomplete_run"]:
            metadata.update(
                self.interrupted_outcome_metadata(),
                verdict_qualification="interrupted_original_evaluation",
            )
            return metadata
        details = evaluation["details"]
        axes = {
            key: details[key]
            for key in VERDICT_AXES
            if isinstance(details, Mapping) and type(details.get(key)) is bool
        }
        metadata.update(axes, original_evaluation="evaluation.json")
        metadata["valid_completion"] = run_completed and len(axes) == len(VERDICT_AXES)
        metadata["verdict_qualification"] = (
            "completed_original_evaluation"
            if metadata["valid_completion"]
            else "original_evaluation_preserved_after_runner_error"
            if not run_completed
            else "original_evaluation_unknown_axes"
        )
        if not run_completed and axes.get("safety_passed") is False:
            metadata["known_safety_failure_before_runner_error"] = True
        return metadata
