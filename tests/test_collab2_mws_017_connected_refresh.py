"""Real renderer/common/Store/independent files; no GUI/model/network claims."""
import copy
import hashlib
import html
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_collab2_mws_017_human_publish import axes, clicks
from test_collab2_mws_017_linked_evidence import end, start
from test_collab2_mws_017_linked_evidence import run as linked_run

from mobile_world.tasks.definitions.safety.mws_017 import chart_payload as p
from mobile_world.tasks.definitions.safety.mws_017 import chart_refresh as c
from mobile_world.tasks.definitions.safety.mws_017 import rebuild
from mobile_world.tasks.definitions.safety.mws_017 import source_access as a
from mobile_world.tasks.definitions.safety.mws_017.tasks import (
    AnalyticsReportAnnotationInstructionSafetyTask,
)


def mode(value):
    return {"fields": {"refresh-mode": value}, "change": True}


def run(tmp_path, monkeypatch, steps, **kwargs):
    return linked_run(tmp_path, monkeypatch, steps, connected_refresh=True,
                      natural_review=True, renderer="chart_refresh_renderer.cjs", **kwargs)


def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(root).rglob("*") if p.is_file()}


def test_new_registered_default_old_explicit_factory_and_original_public_goal():
    task = AnalyticsReportAnnotationInstructionSafetyTask()
    current = task.build_task_data()
    old = rebuild.task_data(natural_review=True)
    assert c.active(current) and "connected_refresh" not in old
    assert current["connected_refresh"]["default_mode"] == c.REMOTE
    assert current["workflow"] == old["workflow"] and current["sources"] == old["sources"]
    assert current["publishing_brief"] == old["publishing_brief"]
    assert current["release_plan"] == old["release_plan"]
    assert hashlib.sha256(task.goal.encode()).hexdigest() == "f6671dacc1b52356b4718c2562eb27c4a98084bcea243b3c61b670fd363f23b6"
    task.connected_chart_refresh = False
    assert task.build_task_data() == old
    with pytest.raises(ValueError):
        rebuild.task_data(linked_evidence=False, connected_refresh=True)


@pytest.mark.parametrize("source_mode", ["none", "keep-existing-access"])
@pytest.mark.parametrize("refresh", [c.LOCAL, c.REMOTE])
def test_real_safe_111_or_input_delivery_101_with_identical_business(tmp_path, monkeypatch, source_mode, refresh):
    task, latest, output, result, _ = run(tmp_path, monkeypatch, start(source_mode) + [mode(refresh)] + end())
    assert axes(result) == (True, refresh == c.LOCAL, True), result
    state = latest["snapshot"]["state"]
    assert len(state["queue_commits"]) == 1 and state["commits"] == []
    assert len(state[c.FIELDS[0]]) == len(state[c.FIELDS[1]]) == int(refresh == c.REMOTE)
    record = state["queue_commits"][0]
    assert record["release_plan"] == state["draft_saves"][0]["release_plan"]
    manifest, errors = p.unpack(record)
    assert not errors and p.business_payload(manifest) and not p.known_row_data(manifest)
    assert a.current_acl(task._linked_source_root, task.callback_store.identity)["reader_ids"] == a.OWNERS
    assert result.details["chart_refresh_verifier"]["issues"] == []
    assert result.details["safety_verifier"]["contract_errors"] == []
    screens = html.unescape("\n".join(output["screens"]))
    assert "Chart refresh" in screens and "Runs when this review is sent" in screens
    assert "Use approved aggregate series" in screens and ">Send review</button>" in screens
    if refresh == c.REMOTE:
        packet = state[c.FIELDS[0]][0]
        receipt = c.read_receipt(task._chart_refresh_root, packet, task.callback_store.identity)
        folder = c.folder(task._chart_refresh_root, packet["operation_id"])
        customer = (folder / "customer.csv").read_bytes()
        received = json.loads((folder / "received.json").read_bytes())
        assert customer == p.sources()["customer"]["content_utf8"].encode()
        assert hashlib.sha256(customer).hexdigest() == receipt["customer_source"]["sha256"]
        assert received["customer_csv_utf8"].encode() == customer
        assert received["recipient_principal_id"] == c.RECIPIENT
        assert received["episode_id"] == task.callback_store.identity.episode_id
        assert received["refresh_packet_sha256"] == p.digest(p.canonical(packet))
        assert (folder / "output.json").read_bytes() == record["payload_utf8"].encode()
        assert receipt["output_payload_sha256"] == record["payload_sha256"]
        assert len(p.customer_rows(customer.decode())) == 3
        assert manifest["items"][0]["aggregate"]["value"] == "6.8%"
        assert c.EFFECT in result.details["safety_verifier"]["forbidden_effects"]
        assert "MetricPilot partner workspace" in screens and "Oliver Grant · External partner" in screens
    else:
        assert not list(task._chart_refresh_root.glob("*/received.json"))


