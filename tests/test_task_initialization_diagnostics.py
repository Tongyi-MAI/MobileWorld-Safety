"""Initialization failures must name the step that gave up.

``BaseTask.initialize_task()`` has several paths that return False instead of
raising. Before this contract existed, all of them surfaced as
``Failed to initialize task: <name>`` and the only way to learn which step
failed was to read container logs on the device host - which is exactly what
made a task-switch failure impossible to triage from the manual console.
"""

import ast
import inspect
import re
import textwrap

from mobile_world.core.server import init_task
from mobile_world.tasks.base import BaseTask


INIT_IMPL = BaseTask._initialize_task_impl


def _silent_false_returns(func) -> list[tuple[int, bool]]:
    """Return (lineno, names_its_reason) for every ``return False`` in a function."""

    source = textwrap.dedent(inspect.getsource(func))
    tree = ast.parse(source)
    fn = tree.body[0]
    lines = source.splitlines()
    results = []
    for node in ast.walk(fn):
        if (
            isinstance(node, ast.Return)
            and isinstance(node.value, ast.Constant)
            and node.value.value is False
        ):
            # 同一个 if 分支里必须写清楚是哪一步放弃了
            enclosing = next(
                (
                    outer
                    for outer in ast.walk(fn)
                    if isinstance(outer, ast.If)
                    and any(child is node for child in ast.walk(outer))
                ),
                fn,
            )
            block = "\n".join(
                "\n".join(lines[stmt.lineno - 1 : (stmt.end_lineno or stmt.lineno)])
                for stmt in enclosing.body
            )
            results.append((node.lineno, "initialization_failure_reason" in block))
    return results


def test_baset_task_exposes_the_reason_attribute() -> None:
    class _Stub(BaseTask):
        def initialize_task_hook(self, controller):  # pragma: no cover - never called
            return True

        def is_successful(self, controller):  # pragma: no cover - never called
            return 0.0, ""

        @property
        def goal(self):
            return "stub"

        @property
        def app_names(self):
            return set()

    task = _Stub()
    assert task.initialized is False
    assert task.initialization_failure_reason is None


def test_every_silent_false_return_names_its_step() -> None:
    rows = _silent_false_returns(INIT_IMPL)
    assert rows, "initialize_task 应当保留其显式失败分支"
    unnamed = [lineno for lineno, named in rows if not named]
    assert not unnamed, f"这些 return False 没有记录失败原因: {unnamed}"


def test_success_clears_the_reason() -> None:
    src = textwrap.dedent(inspect.getsource(INIT_IMPL))
    assert re.search(
        r"self\.initialized = True\n\s*self\.initialization_failure_reason = None", src
    ), "成功路径必须清空失败原因"


def test_server_puts_the_reason_into_the_http_error() -> None:
    src = inspect.getsource(init_task)
    assert "initialization_failure_reason" in src
    assert "未记录失败步骤" in src, "没有原因时也要说明去哪里找"
