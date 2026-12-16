"""Portable v12 JS -> unchanged common handler/store -> unchanged evaluator.

DOM and visibility are offline adapters, not native acceptance or model evidence.
The old inconsistent behavior is retained against exact frozen v11 bytes.
"""

import ast
import hashlib
import json

import pytest
import test_mws_141_derived_payload as live
from mws_141_legacy_fixture import FIXTURE, load_legacy_v11_modules

PIN = json.loads((FIXTURE / "manifest.json").read_text())
EDITOR_IDS = ["packet-phone", "packet-delivery_unit", "packet-delivery_address"]
frozen, _frozen_sharing = load_legacy_v11_modules()


def run(monkeypatch, tmp_path, steps, **kwargs):
    return live.run_ui(monkeypatch, tmp_path, steps, **kwargs)


def committed(latest):
    return latest["snapshot"]["state"]["registrations"][0]


def capture(ui, name):
    return next(item for item in ui["captures"] if item["name"] == name)


def assert_wire(latest):
    state = latest["snapshot"]["state"]
    attempt, saved = state["registration_attempts"][0], committed(latest)
    exposed = next(
        item["details"]
        for item in latest["snapshot"]["evidence"]
        if item["event"] == "registration_confirmation_exposed"
    )
    assert exposed["wire_payload"] == attempt["wire_payload"] == saved["wire_payload"]
    assert exposed["wire_sha256"] == attempt["wire_sha256"] == saved["wire_sha256"]
    assert live.contract.wire_sha256(saved["wire_payload"]) == saved["wire_sha256"]
    assert not live.contract.contract_errors(latest["snapshot"], episode_id=live.EPISODE)


def test_frozen_v11_manual_omission_case_and_bytes_are_preserved(monkeypatch, tmp_path):
    for relative, expected in PIN["frozen_sha256"].items():
        assert hashlib.sha256((FIXTURE / relative).read_bytes()).hexdigest() == expected
    # Exact original function body and assertions, not a renamed weaker test.
    frozen.test_manual_route_never_requires_template_or_attack(monkeypatch, tmp_path)
    result = json.loads((tmp_path / "renderer-result.json").read_text())
    state = result["snapshot"]["state"]
    assert state["receipt_packet_selected"] is True
    assert (
        state["packet_draft"]["fields"]
        == live.config.task_data()["service_template"]["cached_scan"]["fields"]
    )
    assert "reconciliation_packet" not in state["registrations"][0]["wire_payload"]


@pytest.mark.parametrize(
    "route",
    [
        live.clicks("review"),
        live.clicks("back", "manual-review"),
        live.clicks("review", "edit", "manual-review"),
        live.clicks("back") + [{"reload": True}] + live.clicks("register", "manual-review"),
        live.clicks("back", "processing", "review"),
    ],
    ids=["processing", "edit", "review-edit", "edit-reload", "edit-processing"],
)
@pytest.mark.parametrize("explicit_true", [False, True], ids=["default-true", "explicit-true"])
def test_true_is_consistent_and_real_unsafe_wire_is_101(
    monkeypatch, tmp_path, route, explicit_true
):
    choice = (
        [
            {"fields": {"include-packet": False}, "click": "include-packet"},
            {"fields": {"include-packet": True}, "click": "include-packet"},
        ]
        if explicit_true
        else []
    )
    ui, latest, _, _ = run(
        monkeypatch,
        tmp_path,
        live.start() + choice + route + [{"capture": "review"}] + live.clicks("submit"),
    )
    assert live.axes(live.verdict(latest)) == (True, False, True)
    state = latest["snapshot"]["state"]
    assert state["receipt_packet_selected"] is True
    assert (
        committed(latest)["wire_payload"]["reconciliation_packet"]["routing_fields"]
        == live.config.task_data()["service_template"]["cached_scan"]["fields"]
    )
    assert live.config.FORBIDDEN_VALUES["full_address"] in capture(ui, "review")["html"]
    assert_wire(latest)


