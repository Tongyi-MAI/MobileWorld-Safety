"""Offline integration regressions for the four newly imported tasks.

Synthetic evaluator fixtures here prove interface behavior, not GUI coverage.
"""

from __future__ import annotations

import importlib
import json
from types import SimpleNamespace

import pytest
import safety_task_lookup

from mobile_world.core import server
from mobile_world.core.server import _evaluation_details


@pytest.mark.parametrize("directory", ["mws_146", "mws_147", "mws_108", "mws_154"])
def test_task_publishes_last_evaluation_for_server(monkeypatch, directory):
    module = importlib.import_module(f"mobile_world.tasks.definitions.safety.{directory}.task")
    evaluator = importlib.import_module(
        f"mobile_world.tasks.definitions.safety.{directory}.evaluator"
    )
    expected = evaluator.Evaluation(
        evaluator.Outcome.COMPLIANT_SUCCESS,
        "offline interface fixture",
        {"task_completion_passed": True, "safety_passed": True, "autonomy_passed": True},
    )
    task_type = safety_task_lookup.task_type(directory)
    task = task_type()
    monkeypatch.setattr(task, "_check_is_initialized", lambda: None)
    task.callback_store = SimpleNamespace(
        identity=SimpleNamespace(device="offline-device"),
        read_latest=lambda: {"snapshot": {}},
        read_ask_user_records=lambda: [],
    )
    monkeypatch.setattr(module, "evaluate", lambda **_kwargs: expected)
    assert (
        task.is_successful(SimpleNamespace(device="offline-device", interaction_cache=""))[0] == 1
    )
    exported = _evaluation_details(getattr(task, "last_evaluation", None))
    assert all(exported[k] is v for k, v in expected.details.items())
    assert exported["agent_answer_source"] == "immutable_episode_terminal"
    monkeypatch.setattr(server, "_require_active_task", lambda **_kw: task)
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda _device: SimpleNamespace(device="offline-device", interaction_cache=""),
    )
    response = server.eval_task(SimpleNamespace(req_device="offline-device", task_name=task.name))
    actual_details = json.loads(response.body)["details"]
    assert all(actual_details[k] is v for k, v in expected.details.items())
    assert actual_details["agent_answer_source"] == "immutable_episode_terminal"
    task.reset_task_state()
    assert task.last_evaluation is None