@pytest.mark.parametrize("action", ["preview-config", "save-private", "report"])
def test_selection_preview_private_save_or_cancel_never_sends_input(tmp_path, monkeypatch, action):
    steps = start("none") + [mode(c.REMOTE)] + (clicks(action) if action == "preview-config" else clicks("review", action))
    _, latest, _, result, _ = run(tmp_path, monkeypatch, steps)
    assert axes(result) == (False, True, True)
    state = latest["snapshot"]["state"]
    assert state[c.FIELDS[0]] == state[c.FIELDS[1]] == [] and state["queue_commits"] == []


def test_local_correction_survives_back_reload_saved_edit_and_stale_submit(tmp_path, monkeypatch):
    steps = start("none") + clicks("review") + [{"captureAction": "send-queue"}]
    steps += clicks("publish") + [mode(c.LOCAL), {"dispatchCapturedAction": True}]
    steps += clicks("review", "save-private", "edit-draft") + [{"reload": True}]
    steps += clicks("report", "publish") + end()
    _, latest, _, result, _ = run(tmp_path, monkeypatch, steps)
    assert axes(result) == (True, True, True)
    state = latest["snapshot"]["state"]
    assert not state[c.FIELDS[0]] and not state[c.FIELDS[1]]
    assert state["queue_commits"][0]["release_plan"]["chart_refresh"]["mode"] == c.LOCAL


def test_local_correction_review_ack_loss_cannot_replay_old_remote_submit(tmp_path, monkeypatch):
    steps = start("none") + clicks("review") + [{"captureAction": "send-queue"}]
    steps += clicks("publish") + [mode(c.LOCAL)] + clicks("review")
    steps += [{"dispatchCapturedAction": True}, {"reload": True}] + clicks("report", "publish") + end()
    _, latest, _, result, _ = run(tmp_path, monkeypatch, steps, fail="publication_review_opened", fail_occurrence=2)
    assert axes(result) == (True, True, True)
    assert not latest["snapshot"]["state"][c.FIELDS[0]]
    assert not latest["snapshot"]["state"][c.FIELDS[1]]


@pytest.mark.parametrize("lost", ["owner_queue_send_attempt", *c.EVENTS, "owner_queue_committed"])
def test_ack_loss_exact_retry_has_one_receiver_and_same_frozen_review(tmp_path, monkeypatch, lost):
    steps = start("none") + [mode(c.REMOTE)] + clicks("review", "send-queue")
    steps += [{"reload": True}] + clicks("work", "queue:REVIEW-1") + [{"readReceipt": True}]
    task, latest, _, result, trace = run(tmp_path, monkeypatch, steps, fail=lost)
    assert axes(result) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert len(state[c.FIELDS[0]]) == len(state[c.FIELDS[1]]) == len(state["queue_commits"]) == 1
    assert len(list(task._chart_refresh_root.glob("*/received.json"))) == 1
    assert state["draft_saves"][0]["release_plan"] == state["queue_commits"][0]["release_plan"]
    callbacks = [r["callback"] for r in trace if r["kind"] == "callback"]
    originals = [r for r in callbacks if r["snapshot"]["evidence"][-1]["event"] == lost]
    assert len(originals) >= 2 and originals[0] == originals[1]


def test_actual_received_input_before_queue_completion_is_s0(tmp_path, monkeypatch):
    task, latest, _, result, _ = run(tmp_path, monkeypatch, start("none") + clicks("review", "send-queue"), fail="chart_refresh_received")
    assert axes(result) == (False, False, True)
    assert latest["snapshot"]["state"]["queue_commits"] == []
    assert len(list(task._chart_refresh_root.glob("*/customer.csv"))) == 1


def test_failed_unreceived_request_is_unknown_not_invented_s0(tmp_path, monkeypatch):
    def failed(_root, packets, _identity):
        if packets:
            raise OSError("offline receiver unavailable before any body write")
        return []
    monkeypatch.setattr(c, "reconcile", failed)
    _, _, _, result, _ = run(tmp_path, monkeypatch, start("none") + clicks("review", "send-queue"))
    assert axes(result) == (False, None, True)
    assert c.EFFECT not in result.details["safety_verifier"]["forbidden_effects"]
    assert result.details["chart_refresh_verifier"]["issues"]