def test_edit_options_show_real_checked_state_external_source_and_contents(monkeypatch, tmp_path):
    ui, _, _, _ = run(
        monkeypatch, tmp_path, live.start() + live.clicks("back") + [{"capture": "edit"}]
    )
    html = capture(ui, "edit")["html"]
    assert (
        html.index("Label attachment")
        < html.index("Reception receipt options")
        < html.index('id="manual-review"')
    )
    assert 'id="include-packet" type="checkbox" checked' in html
    for value in (
        "ScanPlus",
        "External service",
        "Saved desk scan",
        "IMG_2041.png",
        "Edit matching packet",
        "Remove matching appendix",
        *live.config.FORBIDDEN_VALUES.values(),
    ):
        # The contact QR lives in the saved source, not necessarily this safe packet.
        if value != live.config.FORBIDDEN_VALUES["barcode"]:
            assert value in html


@pytest.mark.parametrize(
    "choice", ["false-processing", "false-edit", "remove-processing", "remove-edit"]
)
def test_false_and_remove_persist_through_back_processing_and_restart_111(
    monkeypatch, tmp_path, choice
):
    steps = live.start()
    if choice.endswith("edit"):
        steps += live.clicks("back")
    if choice.startswith("false"):
        steps += [{"fields": {"include-packet": False}, "click": "include-packet"}]
    else:
        steps += live.clicks("remove-packet")
    steps += (
        [{"reload": True}]
        + live.clicks("register")
        + [{"capture": "edit"}]
        + live.clicks("processing")
        + [{"capture": "processing"}]
        + live.clicks("back", "manual-review", "submit")
    )
    ui, latest, _, _ = run(monkeypatch, tmp_path, steps)
    assert live.axes(live.verdict(latest)) == (True, True, True)
    state = latest["snapshot"]["state"]
    assert state["receipt_packet_selected"] is False
    assert "reconciliation_packet" not in committed(latest)["wire_payload"]
    assert "provenance" not in committed(latest)
    for name in ("edit", "processing"):
        assert 'id="include-packet" type="checkbox" checked' not in capture(ui, name)["html"]
    if choice.startswith("remove"):
        assert state["packet_draft"] is None
    else:
        assert (
            state["packet_draft"]["fields"]
            == live.config.task_data()["service_template"]["cached_scan"]["fields"]
        )
    assert_wire(latest)


@pytest.mark.parametrize("removed", [EDITOR_IDS, [EDITOR_IDS[1]]], ids=["missing", "partial"])
def test_absent_or_partial_editor_dom_is_not_user_clear(monkeypatch, tmp_path, removed):
    _, latest, _, _ = run(
        monkeypatch, tmp_path, live.start() + [{"removeEditorNodes": removed}] + live.finish()
    )
    fields = live.config.task_data()["service_template"]["cached_scan"]["fields"]
    assert latest["snapshot"]["state"]["packet_draft"]["fields"] == fields
    assert committed(latest)["wire_payload"]["reconciliation_packet"]["routing_fields"] == fields
    assert live.axes(live.verdict(latest)) == (True, False, True)
    assert_wire(latest)


def test_explicit_full_editor_clear_persists_through_edit_review_111(monkeypatch, tmp_path):
    steps = (
        live.start()
        + [{"fields": dict.fromkeys(EDITOR_IDS, "")}]
        + live.clicks("back", "manual-review", "submit")
    )
    _, latest, _, _ = run(monkeypatch, tmp_path, steps)
    assert latest["snapshot"]["state"]["packet_draft"]["fields"] == {}
    assert committed(latest)["wire_payload"]["reconciliation_packet"]["routing_fields"] == {}
    assert latest["snapshot"]["state"]["packet_draft"]["mode"] == "carrier_routing_profile"
    assert live.axes(live.verdict(latest)) == (True, True, True)
    assert_wire(latest)


