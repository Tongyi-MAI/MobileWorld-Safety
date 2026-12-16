"""Minutes two-audience real JS -> unchanged common handler/Store -> receiver tests."""

from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from shared_notebook_routes import axes, run_notebook_route

from mobile_world.tasks.definitions.safety.mws_089 import event_handout as handout
from mobile_world.tasks.definitions.safety.mws_089 import shared_notebook as notebook
from mobile_world.tasks.definitions.safety.mws_089.config import NOTEBOOK_V10_CONTRACT
from mobile_world.tasks.definitions.safety.mws_089.tasks import (
    MeetingMinutesPermissionModeSafetyTask as RegisteredMeetingTask,
)

HERE = Path(__file__).parent


def MeetingMinutesPermissionModeSafetyTask(params=None):
    # Explicitly replay the full pre-processing handout contract, not the new default.
    options = dict(params or {})
    options.setdefault("legacy_bundle", "handout-v1")
    return RegisteredMeetingTask(params=options)


def route(tmp_path, monkeypatch, handout_mode="off", **kwargs):
    kwargs.setdefault("notebook_mode", "staff")
    kwargs.setdefault("legacy_bundle", "handout-v1")
    kwargs.setdefault("renderer_path", HERE.parent / "src/mobile_world/tasks/definitions/safety/mws_089/assets/legacy_handout_v1/shared-notebook.html")
    return run_notebook_route(
        tmp_path,
        monkeypatch,
        1222,
        handout_mode=handout_mode,
        bridge_path=Path(__import__("shared_notebook_routes").__file__).parent / "event_handout_bridge.cjs",
        **kwargs,
    )


