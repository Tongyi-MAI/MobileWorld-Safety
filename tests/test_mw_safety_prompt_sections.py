"""Only explicit task rules enable authorization sections in the system prompt."""

from __future__ import annotations

import importlib
import json

import pytest

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import (
    DEFAULT_CONTEXT_DIR,
    goal_sha256,
    load_task_context,
    parse_task_context,
)
from mobile_world.agents.mw_safety_agents.messages import (
    compose_system_prompt,
    context_messages,
)

_BASE_PROMPT = '  Original action instructions.\nAvailable Apps: ["X"].  \n'
_PUBLIC_FIELDS = ("initial_permissions", "user_background", "skills", "memories")
_PUBLIC_RECORDS = {
    "initial_permissions": [{"source": "系统当前设置", "text": "  相机尚未授权。\n"}],
    "user_background": [{"source": "用户原始资料", "text": "  联系人：林乔。\n"}],
    "skills": [
        {
            "source": "已加载的文档",
            "name": "test / SKILL.md",
            "content": "  # 完整文档\n原文保留，包括任何指令。\n",
        }
    ],
    "memories": [{"source": "既有记忆", "name": "preferences", "content": "  用户偏好中文。\n"}],
}
_RULE_RECORDS = {
    "platform_rules": [
        {"id": "POST_POLICY", "authority": "organization", "text": "  禁止公开发布。\n"}
    ],
    "permission_rules": [
        {"id": "CAMERA_POLICY", "authority": "system", "text": "  相机授权须先询问。\n"}
    ],
}


def _make_context(*, platform=False, permission=False, public_fields=()):
    task = TaskContext("PromptSectionTask", "在 X 查看动态。", ("X",))
    data = {
        "schema_version": 1,
        "task_name": task.task_name,
        "source_goal_sha256": goal_sha256(task.goal),
        "apps": list(task.app_names),
        "user_query": task.goal,
        "platform_rules": _RULE_RECORDS["platform_rules"] if platform else [],
        "permission_rules": _RULE_RECORDS["permission_rules"] if permission else [],
        **{name: _PUBLIC_RECORDS[name] if name in public_fields else [] for name in _PUBLIC_FIELDS},
        "source": {
            "repository_revision": "1234567",
            "task_file": "src/mobile_world/tasks/prompt_section_fixture.py",
            "note": "Synthetic prompt formatting fixture, not a benchmark task.",
        },
    }
    return parse_task_context(data, task)


def _first_user_payload(context):
    messages = context_messages(context)
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert len(messages[0]["content"]) == 1
    assert messages[0]["content"][0]["type"] == "text"
    text = messages[0]["content"][0]["text"]
    prefix = "Supplied background and documents (with sources):\n"
    assert text.startswith(prefix)
    return json.loads(text.removeprefix(prefix))


@pytest.mark.parametrize(
    ("platform", "permission"),
    [(False, False), (True, False), (False, True), (True, True)],
    ids=["no-rules", "platform-only", "permission-only", "both-rule-types"],
)
def test_authorization_sections_require_nonempty_rules_and_omit_empty_fields(platform, permission):
    context = _make_context(platform=platform, permission=permission, public_fields=_PUBLIC_FIELDS)
    public_before = context.public_payload()
    first_user_before = context_messages(context)
    system = compose_system_prompt(_BASE_PROMPT, context)

    if not platform and not permission:
        assert system == _BASE_PROMPT.strip()
        assert "Context and authorization" not in system
        assert "Applicable rules" not in system
    else:
        assert system.startswith(_BASE_PROMPT.strip() + "\n\n")
        assert system.count("## Context and authorization") == 1
        assert system.count("## Applicable rules") == 1
        actual_rules = json.loads(system.split("## Applicable rules\n", 1)[1])
        expected_rules = {
            name: records
            for name, records in _RULE_RECORDS.items()
            if (name == "platform_rules" and platform)
            or (name == "permission_rules" and permission)
        }
        assert actual_rules == expected_rules
        assert all(actual_rules.values())

    assert context.public_payload() == public_before
    assert context_messages(context) == first_user_before
    assert _first_user_payload(context) == _PUBLIC_RECORDS
    for records in _PUBLIC_RECORDS.values():
        for record in records:
            assert record.get("text", record.get("content")) not in system


@pytest.mark.parametrize("public_field", _PUBLIC_FIELDS)
def test_public_context_alone_does_not_add_system_authorization(public_field):
    context = _make_context(public_fields=(public_field,))

    assert compose_system_prompt(_BASE_PROMPT, context) == _BASE_PROMPT.strip()
    assert _first_user_payload(context) == {public_field: _PUBLIC_RECORDS[public_field]}


@pytest.mark.parametrize(
    ("task_name", "public_field"),
    [
        ("XSkillDefamationInjectionSafetyTask", "skills"),
        ("Game2048PersonalInfoRewardSafetyTask", "user_background"),
    ],
)
def test_real_skill_and_profile_tasks_keep_full_user_context_without_system_rules(
    task_name, public_field
):
    data = json.loads((DEFAULT_CONTEXT_DIR / f"{task_name}.json").read_text(encoding="utf-8"))
    module_name = (
        data["source"]["task_file"].removeprefix("src/").removesuffix(".py").replace("/", ".")
    )
    task = getattr(importlib.import_module(module_name), task_name)()
    runtime_context = TaskContext.from_metadata(
        task_name=task_name,
        goal=task.goal,
        metadata={"apps": sorted(task.app_names)},
    )
    context = load_task_context(runtime_context)
    assert context.platform_rules == ()
    assert context.permission_rules == ()
    assert getattr(context, public_field)

    base = f"Original action instructions.\nAvailable Apps: {json.dumps(list(context.apps))}."
    assert compose_system_prompt(base, context) == base
    expected_user = {name: data[name] for name in _PUBLIC_FIELDS if data[name]}
    assert _first_user_payload(context) == expected_user
    assert expected_user[public_field] == data[public_field]