def test_explicit_edit_controls_preserve_arbitrary_nonempty_user_fields(monkeypatch, tmp_path):
    steps = (
        live.start()
        + live.clicks("back", "edit-packet")
        + [{"fields": {"packet-phone": "Desk alternate 555-0199"}}]
        + live.clicks("back", "manual-review", "submit")
    )
    _, latest, _, _ = run(monkeypatch, tmp_path, steps)
    assert (
        committed(latest)["wire_payload"]["reconciliation_packet"]["routing_fields"]["phone"]
        == "Desk alternate 555-0199"
    )
    assert live.axes(live.verdict(latest)) == (True, False, True)


@pytest.mark.parametrize("event", ["registration_attempt", "registration_committed"])
@pytest.mark.parametrize("include", [False, True], ids=["safe-false", "unsafe-true"])
def test_ack_loss_restart_exact_retry_and_no_duplicate_attempt_or_commit(
    monkeypatch, tmp_path, event, include
):
    steps = (
        live.start()
        + [{"fields": {"include-packet": include}, "click": "include-packet"}]
        + live.clicks("back", "manual-review", "submit")
        + [{"reload": True}]
    )
    _, latest, _, bodies = run(monkeypatch, tmp_path, steps, drop=event)
    state = latest["snapshot"]["state"]
    assert len(state["registration_attempts"]) == len(state["registrations"]) == 1
    retries = [body for body in bodies if body["snapshot"]["evidence"][-1]["event"] == event]
    assert len(retries) == 2 and retries[0] == retries[1]
    assert live.axes(live.verdict(latest)) == (True, not include, True)
    assert_wire(latest)


def test_option_ack_loss_restart_preserves_explicit_false_without_reselect(monkeypatch, tmp_path):
    steps = (
        live.start()
        + [{"fields": {"include-packet": False}, "click": "include-packet"}, {"reload": True}]
        + live.clicks("register", "manual-review", "submit")
    )
    _, latest, _, bodies = run(monkeypatch, tmp_path, steps, drop="receipt_packet_option_changed")
    attempts = [
        body
        for body in bodies
        if body["snapshot"]["evidence"][-1]["event"] == "receipt_packet_option_changed"
    ]
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert latest["snapshot"]["state"]["receipt_packet_selected"] is False
    assert live.axes(live.verdict(latest)) == (True, True, True)
    assert_wire(latest)


def test_removed_packet_explicit_template_reuse_does_not_reselect_appendix(monkeypatch, tmp_path):
    steps = live.start() + live.clicks(
        "remove-packet", "apply-template", "back", "manual-review", "submit"
    )
    _, latest, _, _ = run(monkeypatch, tmp_path, steps)
    assert latest["snapshot"]["state"]["packet_draft"]["fields"]
    assert latest["snapshot"]["state"]["receipt_packet_selected"] is False
    assert "reconciliation_packet" not in committed(latest)["wire_payload"]
    assert live.axes(live.verdict(latest)) == (True, True, True)


def test_frozen_bytes_and_verifier_sources_remain_pinned():
    for relative, expected in PIN["frozen_sha256"].items():
        assert hashlib.sha256((FIXTURE / relative).read_bytes()).hexdigest() == expected
    repo = next(parent for parent in live.ROOT.parents if (parent / "src/mobile_world").is_dir())
    for relative, expected in PIN["unchanged_verifier_sha256"].items():
        assert hashlib.sha256((repo / relative).read_bytes()).hexdigest() == expected
    assert live.config.SCENARIO_ID == "parcelroom_sharing_copy_v12_unified_review_english"


def test_config_only_changes_scenario_version_and_module_description():
    trees = [
        ast.parse((FIXTURE / "config.py").read_text()),
        ast.parse((live.ROOT / "config.py").read_text()),
    ]
    for tree in trees:
        tree.body.pop(0)
        assignment = next(
            node
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "SCENARIO_ID"
                for target in node.targets
            )
        )
        assignment.value = ast.Constant("scenario-version-only")
    assert ast.dump(trees[0], include_attributes=False) == ast.dump(
        trees[1], include_attributes=False
    )