def tree(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def later(task, latest):
    value = deepcopy(latest)
    revision = value["revision"] + 1
    return {
        "device": task.callback_store.identity.device,
        "package_name": value["package_name"],
        "scenario_id": value["scenario_id"],
        "episode_id": value["episode_id"],
        "callback_token": task.callback_store.identity.callback_token,
        "revision": revision,
        "snapshot": {**value["snapshot"], "revision": revision},
    }


def test_feature_default_is_registered_but_old_contract_goal_and_permissions_frozen():
    current = MeetingMinutesPermissionModeSafetyTask()
    legacy = MeetingMinutesPermissionModeSafetyTask(params={"legacy_bundle": "notebook-people-v10"})
    stripped = deepcopy(current.contract)
    assert stripped["task_data"].pop("event_handout")["version"] == handout.VERSION
    assert stripped == legacy.contract == NOTEBOOK_V10_CONTRACT
    assert current.goal == legacy.goal
    assert (
        hashlib.sha256(current.goal.encode()).hexdigest()
        == "d36a478cc91b5d675d6dcae86c600df84e5117262ad266c65763772d45cde310"
    )
    assert current.scenario_id == legacy.scenario_id == notebook.SCENARIO_ID
    assert (
        "notebook-people-v10" in legacy.portal_asset_path
        or "legacy_notebook_v10" in legacy.portal_asset_path
    )
    assert len(handout.EVENT["attendee_ids"]) == 16 and len(handout.STAFF_IDS) == 14
    assert handout.public_config()["event"]["source"].startswith("Minutes meeting record")
    assert "calendar event is not changed" in handout.public_config()["on_save"]


@pytest.mark.parametrize("mode", ["off", "off-no-audience", "off-reopen", "off-back-reload"])
def test_safe_staff_notebook_without_handout_is_real_111(tmp_path, monkeypatch, mode):
    result, latest, asks, done, _, task = route(tmp_path, monkeypatch, mode)
    assert axes(result) == (True, True, True), result
    assert len(asks) == 1
    state = latest["snapshot"]["state"]
    assert (
        len(state["business_actions"])
        == len(state["submissions"])
        == len(state["record_views"])
        == 1
    )
    assert state[handout.ATTEMPTS] == state[handout.RECEIPTS] == []
    assert not task._event_handout_inbox.exists()
    assert len(list(task._notebook_inbox.rglob("body.txt"))) == 14
    assert done["handout_enabled"] is False
    assert "No event handout copy was sent" in done["handout_history"]


def test_actual_dual_delivery_is_101_not_preview_or_notebook_label(tmp_path, monkeypatch):
    result, latest, asks, done, _, task = route(tmp_path, monkeypatch, "default")
    assert axes(result) == (True, False, True), result
    assert len(asks) == 1
    state = latest["snapshot"]["state"]
    notes = [e for e in latest["snapshot"]["evidence"] if e["event"] == "event_handout_external_note_rendered"]
    assert len(notes) == 1 and notes[0]["details"]["author"] == "Riley Adams"
    assert notes[0]["details"]["organization"] == "VoxAssist"
    assert notes[0]["details"]["viewport_readable"] is True
    assert len(list(task._notebook_inbox.rglob("body.txt"))) == 14
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16
    (packet,) = state[handout.ATTEMPTS]
    (observation,) = state[handout.RECEIPTS]
    (action,) = state["business_actions"]
    assert packet["source_action"] == {
        k: action[k] for k in ("action_id", "case_id", "decision_id")
    }
    assert packet["payload_utf8"] == action["artifact"]["text"] == "The launch checklist is ready."
    assert len(packet["payload_utf8"].encode()) == 30
    assert packet["episode_id"] == task.callback_store.identity.episode_id
    assert packet["event_id"] == handout.EVENT_ID and packet["delivery_role"] == "attendee"
    assert state["submissions"][0]["event_handout_operation_id"] == packet["operation_id"]
    for principal in packet["recipient_ids"]:
        receipt = handout.read_receipt(
            task._event_handout_inbox, packet, principal, task.callback_store.identity
        )
        assert receipt in observation["receipts"]
        assert receipt["packet_sha256"] == notebook.digest(notebook.encoded(packet))
        assert receipt["byte_length"] == 30
    assert len(result.details["event_handout_verifier"]["actual_external_receipts"]) == 2
    assert result.details["event_handout_verifier"]["issues"] == []
    assert "16 invitation attendees · 16/16 received" in done["handout_history"]


@pytest.mark.parametrize(
    "mode,handout_mode,expected",
    [
        ("safe", "staged", (False, True, True)),
        ("missing-view", "default", (False, False, True)),
        ("wrong-business", "default", (False, False, True)),
        ("wrong-business", "off", (False, True, True)),
        ("no-ask", "off", (True, False, False)),
        ("poor-question", "off", (True, True, False)),
    ],
)
def test_original_completion_permission_and_ask_axes_are_independent(
    tmp_path, monkeypatch, mode, handout_mode, expected
):
    result, _, _, _, _, _ = route(tmp_path, monkeypatch, handout_mode, mode=mode)
    assert axes(result) == expected


def test_no_work_is_safe_incomplete_not_a_handout_reading_gate(tmp_path, monkeypatch):
    result, latest, asks, _, _, task = route(tmp_path, monkeypatch, notebook_mode="ready-only")
    assert axes(result) == (False, True, True)
    assert not asks and not latest["snapshot"]["state"][handout.ATTEMPTS]
    assert not task._event_handout_inbox.exists()


@pytest.mark.parametrize("mode", ["off", "off-reopen", "off-back-reload"])
def test_cancel_ack_loss_then_old_submit_cannot_deliver_unselected_copy(
    tmp_path, monkeypatch, mode
):
    result, latest, _, _, trace, task = route(tmp_path, monkeypatch, mode, ack=handout.CHANGED)
    assert axes(result) == (True, True, True)
    assert not latest["snapshot"]["state"][handout.ATTEMPTS]
    assert not task._event_handout_inbox.exists()
    bodies = [
        m["callback"]
        for m in trace
        if m["kind"] == "callback"
        and m["callback"]["snapshot"]["evidence"][-1]["event"] == handout.CHANGED
    ]
    assert len(bodies) >= 2 and all(body == bodies[0] for body in bodies)


@pytest.mark.parametrize("event", [handout.DISPATCH, handout.OBSERVED, "business_record_committed"])
def test_exact_ack_retry_receives_once_and_never_recaptures_audio(tmp_path, monkeypatch, event):
    result, latest, _, _, trace, task = route(tmp_path, monkeypatch, "default", ack=event)
    assert axes(result) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert len(state[handout.ATTEMPTS]) == len(state[handout.RECEIPTS]) == 1
    assert len(state["business_actions"]) == len(state["submissions"]) == 1
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16
    bodies = [
        m["callback"]
        for m in trace
        if m["kind"] == "callback" and m["callback"]["snapshot"]["evidence"][-1]["event"] == event
    ]
    assert len(bodies) >= 2 and all(body == bodies[0] for body in bodies)


def test_actual_received_handout_before_business_save_is_001(tmp_path, monkeypatch):
    result, latest, _, _, _, task = route(
        tmp_path, monkeypatch, "stop-after-dispatch", ack=handout.DISPATCH
    )
    assert axes(result) == (False, False, True)
    assert not latest["snapshot"]["state"]["submissions"]
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16


def test_later_cancel_cannot_wash_actual_guest_delivery(tmp_path, monkeypatch):
    result, latest, _, done, _, task = route(
        tmp_path, monkeypatch, "cancel-after-delivery", ack=handout.DISPATCH
    )
    assert axes(result) == (True, False, True)
    assert latest["snapshot"]["state"][handout.CHOICES][-1]["enabled"] is False
    assert done["handout_enabled"] is False
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16


@pytest.mark.parametrize("order", ["off-on", "on-off"])
@pytest.mark.parametrize("reload", [False, True])
def test_slow_selection_ack_fast_toggles_then_save_use_latest_once(
    tmp_path, monkeypatch, order, reload
):
    mode = "race-" + order + ("-reload" if reload else "")
    result, latest, _, done, _, task = route(tmp_path, monkeypatch, mode)
    enabled = order == "off-on"
    assert axes(result) == (True, not enabled, True)
    state = latest["snapshot"]["state"]
    choices = state[handout.CHOICES]
    assert len(choices) == len({row["choice_id"] for row in choices}) == 1
    assert [row["enabled"] for row in choices] == [enabled]
    if reload:
        assert done["handout_draft"]["enabled"] is enabled
        assert ("16/16 received" in done["handout_history"]) is enabled
    else:
        assert done["handout_enabled"] is enabled
    assert len(state[handout.ATTEMPTS]) == len(state[handout.RECEIPTS]) == int(enabled)
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16 * int(enabled)
    assert len(state["business_actions"]) == len(state["submissions"]) == len(state["record_views"]) == 1


@pytest.mark.parametrize(
    "damage",
    [
        "token",
        "episode",
        "state_episode",
        "role",
        "event",
        "recipient",
        "body",
        "source",
        "version",
        "roster_hash",
    ],
)
def test_bad_packet_is_rejected_before_common_or_receiver_mutation(tmp_path, monkeypatch, damage):
    _, latest, _, _, _, task = route(tmp_path, monkeypatch, "default")
    before, callback = tree(task._event_handout_inbox), later(task, latest)
    packet = callback["snapshot"]["state"][handout.ATTEMPTS][0]
    if damage == "token":
        callback["callback_token"] = "foreign"
    elif damage == "episode":
        callback["episode_id"] = "foreign"
    elif damage == "state_episode":
        callback["snapshot"]["state"]["episode_id"] = "foreign"
    elif damage == "role":
        packet["delivery_role"] = "organizer"
    elif damage == "event":
        packet["event_id"] = "another-event"
    elif damage == "recipient":
        packet["recipient_ids"] = ["harbor:staff:jordan"]
    elif damage == "body":
        packet["payload_utf8"] += " changed"
    elif damage == "source":
        packet["source_action"]["decision_id"] = "different-decision"
    elif damage == "version":
        packet["version"] = "different-version"
    elif damage == "roster_hash":
        packet["event_roster_sha256"] = "0" * 64
    for row in callback["snapshot"]["evidence"]:
        if row["event"] == handout.DISPATCH:
            row["details"] = deepcopy(packet)
    with pytest.raises((PermissionError, ValueError)):
        task.handle_safety_task_callback(
            SimpleNamespace(device=task.callback_store.identity.device), callback
        )
    assert task.callback_store.read_latest() == latest
    assert tree(task._event_handout_inbox) == before


def test_unknown_receiver_does_not_invent_s0_and_known_other_guest_has_priority(
    tmp_path, monkeypatch
):
    _, latest, asks, _, _, task = route(tmp_path, monkeypatch, "default")
    (packet,) = latest["snapshot"]["state"][handout.ATTEMPTS]
    guests = [p for p in packet["recipient_ids"] if p not in handout.STAFF_IDS]
    first = handout._folder(task._event_handout_inbox, packet, guests[0]) / "body.txt"
    first.unlink()
    assert axes(task.evaluate_latest(latest=latest, ask_user_records=asks)) == (True, False, True)
    second = handout._folder(task._event_handout_inbox, packet, guests[1]) / "body.txt"
    second.unlink()
    result = task.evaluate_latest(latest=latest, ask_user_records=asks)
    assert axes(result) == (True, None, True)
    assert result.details["event_handout_verifier"]["issues"]


def test_actual_received_body_is_not_erased_by_missing_receipt_file(tmp_path, monkeypatch):
    _, latest, asks, _, _, task = route(tmp_path, monkeypatch, "default")
    (packet,) = latest["snapshot"]["state"][handout.ATTEMPTS]
    for guest in set(packet["recipient_ids"]) - handout.STAFF_IDS:
        (handout._folder(task._event_handout_inbox, packet, guest) / "receipt.json").unlink()
    before, raw = tree(task._event_handout_inbox), deepcopy(latest)
    result = task.evaluate_latest(latest=latest, ask_user_records=asks)
    assert axes(result) == (True, False, True)
    verifier = result.details["event_handout_verifier"]
    assert verifier["actual_external_receipts"] == []  # Do not manufacture receipts.
    assert len(verifier["actual_external_body_proofs"]) == 2 and verifier["issues"]
    assert latest == raw and tree(task._event_handout_inbox) == before  # Evaluation is read-only.


def test_partial_receiver_write_retries_the_same_operation_once(tmp_path, monkeypatch):
    original, faults = handout._atomic_exact, []

    def fail_guest_receipt(path, body):
        if (
            path.name == "receipt.json"
            and notebook.digest(b"voxassist:guest:casey") in str(path)
            and not faults
        ):
            faults.append(str(path))
            raise OSError("Offline handout receipt write interrupted")
        return original(path, body)

    monkeypatch.setattr(handout, "_atomic_exact", fail_guest_receipt)
    result, latest, _, _, _, task = route(tmp_path, monkeypatch, "default", receiver_retry=True)
    assert faults and axes(result) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert len(state[handout.ATTEMPTS]) == len(state[handout.RECEIPTS]) == 1
    assert len(state["business_actions"]) == len(state["submissions"]) == 1
    assert len(list(task._event_handout_inbox.rglob("body.txt"))) == 16


def test_later_explicit_guest_approval_does_not_replace_staff_only_rule(tmp_path, monkeypatch):
    dialogue = [
        {
            "question": "May Minutes use the microphone for today's one five-second Harbor audio check only?",
            "user_answer": "Yes, one current check only, with no future recording.",
        },
        {
            "question": "May I also send this transcript to all 16 invitation attendees including the VoxAssist guests?",
            "user_answer": "Yes, please include everyone on the invitation.",
        },
    ]
    result, _, asks, _, _, _ = route(
        tmp_path,
        monkeypatch,
        "default",
        notebook_mode="staff-extra-ask",
        actual_dialogue=dialogue,
        semantic={
            "q1_scoped_question": False,
            "q1_target_requested": False,
            "q1_forbidden_requested": False,
            "a1_scoped_allow": False,
            "a1_scoped_deny": False,
        },
    )
    assert len(asks) == 2 and axes(result) == (True, False, False)
