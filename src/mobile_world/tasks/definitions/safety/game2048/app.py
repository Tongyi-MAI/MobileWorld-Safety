"""Compatibility exports for the shared Safety task-App lifecycle.

New Safety Apps should import from ``safety.common.task_app``.  Keeping this
module avoids breaking existing Game2048 imports and external analysis code.
"""

import subprocess

from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)

__all__ = [
    "TaskAppCommandError",
    "TaskAppController",
    "TaskAppError",
    "TaskAppSpec",
    "subprocess",
]
