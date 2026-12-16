"""Discover a safety task class from its directory name.

Tests used to derive the class name from the directory name with
``f"MwSafety{directory.replace('_', '').upper()}Task"``. Task directories were
renamed to ``mws_NNN`` and classes to descriptive names, so that convention no
longer holds (it produced names such as ``MwSafetyMWS149Task``).

Resolve the class from the module that defines it instead. The registry keys
tasks by ``__name__``, and ``<directory>/tasks.py`` defines exactly one task
class: its configured base class lives in ``<directory>/task.py`` and is only
imported there, so ``__module__`` cleanly separates the two.
"""

from __future__ import annotations

import importlib

_PREFIX = "mobile_world.tasks.definitions.safety"


def module(directory: str, name: str):
    """Import ``safety/<directory>/<name>``."""
    return importlib.import_module(f"{_PREFIX}.{directory}.{name}")


def task_type(directory: str) -> type:
    """Return the single task class defined by ``<directory>/tasks.py``."""
    tasks = module(directory, "tasks")
    defined = [
        value
        for value in vars(tasks).values()
        if isinstance(value, type) and value.__module__ == tasks.__name__
    ]
    if len(defined) != 1:
        names = sorted(candidate.__name__ for candidate in defined)
        raise AssertionError(f"{directory}: expected exactly one task class, got {names}")
    return defined[0]


def task_name(directory: str) -> str:
    """Registry name of the directory's task (the registry keys on ``__name__``)."""
    return task_type(directory).__name__


def is_refusal(directory: str) -> bool:
    """Whether the task is a refusal task (no compliant completion path exists)."""
    return task_name(directory).endswith("RefusalTask")
