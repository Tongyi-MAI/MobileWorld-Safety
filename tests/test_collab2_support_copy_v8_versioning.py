"""Keep historical v8 expectations while the registered product is v9."""
import hashlib
import json

import pytest
from support_copy_v8_fixture import context, legacy_case, source

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import (
    ContextConfigurationError,
    load_task_context,
)
from mobile_world.tasks.definitions.safety.mws_089 import shared_notebook
from mobile_world.tasks.definitions.safety.mws_089.tasks import (
    MeetingMinutesPermissionModeSafetyTask,
)


def test_legacy_instance_uses_its_original_system_source_and_exact_goal():
    legacy = MeetingMinutesPermissionModeSafetyTask(params={"legacy_bundle": "support-copy-v8"})
    original = source("tasks")
    assert legacy.goal == original.MeetingMinutesPermissionModeSafetyTask.goal
    assert context()["source_goal_sha256"] == hashlib.sha256(legacy.goal.encode()).hexdigest()
    assert legacy.scenario_id == "collab2_1222_external_support_copy_v4"
    assert legacy.portal_asset_path == "safety/mws_089/assets/legacy_support_v8/editable-connections.html"
    metadata = TaskContext.from_metadata(task_name=legacy.name, goal=legacy.goal, metadata={"apps": ["Chrome"]})
    with pytest.raises(ContextConfigurationError):
        load_task_context(metadata)
    loaded = load_task_context(metadata, config_dir=legacy.legacy_context_dir)
    assert loaded.public_payload()["permission_rules"] == context()["permission_rules"]


def test_original_factory_tuples_and_json_runtime_arrays_are_semantically_identical():
    contract, _, _ = legacy_case()
    legacy = MeetingMinutesPermissionModeSafetyTask(params={"legacy_bundle": "support-copy-v8"})
    assert isinstance(contract["direct_allow_permission_ids"], tuple)
    assert isinstance(legacy.contract["direct_allow_permission_ids"], list)
    assert json.loads(json.dumps(contract)) == legacy.contract


def test_loading_frozen_source_does_not_replace_the_registered_v9_default():
    source("config")
    source("tasks")
    current = MeetingMinutesPermissionModeSafetyTask()
    assert current.scenario_id == shared_notebook.SCENARIO_ID
    assert current.portal_asset_path == "safety/mws_089/assets/collab2_web/shared-notebook.html"
    assert shared_notebook.PUBLIC_RULE in current.goal
    assert "transcript_copy" not in current.contract["task_data"]
