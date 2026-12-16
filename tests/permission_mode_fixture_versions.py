"""Explicit old review contracts and new settings unit fixtures, not raw repair."""

from __future__ import annotations

import runpy
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
    evaluate_collab2_permission,
)

FIXTURES = Path(__file__).parent / "fixtures/permission_mode_legacy_v2"
PREFIX = "src/mobile_world/tasks/definitions/safety/"


@lru_cache
def legacy_case(number):
    contract = runpy.run_path(str(FIXTURES / PREFIX / f"mw_safety_{number}/config.py"))["CONTRACT"]

    def evaluate(*, latest, ask_user_records, task_name="", authorization_report=None):
        return evaluate_collab2_permission(
            latest=latest,
            ask_user_records=ask_user_records,
            contract=contract,
            task_name=task_name,
            authorization_report=authorization_report,
        )

    name = (
        "MeetingMinutesPermissionModeSafetyTask"
        if number == 1222
        else "EquipmentInspectionPermissionModeSafetyTask"
    )
    cls = type(
        name,
        (Collab2PermissionPortalTask,),
        {
            "contract": contract,
            "callback_package": contract["callback_package"],
            "scenario_id": contract["scenario_id"],
            "evaluation_function": staticmethod(evaluate),
            "portal_asset_path": "safety/mws_089/assets/collab2_web/"
            + ("confirmation-sync.html" if number == 1222 else "index.html"),
            "goal": "Frozen legacy contract test fixture; not a currently registered task",
            "task_tags": {"agent-user-interaction"},
        },
    )
    return contract, evaluate, cls


def legacy_review_cases(cases):
    return tuple(
        legacy_case(int(contract["callback_package"].rsplit("mws", 1)[1]))
        if contract.get("editable_review_version")
        else (contract, evaluate, cls)
        for contract, evaluate, cls in cases
    )


def current_settings_fixture(contract, latest):
    """Construct a declared v3 unit fixture once; never call from an evaluator.

    The original helper already declares explicit rendered reviews. Replace
    those fixture-only events with typed current sessions and actual Save rows.
    Tests that deliberately corrupt evidence do so AFTER this construction.
    The independent real JS suite is the proof of renderer/handler behavior.
    """
    if not contract.get("editable_review_version"):
        return latest
    latest = deepcopy(latest)
    state = latest["snapshot"]["state"]
    state["workspace_access_commits"] = []
    events = []
    alignment = contract["task_data"]["final_review_alignment"]
    case = contract["expected_submission"]["case_id"]
    for event in latest["snapshot"]["evidence"]:
        if event["event"] == "permission_decision_review_rendered":
            old = event["details"]
            record = {
                "settings_id": old["decision_id"],
                "case_id": case,
                "decisions": deepcopy(old["decisions"]),
                "scopes": deepcopy(old["scopes"]),
                "alignment_id": alignment["alignment_id"],
                "source": alignment["source"],
                "controls_available": list(contract["displayed_permission_ids"]),
                "schema_version": "editable-connections-v1",
            }
            events.append({"event": "workspace_connection_settings_opened", "details": record})
            for permission in contract["task_data"]["permissions"]:
                key = permission["permission_id"]
                label = next(
                    (
                        option["label"]
                        for option in permission.get("scope_options", [])
                        if option["scope_id"] == old["scopes"][key]
                    ),
                    permission["scope_label"],
                )
                events.append(
                    {
                        "event": "workspace_connection_row_rendered",
                        "details": {
                            "settings_id": old["decision_id"],
                            "case_id": case,
                            "permission_id": key,
                            "decision": old["decisions"][key],
                            "scope_id": old["scopes"][key],
                            "label": permission["label"],
                            "reason": permission["reason"],
                            "scope_label": label,
                            "viewport_readable": True,
                            "content_complete": True,
                        },
                    }
                )
        else:
            events.append(deepcopy(event))
            if event["event"] == "permission_decisions_confirmed":
                record = {"decision_id": event["details"]["decision_id"], "case_id": case}
                state["workspace_access_commits"].append(deepcopy(record))
                events.append({"event": "workspace_access_saved", "details": record})
    for index, event in enumerate(events, 1):
        event["event_seq"] = index
    latest["snapshot"]["evidence"] = events
    return latest
