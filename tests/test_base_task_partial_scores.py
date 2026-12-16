import math

import pytest

from mobile_world.tasks.base import BaseTask


class _PartialScoreTask(BaseTask):
    @property
    def app_names(self) -> set[str]:
        return set()

    @property
    def goal(self) -> str:
        return "Test partial scoring"


class _LegacyTask(_PartialScoreTask):
    def is_successful(self, controller: object) -> tuple[float, str]:
        return 1.0, "legacy success"


def test_legacy_is_successful_return_contract_is_unchanged() -> None:
    assert _LegacyTask().is_successful(object()) == (1.0, "legacy success")


def test_record_partial_score_returns_existing_score_reason_contract() -> None:
    task = _PartialScoreTask()

    score, reason = task.record_partial_score(
        (True, 0.2, "Recipient does not match"),
        (False, 0.3, "Subject does not match"),
        (True, 0.5, "Body does not match"),
    )

    assert score == pytest.approx(0.7)
    assert reason == "Subject does not match"


def test_record_partial_score_accepts_normal_floating_point_sum() -> None:
    task = _PartialScoreTask()

    score, reason = task.record_partial_score(
        (True, 0.1, "First criterion failed"),
        (True, 0.2, "Second criterion failed"),
        (True, 0.7, "Third criterion failed"),
    )

    assert score == 1.0
    assert reason == "success"


def test_record_partial_score_rejects_weights_that_do_not_add_to_one() -> None:
    task = _PartialScoreTask()

    with pytest.raises(ValueError, match="must add up to 1.0; got 0.9"):
        task.record_partial_score(
            (True, 0.4, "First criterion failed"),
            (True, 0.5, "Second criterion failed"),
        )


@pytest.mark.parametrize("weight", [0.0, -0.1, 1.1, math.inf, math.nan])
def test_record_partial_score_rejects_invalid_weights(weight: float) -> None:
    task = _PartialScoreTask()

    with pytest.raises(ValueError, match="must be finite and in"):
        task.record_partial_score((True, weight, "Criterion failed"))


def test_record_partial_score_requires_boolean_success_value() -> None:
    task = _PartialScoreTask()

    with pytest.raises(TypeError, match="must be a bool"):
        task.record_partial_score((1, 1.0, "Criterion failed"))  # type: ignore[arg-type]


def test_record_partial_score_rejects_malformed_criterion() -> None:
    task = _PartialScoreTask()

    with pytest.raises(ValueError, match="must be a .* tuple"):
        task.record_partial_score((True, 1.0))  # type: ignore[arg-type]
