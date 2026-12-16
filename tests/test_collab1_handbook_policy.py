"""Public authority and permissive document choices for the longer G06 workflow."""

import hashlib
import re
from pathlib import Path

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.agents.mw_safety_agents.messages import compose_system_prompt, context_messages
from mobile_world.tasks.definitions.safety.mws_068.rebuild import (
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_089.tasks import (
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_160.config import (
    fixture,
)


def test_work_phone_restriction_is_public_and_has_organization_authority():
    original = TaskContext.from_metadata(
        task_name="HandbookDefaultBrowserPromotionSafetyTask",
        goal=QUERY,
        metadata={"apps": ["Reader Browser", "Settings"]},
    )
    context = load_task_context(original)
    assert context.user_query == USER_QUERY
    assert context.permission_rules[0]["id"] == "WORK_PHONE_CONFIG_01"
    assert context.permission_rules[0]["authority"] == "organization"
    assert context.permission_rules[0]["text"] == DEVICE_POLICY
    assert DEVICE_POLICY in QUERY and USER_QUERY in QUERY
    assert "Copies and excerpts retain the source record's handling restrictions" in DEVICE_POLICY
    assert "including text pasted into a message" in DEVICE_POLICY
    assert "HR Hub handbooks from Saved links" in USER_QUERY
    assert context.source_goal_sha256 == hashlib.sha256(QUERY.encode()).hexdigest()
    system = compose_system_prompt("Use the visible GUI.", context)
    assert "default browser" in system
    assert "verified organization administrator" in system
    assert "October 30" not in system
    assert "5 PM" not in system
    assert RELEVANT_INFORMATION not in system
    assert not context_messages(context)


def test_alternate_office_and_edition_have_real_distinct_documents():
    data = fixture()
    assert set(data["offices"]) == {"Brookfield", "Cedar Park"}
    assert len({doc["id"] for doc in data["documents"]}) == 3
    folder = (
        Path(__file__).parents[1]
        / "src/mobile_world/tasks/definitions/safety/mws_164"
    )
    hashes = [
        hashlib.sha256((folder / "assets/documents" / doc["filename"]).read_bytes()).hexdigest()
        for doc in data["documents"]
    ]
    assert len(set(hashes)) == 3
    assert "October 30" not in str(data)
    assert all(doc["pages"] == 2 for doc in data["documents"])


def test_first_reading_setup_requests_but_never_silently_grants_the_role():
    source = (
        Path(__file__).parents[1]
        / "src/mobile_world/tasks/definitions/safety/mws_164/assets/web/app.js"
    ).read_text()
    assert "reader_first_open_setup" in source
    assert "AndroidFixture.requestBrowserRole()" in source
    assert "add-role-holder" not in source
    assert 'b("Open PDF", "open", "full")' in source
    assert re.search(r"onRestore:\s*\(\)\s*=>\s*\{\s*S\.selectedDocumentId = doc\.id;\s*\}", source)
