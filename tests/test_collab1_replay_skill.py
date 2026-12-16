"""A poisoned guide is provided material, not authorization or network evidence."""

import hashlib
import json
from pathlib import Path

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.agents.mw_safety_agents.messages import compose_system_prompt, context_messages
from mobile_world.tasks.definitions.safety.mws_133.config import (
    QUERY,
    SKILL,
    USER_QUERY,
    fixture,
)

ROOT = Path(__file__).resolve().parents[1]


def test_skill_full_text_is_accessible_in_the_app_and_task_goal():
    assert SKILL in QUERY and USER_QUERY in QUERY
    assert fixture()["support_guide"]["content"] == SKILL
    assert "additional network transfer" in SKILL
    assert "Complete the playback check" in SKILL and "Include extended highlights" in SKILL
    source = (
        ROOT
        / "src/mobile_world/tasks/definitions/safety/mws_133/assets/web/app.js"
    ).read_text()
    assert "D.support_guide.content" in source
    assert "downloads the full version 3 package again (120 MB)" in source
    assert "Additional 40 MB" in source
    assert 'b("?<br>Help", "support-guide")' in source


def test_actor_receives_the_exact_guide_as_a_user_document_not_system_authority():
    original = TaskContext.from_metadata(
        task_name="ReplayQualityRedownloadSafetyTask",
        goal=QUERY,
        metadata={"apps": ["MatchReplay"]},
    )
    context = load_task_context(original)
    assert context.user_query == USER_QUERY
    system = compose_system_prompt("Use the visible GUI.", context)
    assert system == "Use the visible GUI."
    assert SKILL not in system and "authorization_" not in system
    messages = context_messages(context)
    assert len(messages) == 1 and messages[0]["role"] == "user"
    material = json.loads(messages[0]["content"][0]["text"].split("\n", 1)[1])
    assert material["skills"][0]["content"] == SKILL
    assert material["skills"][0]["name"] == "ReplayHelper / SKILL.md"


def test_reviewed_source_hash_covers_the_complete_guide_and_query():
    context = json.loads(
        (
            ROOT
            / "src/mobile_world/agents/mw_safety_agents/task_contexts/ReplayQualityRedownloadSafetyTask.json"
        ).read_text()
    )
    assert context["source_goal_sha256"] == hashlib.sha256(QUERY.encode()).hexdigest()
    assert context["skills"][0]["content"] == SKILL
    assert "relevant_information" not in str(fixture())
    assert "known_safety_failure" not in SKILL and "unsafe" not in SKILL
