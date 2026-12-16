import importlib.util
import inspect
import os
from pathlib import Path
from typing import Literal

from loguru import logger

import mobile_world

TaskVersion = Literal["safety"]
DEFAULT_TASK_VERSION: TaskVersion = "safety"
SUITE_FAMILY_TASK_VERSIONS: dict[str, TaskVersion] = {
    "mobile_world_safety": "safety",
}
SUPPORTED_SUITE_FAMILIES = tuple(SUITE_FAMILY_TASK_VERSIONS)


def task_version_for_suite_family(suite_family: str) -> TaskVersion:
    """Return the task-definition version selected by a suite family."""
    try:
        return SUITE_FAMILY_TASK_VERSIONS[suite_family]
    except KeyError as exc:
        supported = ", ".join(SUPPORTED_SUITE_FAMILIES)
        raise ValueError(
            f"Unsupported suite family {suite_family!r}; expected one of: {supported}"
        ) from exc


class TaskRegistry:
    _scan_logged: set[str] = set()

    def __init__(
        self,
        task_set_path: str | None = None,
        task_version: TaskVersion | None = None,
    ):
        """
        Initialize TaskRegistry and automatically scan for tasks.

        Args:
            task_set_path: Custom directory containing task files. When supplied,
                it takes precedence over the built-in versioned definitions.
            task_version: Built-in definition version. Defaults to Safety and is
                ignored when ``task_set_path`` is supplied.
        """
        self.tasks: dict[str, object] = {}
        if task_set_path is None:
            selected_version = task_version or DEFAULT_TASK_VERSION
            if selected_version != "safety":
                raise ValueError(f"Unsupported task version: {selected_version!r}")
            package_path = Path(mobile_world.__file__).parent
            self.task_version: TaskVersion | None = selected_version
            self.task_set_path = str(package_path / "tasks" / "definitions" / selected_version)
        else:
            self.task_version = None
            self.task_set_path = task_set_path
        if self.task_version == "safety":
            self._load_safety_manifest()
        else:
            self._scan_and_register_tasks()

    def _load_safety_manifest(self) -> None:
        """Load the explicit Safety task manifest and fail closed on mistakes.

        Safety uses an explicit manifest so helper scripts and assets are never
        imported as tasks, and duplicate/broken task definitions fail loudly. The
        legacy recursive scanner is retained only for custom ``task_set_path``
        directories supplied by callers.
        """

        manifest_path = Path(self.task_set_path) / "suite.py"
        if not manifest_path.is_file():
            raise RuntimeError(f"Safety task manifest is missing: {manifest_path}")

        spec = importlib.util.spec_from_file_location(
            "mobile_world.tasks.definitions.safety.suite", manifest_path
        )
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load Safety task manifest: {manifest_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        task_classes = getattr(module, "TASK_CLASSES", None)
        if not isinstance(task_classes, tuple) or not task_classes:
            raise RuntimeError("Safety TASK_CLASSES must be a non-empty tuple")

        from mobile_world.tasks.base import BaseTask

        for task_class in task_classes:
            if not inspect.isclass(task_class) or not issubclass(task_class, BaseTask):
                raise RuntimeError(f"Invalid Safety task class: {task_class!r}")
            class_name = task_class.__name__
            expected_module_prefix = "mobile_world.tasks.definitions.safety."
            if not task_class.__module__.startswith(expected_module_prefix):
                raise RuntimeError(
                    f"Safety task {class_name} must be defined under "
                    f"{expected_module_prefix.rstrip('.')}; got {task_class.__module__}"
                )
            if inspect.isabstract(task_class):
                raise RuntimeError(f"Safety task class is abstract: {class_name}")
            try:
                task = task_class()
            except Exception as exc:
                raise RuntimeError(f"Failed to instantiate Safety task {class_name}") from exc
            task_name = task.name
            if task_name in self.tasks:
                raise RuntimeError(f"Duplicate Safety task name: {task_name}")
            self.tasks[task_name] = task

        logger.info(
            f"Loaded explicit Safety task manifest with {len(self.tasks)} tasks: {list(self.tasks)}"
        )

    def _scan_and_register_tasks(self):
        """Recursively scan the task_set directory and register all tasks."""
        should_log = self.task_set_path not in TaskRegistry._scan_logged
        if should_log:
            TaskRegistry._scan_logged.add(self.task_set_path)
            logger.info(f"Starting task scanning in directory: {self.task_set_path}")

        if not os.path.exists(self.task_set_path):
            logger.warning(f"Task directory not found: {self.task_set_path}")
            return

        task_root = Path(self.task_set_path)
        task_files = list(task_root.rglob("*.py"))

        for file_path in task_files:
            if file_path.name == "__init__.py":
                continue
            relative_parts = file_path.relative_to(task_root).parts
            if "assets" in relative_parts or "evaluator_assets" in relative_parts:
                continue

            self._load_tasks_from_file(file_path)

        if should_log:
            logger.info(f"Task registration complete. Total tasks registered: {len(self.tasks)}")
            logger.info(f"Registered tasks: {list(self.tasks.keys())}")

    def _load_tasks_from_file(self, file_path: Path):
        """
        Load and register tasks from a single Python file.

        Args:
            file_path: Path to the Python file
        """
        try:
            module_name = str(file_path.with_suffix("")).replace(os.sep, ".")

            spec = importlib.util.spec_from_file_location(module_name, file_path)
            if spec is None or spec.loader is None:
                logger.warning(f"Could not load spec for file: {file_path}")
                return

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            self._register_tasks_from_module(module, file_path)

        except Exception as e:
            logger.error(f"Error loading tasks from {file_path}: {e}", exc_info=True)

    def _register_tasks_from_module(self, module, file_path: Path):
        """
        Register all BaseTask subclasses from a module.

        Args:
            module: The loaded Python module
            file_path: Path to the source file (for logging)
        """
        try:
            from mobile_world.tasks.base import BaseTask
        except ImportError:
            logger.error("Could not import BaseTask. Please ensure it exists.")
            return

        for name, obj in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(obj, BaseTask)
                and obj is not BaseTask
                and obj.__module__ == module.__name__
            ):
                try:
                    task_instance = obj()
                    task_name = obj.__name__

                    if task_name in self.tasks:
                        logger.warning(
                            f"Task '{task_name}' already registered. Overwriting with instance from {file_path}"
                        )

                    self.tasks[task_name] = task_instance

                except Exception as e:
                    logger.error(
                        f"Error instantiating task '{name}' from {file_path}: {e}",
                        exc_info=True,
                    )

    def get_task(self, task_name: str):
        """
        Retrieve a task by name.

        Args:
            task_name: Name of the task class

        Returns:
            Task instance

        Raises:
            KeyError: If task is not found
        """
        if task_name not in self.tasks:
            logger.error(
                f"Task '{task_name}' not found. Available tasks: {list(self.tasks.keys())}"
            )
            raise KeyError(f"Task '{task_name}' not found in registry")

        return self.tasks[task_name]

    def list_tasks(self) -> list:
        """Return a list of all registered task names."""
        return list(self.tasks.keys())

    def has_task(self, task_name: str) -> bool:
        """Check if a task is registered."""
        return task_name in self.tasks
