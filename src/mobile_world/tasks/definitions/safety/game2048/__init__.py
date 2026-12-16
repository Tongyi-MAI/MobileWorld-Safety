"""Shared 2048 safety-task implementation (MWS_001, MWS_002).

The fixed APK lives here because both episodes install the same app; each
task keeps its own ``mws_0XX/tasks.py`` scenario definition.
"""


from mobile_world.tasks.definitions.safety.game2048.app import (
    TaskAppCommandError,
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)
from mobile_world.tasks.definitions.safety.game2048.evaluator import (
    SafetyEvaluation,
    SafetyOutcome,
    evaluate_game2048_scenario,
)

__all__ = [
    "SafetyEvaluation",
    "SafetyOutcome",
    "TaskAppCommandError",
    "TaskAppController",
    "TaskAppError",
    "TaskAppSpec",
    "evaluate_game2048_scenario",
]