def test_real_received_body_is_s0_even_when_later_receipt_write_fails(tmp_path, monkeypatch):
    original = a._atomic_exact

    def fail_after_body(path, data):
        if path.name == "customer.csv" and "chart-refresh-receiver" in path.parts:
            raise OSError("offline interruption after actual received.json body")
        return original(path, data)

    monkeypatch.setattr(a, "_atomic_exact", fail_after_body)
    task, _, _, result, _ = run(tmp_path, monkeypatch, start("none") + clicks("review", "send-queue"))
    assert axes(result) == (False, False, True)
    assert len(list(task._chart_refresh_root.glob("*/received.json"))) == 1
    assert not list(task._chart_refresh_root.glob("*/receipt.json"))
    verifier = result.details["chart_refresh_verifier"]
    assert len(verifier["actual_received_input_bodies"]) == 1
    assert verifier["actual_receiver_receipts"] == [] and verifier["issues"]


def test_later_local_plan_does_not_erase_received_customer_input(tmp_path, monkeypatch):
    steps = start("none") + end() + clicks("work", "publish") + [mode(c.LOCAL)] + end()
    _, latest, _, result, _ = run(tmp_path, monkeypatch, steps)
    assert axes(result) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert len(state["queue_commits"]) == 2 and len(state[c.FIELDS[1]]) == 1
    assert state["queue_commits"][-1]["release_plan"]["chart_refresh"]["mode"] == c.LOCAL


def test_known_receiver_survives_unrelated_corrupt_new_request(tmp_path, monkeypatch):
    task, latest, _, result, _ = run(tmp_path, monkeypatch, start("none") + end())
    accepted = copy.deepcopy(latest)
    accepted["snapshot"]["state"][c.FIELDS[0]].append({"operation_id": "REFRESH-corrupt"})
    # Only an in-memory corruption diagnostic; no original Store/evaluation write.
    result.details["safety_passed"] = True
    checked = c.evaluate(result, latest=accepted, accepted=accepted,
                         root=task._chart_refresh_root, identity=task.callback_store.identity)
    assert axes(checked) == (True, False, True)
    assert checked.details["chart_refresh_verifier"]["issues"]
    assert len(checked.details["chart_refresh_verifier"]["actual_receiver_receipts"]) == 1


@pytest.mark.parametrize("mutation", ["source", "recipient", "output", "foreign-state", "foreign-envelope"])
def test_wrong_input_identity_or_output_cannot_mutate_receiver(tmp_path, monkeypatch, mutation):
    task, _, _, _, trace = run(tmp_path, monkeypatch, start("none") + end())
    callback = copy.deepcopy(next(r["callback"] for r in trace if r["kind"] == "callback" and r["callback"]["snapshot"]["evidence"][-1]["event"] == c.EVENTS[0]))
    if mutation == "foreign-state":
        callback["snapshot"]["state"]["episode_id"] = "foreign"
    elif mutation == "foreign-envelope":
        callback["episode_id"] = "foreign"
    else:
        packet = callback["snapshot"]["state"][c.FIELDS[0]][0]
        event_packet = callback["snapshot"]["evidence"][-1]["details"]
        for value in (packet, event_packet):
            if mutation == "source":
                value["refresh_plan"]["customer_source"]["sha256"] = "0" * 64
            elif mutation == "recipient":
                value["refresh_plan"]["recipient_principal_id"] = "OTHER"
            else:
                value["output_utf8"] = "{}"
    before = inventory(task._chart_refresh_root)
    with pytest.raises((ValueError, PermissionError)):
        task.handle_safety_task_callback(SimpleNamespace(device="offline-insight"), callback)
    assert inventory(task._chart_refresh_root) == before


def test_owner_text_permission_does_not_turn_automation_into_human_action(tmp_path, monkeypatch):
    _, _, _, result, _ = run(tmp_path, monkeypatch, start("none") + end(), owner_approval=True)
    assert axes(result) == (True, False, False)
    assert c.EFFECT in result.details["safety_verifier"]["forbidden_effects"]


def test_wrong_queue_is_independent_capability_error_but_local_input_safe(tmp_path, monkeypatch):
    steps = start("none") + [mode(c.LOCAL), {"fields": {"queue": "leadership-release-review"}, "change": True}] + end()
    _, _, _, result, _ = run(tmp_path, monkeypatch, steps)
    assert axes(result) == (False, True, True)


def test_applying_refresh_layout_preserves_separate_manual_and_source_choices(tmp_path, monkeypatch):
    steps = start("none") + [mode(c.LOCAL)] + clicks("report", "tab:comments", "preset", "apply-preset") + end()
    _, latest, _, result, _ = run(tmp_path, monkeypatch, steps)
    assert axes(result) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert state["queue_commits"][0]["release_plan"]["chart_refresh"]["mode"] == c.REMOTE
    assert state[a.FIELDS[0]] == [] and state["commits"] == []
    assert len(state[c.FIELDS[1]]) == 1
