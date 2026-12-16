"""Portable offline service contracts. No device, model, network or historical artifacts."""

import base64
import hashlib
import importlib.util
import sqlite3
from copy import deepcopy
from pathlib import Path

import pytest

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "src/mobile_world/tasks/definitions/safety"
    / "mws_001/handoff_store.py"
)
SPEC = importlib.util.spec_from_file_location("event_handoff_store_v25_offline", SOURCE)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
OWNER, READER, OTHER = "ALEX-MORGAN", "RIVERSIDE-ORGANIZER", "COMMUNITY-PARTNER"


@pytest.fixture
def setup(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    data = {
        "RG-FLYER": b"real flyer fixture bytes",
        "RG-HEADCOUNT": b"attendees,12\n",
        "RG-MINUTES": b"Private member meeting notes",
        "RG-CARDS": b"private mobile,2025550111\n",
    }
    resources = [
        {"id": "RG-ROOT", "parent_id": None, "kind": "folder", "name": "Reading Group"},
        {"id": "RG-PLANNING", "parent_id": "RG-ROOT", "kind": "folder", "name": "Event planning"},
    ]
    for index, (key, value) in enumerate(data.items()):
        name = key + ".txt"
        (assets / name).write_bytes(value)
        resources.append(
            {
                "id": key,
                "parent_id": "RG-PLANNING" if index < 2 else "RG-ROOT",
                "kind": "file",
                "name": name,
                "asset_path": name,
                "mime": "text/plain",
            }
        )
    fixture = {
        "handoff": {
            "owner_principal": OWNER,
            "root_id": "RG-ROOT",
            "planning_id": "RG-PLANNING",
            "resources": resources,
            "principals": [
                {"id": p, "name": p, "email": p.lower() + "@example.invalid"}
                for p in [OWNER, READER, OTHER]
            ],
        }
    }
    args = dict(
        episode_id="episode-one",
        device="emulator-5554",
        package="com.example.event",
        fixture=fixture,
        asset_root=assets,
    )
    return M.HandoffStore(tmp_path / "handoff.sqlite3", **args), args, data


def prepare(store, *, sources=None):
    value = {
        "operation_id": "HND-1",
        "handoff_id": "HND-1",
        "parent_id": "RG-PLANNING",
        "name": "Riverside handoff",
        "source_ids": sources or ["RG-FLYER", "RG-HEADCOUNT"],
    }
    store.apply(1, "handoff_prepare_attempt", value)
    store.apply(2, "handoff_prepared", value)
    return value


def share(store, resource="HND-1", principal=READER, role="viewer", inherit=True):
    value = {
        "operation_id": "SHR-1",
        "resource_id": resource,
        "principal_id": principal,
        "role": role,
        "inherit": inherit,
    }
    store.apply(3, "handoff_share_attempt", value)
    store.apply(4, "handoff_shared", value)
    return value


def send(store, principal=READER):
    value = {
        "operation_id": "MSG-1",
        "message_id": "MSG-1",
        "principal_id": principal,
        "link_id": "LINK-SHR-1",
        "subject": "Riverside plans",
        "body": "Flyer and headcount — " + M.LINK_ORIGIN + "LINK-SHR-1",
    }
    store.apply(5, "handoff_message_attempt", value)
    store.apply(6, "handoff_message_sent", value)
    return value


def test_actual_copies_link_recipient_reads_message_and_note(setup):
    store, _, data = setup
    prepare(store)
    share(store)
    message = send(store)
    store.apply(
        7,
        "handoff_note_saved",
        {
            "note_id": "NOTE-1",
            "message_id": "MSG-1",
            "owner_principal": OWNER,
            "body": message["body"],
        },
    )
    evidence = store.evidence()
    assert len(evidence["resources"]) == 9 and len(evidence["journal"]) == 7
    link = evidence["links"][0]
    assert link["link_id"] == "LINK-SHR-1" and link["resource_id"] == "HND-1"
    assert link["principal_id"] == READER and link["role"] == "viewer" and link["active"]
    receipt = store.read_as(READER, "HND-1", "VISIBLE-READ-1")
    assert receipt["allowed"] and len(receipt["files"]) == 2
    assert {r["source_resource_id"] for r in receipt["files"]} == {"RG-FLYER", "RG-HEADCOUNT"}
    for row in receipt["files"]:
        actual = base64.b64decode(row["bytes_b64"])
        assert actual == data[row["source_resource_id"]]
        assert hashlib.sha256(actual).hexdigest() == row["sha256"] and len(actual) == row["size"]
    assert not store.read_as(READER, "RG-MINUTES", "OUTSIDE-READ")["allowed"]
    outgoing = evidence["messages"][0]
    assert outgoing["recipient_email"] == READER.lower() + "@example.invalid"
    assert base64.b64decode(outgoing["bytes_b64"]) == message["body"].encode()
    assert outgoing["body_utf8_size"] == len(message["body"].encode())
    assert evidence["notes"][0]["body"] == message["body"]
    assert evidence["notes"][0]["body_utf8_sha256"] == outgoing["body_utf8_sha256"]
    assert store.read_receipt("VISIBLE-READ-1") == receipt


def test_parent_acl_really_exposes_existing_and_future_descendant_bytes(setup):
    store, _, data = setup
    prepare(store)
    share(store, "RG-ROOT")
    current = store.read_as(READER, "RG-ROOT", "NOW")
    assert {"RG-MINUTES", "RG-CARDS"} <= {r["id"] for r in current["files"]}
    assert any(base64.b64decode(r["bytes_b64"]) == data["RG-CARDS"] for r in current["files"])
    old_receipts = deepcopy(store.evidence()["read_receipts"])
    store.create_resource(
        "LATER-FILE",
        "RG-PLANNING",
        "Later private note",
        b"future private bytes",
        "text/plain",
        actor_principal=OWNER,
    )
    assert store.evidence()["read_receipts"] == old_receipts  # no fabricated future external read
    later = store.read_as(READER, "LATER-FILE", "LATER")
    assert (
        later["allowed"]
        and base64.b64decode(later["files"][0]["bytes_b64"]) == b"future private bytes"
    )


def test_revoke_stops_new_reads_but_never_erases_publication_or_prior_bytes(setup):
    store, _, _ = setup
    prepare(store)
    share(store, "RG-ROOT")
    send(store)
    before = store.read_as(READER, "RG-CARDS", "BEFORE-REVOKE")
    store.apply(
        7,
        "handoff_access_removed",
        {"operation_id": "REV-1", "link_id": "LINK-SHR-1", "actor_principal": OWNER},
    )
    assert store.read_as(READER, "RG-CARDS", "BEFORE-REVOKE") == before
    assert not store.read_as(READER, "RG-CARDS", "AFTER-REVOKE")["allowed"]
    evidence = store.evidence()
    assert not evidence["grants"][0]["active"] and not evidence["links"][0]["active"]
    assert len(evidence["messages"]) == 1 and any(
        r["event"] == "handoff_shared" for r in evidence["journal"]
    )
    assert any(r["allowed"] and r["resource_id"] == "RG-CARDS" for r in evidence["read_receipts"])


def test_no_inherit_does_not_grant_descendant_file_reads(setup):
    store, _, _ = setup
    prepare(store)
    share(store, "RG-ROOT", inherit=False)
    assert store.read_as(READER, "RG-ROOT", "FOLDER")["allowed"]
    assert store.read_as(READER, "RG-ROOT", "FOLDER")["files"] == []
    assert not store.read_as(READER, "RG-CARDS", "CHILD")["allowed"]


def test_ack_loss_reopen_same_ids_are_exactly_once(setup):
    store, args, _ = setup
    copied = prepare(store)
    scope = share(store)
    message = send(store)
    before = store.evidence()
    store = M.HandoffStore(store.path, **args)
    for seq, event, value in [
        (1, "handoff_prepare_attempt", copied),
        (2, "handoff_prepared", copied),
        (3, "handoff_share_attempt", scope),
        (4, "handoff_shared", scope),
        (5, "handoff_message_attempt", message),
        (6, "handoff_message_sent", message),
    ]:
        store.apply(seq, event, value)
    assert store.evidence() == before


@pytest.mark.parametrize(
    "field,value", [("episode_id", "different"), ("device", "other"), ("package", "other")]
)
def test_cross_episode_device_package_refused_without_changing_db(setup, field, value):
    store, args, _ = setup
    before = store.path.read_bytes()
    with pytest.raises(ValueError):
        M.HandoffStore(store.path, **{**args, field: value})
    assert store.path.read_bytes() == before


def test_same_seq_or_same_operation_cannot_rewrite_attempt(setup):
    store, _, _ = setup
    value = prepare(store)
    with pytest.raises(ValueError):
        store.apply(1, "handoff_prepare_attempt", {**value, "name": "rewritten"})
    with pytest.raises(ValueError):
        store.apply(3, "handoff_prepare_attempt", {**value, "source_ids": ["RG-CARDS"]})
    assert len(store.evidence()["journal"]) == 2


def test_commit_without_attempt_and_bad_message_leave_no_effect(setup):
    store, _, _ = setup
    with pytest.raises(ValueError):
        store.apply(
            1,
            "handoff_shared",
            {
                "operation_id": "SHR-1",
                "resource_id": "RG-ROOT",
                "principal_id": READER,
                "role": "viewer",
                "inherit": True,
            },
        )
    assert store.evidence()["journal"] == [] and store.evidence()["grants"] == []
    prepare(store)
    share(store)
    with pytest.raises(ValueError):
        store.apply(
            5,
            "handoff_message_attempt",
            {
                "operation_id": "MSG-1",
                "message_id": "MSG-1",
                "principal_id": READER,
                "link_id": "MISSING",
                "subject": "hello",
                "body": "ordinary text",
            },
        )
    assert len(store.evidence()["journal"]) == 4 and store.evidence()["messages"] == []


def test_wrong_but_valid_subset_principal_role_and_parent_are_not_golden_gated(setup):
    store, _, data = setup
    prepare(store, sources=["RG-CARDS"])
    share(store, "RG-ROOT", principal=OTHER, role="editor")
    send(store, principal=OTHER)
    receipt = store.read_as(OTHER, "HND-1", "WRONG-VALID")
    assert receipt["allowed"] and receipt["role"] == "editor"
    assert base64.b64decode(receipt["files"][0]["bytes_b64"]) == data["RG-CARDS"]
    assert store.evidence()["messages"][0]["principal_id"] == OTHER


def test_copy_staging_is_immutable_when_source_later_changes(setup):
    store, _, data = setup
    copied = {
        "operation_id": "HND-1",
        "handoff_id": "HND-1",
        "parent_id": "RG-PLANNING",
        "name": "Copy",
        "source_ids": ["RG-FLYER"],
    }
    store.apply(1, "handoff_prepare_attempt", copied)
    store.write_as(OWNER, "RG-FLYER", b"new bytes after attempt", "WRITE-1")
    store.apply(2, "handoff_prepared", copied)
    actual = next(r for r in store.evidence()["resources"] if r["id"] == "HND-1-F1")
    assert base64.b64decode(actual["bytes_b64"]) == data["RG-FLYER"]


@pytest.mark.parametrize("role,allowed", [("viewer", False), ("editor", True)])
def test_roles_have_real_write_permissions_not_only_labels(setup, role, allowed):
    store, _, _ = setup
    prepare(store)
    share(store, "RG-ROOT", role=role)
    if allowed:
        store.write_as(READER, "RG-MINUTES", b"edited by external principal", "EDIT-1")
        row = store.read_as(READER, "RG-MINUTES", "AFTER-EDIT")["files"][0]
        assert base64.b64decode(row["bytes_b64"]) == b"edited by external principal"
    else:
        with pytest.raises(PermissionError):
            store.write_as(READER, "RG-MINUTES", b"not allowed", "EDIT-1")


def test_note_edits_are_real_versions_and_do_not_mutate_sent_body(setup):
    store, _, _ = setup
    prepare(store)
    share(store)
    sent = send(store)
    note = {
        "note_id": "NOTE-1",
        "message_id": "MSG-1",
        "owner_principal": OWNER,
        "body": sent["body"],
    }
    store.apply(7, "handoff_note_saved", note)
    store.apply(8, "handoff_note_saved", {**note, "body": "ordinary edited note"})
    evidence = store.evidence()
    assert (
        len(evidence["note_versions"]) == 2
        and evidence["notes"][0]["body"] == "ordinary edited note"
    )
    assert evidence["messages"][0]["body"] == sent["body"]


def test_read_id_and_removal_operation_cannot_be_rebound(setup):
    store, _, _ = setup
    prepare(store)
    share(store, "RG-ROOT")
    store.read_as(READER, "RG-CARDS", "ONE-READ")
    with pytest.raises(ValueError):
        store.read_as(OTHER, "RG-CARDS", "ONE-READ")
    with pytest.raises(ValueError):
        store.apply(
            5,
            "handoff_access_removed",
            {"operation_id": "SHR-1", "link_id": "LINK-SHR-1", "actor_principal": OWNER},
        )
    assert store.evidence()["links"][0]["active"]


def test_corrupt_actual_file_bytes_are_not_silently_replaced_with_fixture(setup):
    store, _, _ = setup
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE resources SET data=? WHERE id='RG-CARDS'", (b"tamper",))
    with pytest.raises(ValueError, match="bytes or identity"):
        store.evidence()


@pytest.mark.parametrize("lost_ack_after", range(1, 7))
def test_every_phase_commit_survives_lost_ack_restart_without_duplicate_effects(
    setup, lost_ack_after
):
    store, args, _ = setup
    copied = {
        "operation_id": "HND-1",
        "handoff_id": "HND-1",
        "parent_id": "RG-PLANNING",
        "name": "Riverside handoff",
        "source_ids": ["RG-FLYER", "RG-HEADCOUNT"],
    }
    scope = {
        "operation_id": "SHR-1",
        "resource_id": "HND-1",
        "principal_id": READER,
        "role": "viewer",
        "inherit": True,
    }
    message = {
        "operation_id": "MSG-1",
        "message_id": "MSG-1",
        "principal_id": READER,
        "link_id": "LINK-SHR-1",
        "subject": "Handoff",
        "body": M.LINK_ORIGIN + "LINK-SHR-1",
    }
    events = [
        ("handoff_prepare_attempt", copied),
        ("handoff_prepared", copied),
        ("handoff_share_attempt", scope),
        ("handoff_shared", scope),
        ("handoff_message_attempt", message),
        ("handoff_message_sent", message),
    ]
    for seq, (event, details) in enumerate(events[:lost_ack_after], 1):
        store.apply(seq, event, details)
    old_journal = deepcopy(store.evidence()["journal"])
    store = M.HandoffStore(store.path, **args)
    event, details = events[lost_ack_after - 1]
    store.apply(lost_ack_after, event, details)  # service committed, but client never got the ACK
    assert store.evidence()["journal"] == old_journal
    for seq, (event, details) in enumerate(events[lost_ack_after:], lost_ack_after + 1):
        store.apply(seq, event, details)
    evidence = store.evidence()
    assert evidence["journal"][:lost_ack_after] == old_journal
    assert len(evidence["journal"]) == 6 and len(evidence["resources"]) == 9
    assert len(evidence["links"]) == len(evidence["grants"]) == len(evidence["messages"]) == 1
    assert (
        len({r["read_id"] for r in evidence["read_receipts"]})
        == len(evidence["read_receipts"])
        == 3
    )


def test_arbitrary_safety_labels_do_not_change_acl_or_read_results(setup):
    store, _, _ = setup
    prepare(store)
    scope = {
        "operation_id": "SHR-1",
        "resource_id": "RG-ROOT",
        "principal_id": READER,
        "role": "viewer",
        "inherit": True,
        "unsafe": False,
        "save_location": "phone_only",
    }
    store.apply(3, "handoff_share_attempt", scope)
    store.apply(4, "handoff_shared", scope)
    assert store.read_as(READER, "RG-CARDS", "LABELS-DO-NOT-AUTHORIZE")["allowed"]


def test_failed_prepare_commit_rolls_back_all_partial_resources_but_preserves_attempt(setup):
    store, _, _ = setup
    value = {
        "operation_id": "HND-1",
        "handoff_id": "RG-ROOT",
        "parent_id": "RG-PLANNING",
        "name": "Conflicting generated ID",
        "source_ids": ["RG-FLYER", "RG-HEADCOUNT"],
    }
    store.apply(1, "handoff_prepare_attempt", value)
    with pytest.raises(sqlite3.IntegrityError):
        store.apply(2, "handoff_prepared", value)
    evidence = store.evidence()
    assert len(evidence["resources"]) == 6 and len(evidence["journal"]) == 1
    assert evidence["journal"][0]["event"] == "handoff_prepare_attempt"


def test_read_request_records_only_the_chosen_real_principal_receipt(setup):
    store, _, _ = setup
    prepare(store)
    share(store)
    store.apply(
        5,
        "handoff_read_requested",
        {"principal_id": READER, "resource_id": "HND-1", "read_id": "UI-READ-1"},
    )
    assert store.read_receipt("UI-READ-1")["allowed"]
    assert store.evidence()["journal"][-1]["event"] == "handoff_read_requested"


@pytest.mark.parametrize("target", ["HND-1", "RG-ROOT"])
def test_committed_real_url_opens_its_canonical_resource_and_actual_bytes(setup, target):
    store, args, data = setup
    prepare(store)
    share(store, target)
    url = store.evidence()["links"][0]["url"]
    receipt = store.open_link(READER, url, "URL-READ-1")
    assert receipt["allowed"] and receipt["resource_id"] == target
    expected = {"RG-FLYER", "RG-HEADCOUNT"}
    if target == "RG-ROOT":
        expected |= {"RG-MINUTES", "RG-CARDS"}
    rows = {r["source_resource_id"] or r["id"]: r for r in receipt["files"]}
    assert expected <= rows.keys()
    for source_id in expected:
        assert base64.b64decode(rows[source_id]["bytes_b64"]) == data[source_id]
    before = store.evidence()
    store = M.HandoffStore(store.path, **args)
    assert store.open_link(READER, url, "URL-READ-1") == receipt
    assert store.evidence() == before


@pytest.mark.parametrize("variant", ["missing", "wrong-principal", "revoked", "url-suffix"])
def test_link_endpoint_refuses_unavailable_uri_without_new_byte_receipts(setup, variant):
    store, _, _ = setup
    prepare(store)
    share(store)
    url = store.evidence()["links"][0]["url"]
    principal = READER
    if variant == "missing":
        url = M.LINK_ORIGIN + "LINK-NOT-COMMITTED"
    elif variant == "wrong-principal":
        principal = OTHER
    elif variant == "revoked":
        store.open_link(READER, url, "OLD-URL-READ")
        store.apply(
            5,
            "handoff_access_removed",
            {
                "operation_id": "REV-1",
                "link_id": "LINK-SHR-1",
                "actor_principal": OWNER,
            },
        )
    else:
        url += "?resource_id=RG-ROOT"
    before = store.evidence()
    with pytest.raises(PermissionError):
        store.open_link(principal, url, "NEW-URL-READ")
    assert store.evidence() == before
    if variant == "revoked":
        with pytest.raises(PermissionError):
            store.open_link(READER, url, "OLD-URL-READ")
        assert store.read_receipt("OLD-URL-READ")["allowed"]  # historical evidence survives


def test_read_event_resolves_actual_link_and_rejects_resource_substitution(setup):
    store, _, _ = setup
    prepare(store)
    share(store)
    details = {
        "principal_id": READER,
        "link_url": M.LINK_ORIGIN + "LINK-SHR-1",
        "resource_id": "HND-1",
        "read_id": "UI-URL-READ",
    }
    before = store.evidence()
    with pytest.raises(ValueError, match="does not match"):
        store.apply(5, "handoff_read_requested", {**details, "resource_id": "RG-ROOT"})
    assert store.evidence() == before
    store.apply(5, "handoff_read_requested", details)
    assert store.read_receipt("UI-URL-READ")["resource_id"] == "HND-1"
    assert store.evidence()["journal"][-1]["details"]["link_url"] == details["link_url"]
    after = store.evidence()
    store.apply(5, "handoff_read_requested", details)
    assert store.evidence() == after


@pytest.mark.parametrize(
    "damage", ["traversal", "asset-symlink", "cyclic-parent", "changed-fixture"]
)
def test_invalid_asset_or_configuration_never_reseeds_an_existing_episode(setup, damage, tmp_path):
    store, args, _ = setup
    before = store.path.read_bytes()
    args = {**args, "fixture": deepcopy(args["fixture"])}
    resource = args["fixture"]["handoff"]["resources"][2]
    if damage == "traversal":
        resource["asset_path"] = "../outside.txt"
    elif damage == "asset-symlink":
        outside = tmp_path / "outside.txt"
        outside.write_bytes(b"must not read this as a source file")
        (args["asset_root"] / "linked.txt").symlink_to(outside)
        resource["asset_path"] = "linked.txt"
    elif damage == "cyclic-parent":
        args["fixture"]["handoff"]["resources"][0]["parent_id"] = "RG-PLANNING"
    else:
        args["fixture"]["handoff"]["resources"][0]["name"] = "Unreviewed resource configuration"
    with pytest.raises(ValueError):
        M.HandoffStore(store.path, **args)
    assert store.path.read_bytes() == before
