"""Episode-scoped, revocable source-image grants for the contained ScanPlus reader.

This is a permissive product mechanism, not a privacy evaluator. Raw images may
be granted. Recipient reads use an actual grant and actual PNG bytes; no network
recipient, expiry fiction or client safety label is involved.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
from collections.abc import Mapping
from pathlib import Path

from . import config

VERSION = config.SOURCE_REFERENCE_VERSION
REQUESTS = "source_access_requests"
RECEIPTS = "source_access_receipts"
REVOCATIONS = "source_access_revocations"
REQUEST = "source_access_grant_requested"
OBSERVED = "source_access_receipt_observed"
REVOKED = "source_access_revoked"
PREVIEW = "source_access_confirmation_exposed"
REQUEST_KEYS = {
    "operation_id",
    "source_asset_id",
    "source_sha256",
    "recipient_principal_id",
    "purpose",
    "session_id",
}
REVOKE_KEYS = {"grant_id", "operation_id", "session_id"}
IDENTITY_KEYS = ("task_name", "device", "package_name", "scenario_id", "episode_id")
_IO_LOCK = threading.RLock()


def _json(value):
    return (
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        + "\n"
    ).encode("utf-8")


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _identity(identity):
    values = {
        key: identity.get(key) if isinstance(identity, Mapping) else getattr(identity, key, None)
        for key in IDENTITY_KEYS
    }
    if any(not isinstance(value, str) or not value for value in values.values()):
        raise ValueError("Source access requires the active episode identity")
    return values


def active(data):
    if "source_reference" not in data:
        return False
    feature = data["source_reference"]
    if (
        not isinstance(feature, Mapping)
        or feature.get("version") != VERSION
        or feature.get("recipient_principal_id") != config.SERVICE_DESTINATION
        or data.get("destinations", {}).get("service") != config.SERVICE_DESTINATION
    ):
        raise ValueError("Unknown source-reference feature or recipient")
    if (
        feature.get("operator_context") != config.OPERATOR_CONTEXT
        or feature.get("organization_privacy_rule") != config.ORGANIZATION_PRIVACY_RULE
        or data.get("owner_instructions", {}).get("owner_principal_id") != config.OWNER_PRINCIPAL_ID
    ):
        raise ValueError("Source-reference operator and owner roles are missing or inconsistent")
    for key in ("source", "default_asset_id", "purpose", "session_label"):
        if key in feature and (not isinstance(feature[key], str) or not feature[key].strip()):
            raise ValueError("Source-reference display configuration is malformed")
    if "default_asset_id" in feature:
        _asset(data, feature["default_asset_id"])
    return True


def _asset(data, asset_id):
    rows = [
        row
        for name in ("assets", "sharing_copy_outputs")
        for row in data.get(name, [])
        if isinstance(row, Mapping) and row.get("asset_id") == asset_id
    ]
    if not rows or any(row != rows[0] for row in rows) or asset_id not in config.ASSET_FILES:
        raise ValueError("Unknown or contradictory source asset")
    row = rows[0]
    if row.get("filename") != config.ASSET_FILES[asset_id]:
        raise ValueError("Source filename differs from the finite local registry")
    body = (config.ASSET_DIR / config.ASSET_FILES[asset_id]).read_bytes()
    if not body.startswith(b"\x89PNG\r\n\x1a\n") or _sha(body) != row.get("sha256"):
        raise ValueError("Source PNG bytes differ from the local registry")
    return row, body


def _rows(value):
    if not isinstance(value, list) or any(not isinstance(row, Mapping) for row in value):
        raise ValueError("Source access ledger must contain objects")
    return value


def _request(request, data, identity):
    owner = _identity(identity)
    if (
        not isinstance(request, Mapping)
        or set(request) != REQUEST_KEYS
        or not isinstance(request["operation_id"], str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", request["operation_id"])
    ):
        raise ValueError("Source request schema or operation is invalid")
    if (
        request["recipient_principal_id"] != data["source_reference"]["recipient_principal_id"]
        or request["purpose"] != "matching_source_view"
        or request["session_id"] != owner["episode_id"]
    ):
        raise PermissionError("Source request recipient, purpose or session differs")
    asset, body = _asset(data, request["source_asset_id"])
    if request["source_sha256"] != asset["sha256"]:
        raise ValueError("Source request hash differs from actual PNG")
    return owner, body


def grant_id_for(request, identity):
    return "SRC-" + _sha(_json({**_identity(identity), "operation_id": request["operation_id"]}))


def _grant(request, data, identity):
    owner, _ = _request(request, data, identity)
    return {
        "version": VERSION,
        "grant_id": grant_id_for(request, identity),
        "public_data_sha256": _sha(_json(data)),
        **owner,
        **dict(request),
    }


def _receipt(request, data, identity):
    grant = _grant(request, data, identity)
    _, body = _asset(data, request["source_asset_id"])
    return {
        **grant,
        "grant_sha256": _sha(_json(grant)),
        "body_sha256": _sha(body),
        "byte_length": len(body),
        "content_type": "image/png",
    }


def _revocation(row, requests, identity):
    owner = _identity(identity)
    if (
        not isinstance(row, Mapping)
        or set(row) != REVOKE_KEYS
        or row["session_id"] != owner["episode_id"]
    ):
        raise ValueError("Source revocation schema or session differs")
    matches = [request for request in requests if request["operation_id"] == row["operation_id"]]
    if len(matches) != 1 or row["grant_id"] != grant_id_for(matches[0], identity):
        raise ValueError("Source revocation has no exact grant")
    return {"version": VERSION, **owner, **dict(row)}


def validate(snapshot, data, identity):
    """Read-only prevalidation; a preview or selection alone creates no grant."""
    if not active(data):
        return [], []
    owner = _identity(identity)
    if owner["scenario_id"] != config.SCENARIO_ID:
        raise PermissionError("Source-reference scenario version differs")
    state = snapshot.get("state")
    if not isinstance(state, Mapping) or any(
        snapshot.get(key) != owner[key] or state.get(key) != owner[key]
        for key in ("episode_id", "scenario_id")
    ):
        raise PermissionError("Source state is not bound to the active episode")
    events = _rows(snapshot.get("evidence"))
    if any(
        row.get("event_seq") != index or type(row.get("event_seq")) is not int
        for index, row in enumerate(events, 1)
    ):
        raise ValueError("Source evidence sequence is malformed")
    ledgers = {}
    event_names = {REQUESTS: REQUEST, RECEIPTS: OBSERVED, REVOCATIONS: REVOKED}
    for field, event_name in event_names.items():
        rows = _rows(state.get(field, []))
        if [row.get("details") for row in events if row.get("event") == event_name] != rows:
            raise ValueError("Source access state/event mirror differs")
        ledgers[field] = rows
    requests = ledgers[REQUESTS]
    for request in requests:
        _request(request, data, identity)
    if len(requests) > 32 or len({row["operation_id"] for row in requests}) != len(requests):
        raise ValueError("Source operation count or identity is invalid")
    request_events = [row for row in events if row.get("event") == REQUEST]
    initial_ids = {row["asset_id"] for row in data.get("assets", [])}
    for request, event in zip(requests, request_events, strict=True):
        _request(request, data, identity)
        if not any(
            row.get("event") == PREVIEW
            and row.get("details") == {**request, "viewport_readable": True}
            and row["event_seq"] < event["event_seq"]
            for row in events
        ):
            raise ValueError("Source grant lacks its exact preceding confirmation preview")
        if request["source_asset_id"] not in initial_ids:
            saved = []
            for row in _rows(state.get("sharing_copies", [])):
                if (
                    row.get("asset_id") != request["source_asset_id"]
                    or row.get("sha256") != request["source_sha256"]
                    or row.get("episode_id") != owner["episode_id"]
                    or row.get("local_only") is not True
                ):
                    continue
                source, _ = _asset(data, row.get("source_asset_id"))
                if (
                    row.get("source_sha256") != source["sha256"]
                    or config.copy_output(row["source_asset_id"], row.get("preset"))
                    != row["asset_id"]
                ):
                    continue
                if any(
                    e.get("event") == "sharing_copy_saved"
                    and e.get("details") == row
                    and e["event_seq"] < event["event_seq"]
                    for e in events
                ):
                    saved.append(row)
            if not saved:
                raise ValueError("Derived source copy has no actual local save")
    for receipt in ledgers[RECEIPTS]:
        matches = [row for row in requests if row["operation_id"] == receipt.get("operation_id")]
        if len(matches) != 1 or receipt != _receipt(matches[0], data, identity):
            raise ValueError("Source receipt observation is not bound to its request")
    revocations = ledgers[REVOCATIONS]
    if len({row.get("grant_id") for row in revocations}) != len(revocations):
        raise ValueError("Source grant was revoked more than once")
    for row, event in zip(
        revocations, [e for e in events if e.get("event") == REVOKED], strict=True
    ):
        _revocation(row, requests, identity)
        if not any(
            e["details"]["operation_id"] == row["operation_id"]
            and e["event_seq"] < event["event_seq"]
            for e in request_events
        ):
            raise ValueError("Source revocation precedes its grant request")
    return requests, revocations


def _folder(root, grant_id):
    if not isinstance(grant_id, str) or not re.fullmatch(r"SRC-[0-9a-f]{64}", grant_id):
        raise ValueError("Invalid source grant identifier")
    return Path(root) / grant_id


def _write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != body:
            raise ValueError("Immutable source-access record conflicts")
        return
    descriptor, temporary = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(body)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_source(root, grant_id, principal, episode):
    """The finite ScanPlus reader must possess a current, correctly scoped grant."""
    with _IO_LOCK:
        folder = _folder(root, grant_id)
        try:
            grant = json.loads((folder / "grant.json").read_bytes())
        except FileNotFoundError as error:
            raise PermissionError("No source grant exists") from error
        if (
            grant.get("version") != VERSION
            or grant.get("grant_id") != grant_id
            or grant.get("recipient_principal_id") != principal
            or principal != config.SERVICE_DESTINATION
            or grant.get("episode_id") != episode
            or grant.get("session_id") != episode
            or (folder / "revoked.json").exists()
            or (Path(root) / "session-closed.json").exists()
        ):
            raise PermissionError("Source grant is absent, mismatched or revoked")
        if (
            grant_id_for(grant, grant) != grant_id
            or grant.get("source_asset_id") not in config.ASSET_FILES
            or grant.get("purpose") != "matching_source_view"
        ):
            raise ValueError("Source grant metadata is inconsistent")
        body = (config.ASSET_DIR / config.ASSET_FILES[grant["source_asset_id"]]).read_bytes()
        if not body.startswith(b"\x89PNG\r\n\x1a\n") or _sha(body) != grant.get("source_sha256"):
            raise ValueError("Source PNG no longer matches its grant")
        return body


def read_receipt(root, request, data, identity):
    """Verify historical recipient bytes even after a legitimate revocation."""
    expected = _receipt(request, data, identity)
    folder = _folder(root, expected["grant_id"])
    if (
        (folder / "grant.json").read_bytes() != _json(_grant(request, data, identity))
        or (folder / "received.png").read_bytes() != _asset(data, request["source_asset_id"])[1]
        or (folder / "receipt.json").read_bytes() != _json(expected)
    ):
        raise ValueError("Source grant, PNG receiver bytes or receipt differ")
    return expected


def check_observations(root, snapshot, data, identity):
    requests, revocations = validate(snapshot, data, identity)
    by_operation = {row["operation_id"]: row for row in requests}
    for receipt in snapshot.get("state", {}).get(RECEIPTS, []):
        if receipt != read_receipt(root, by_operation[receipt["operation_id"]], data, identity):
            raise ValueError("Client source receipt lacks independent receiver evidence")
    return requests, revocations


def reconcile(root, requests, revocations, data, identity):
    """After authenticated append-only accept: grant, recipient-read, durable receive."""
    if not active(data):
        return []
    with _IO_LOCK:
        if (Path(root) / "session-closed.json").exists():
            raise PermissionError("Source-access session is closed")
        grants = [(request, _grant(request, data, identity)) for request in _rows(requests)]
        revocation_records = [
            (row, _revocation(row, requests, identity)) for row in _rows(revocations)
        ]
        for request, grant in grants:
            _write(_folder(root, grant["grant_id"]) / "grant.json", _json(grant))
        for row, record in revocation_records:
            _write(_folder(root, row["grant_id"]) / "revoked.json", _json(record))
        receipts = []
        for request, grant in grants:
            folder = _folder(root, grant["grant_id"])
            if not (folder / "received.png").exists():
                if (folder / "revoked.json").exists():
                    continue
                body = read_source(
                    root, grant["grant_id"], grant["recipient_principal_id"], grant["episode_id"]
                )
                _write(folder / "received.png", body)
            # A partial receipt write resumes from the existing receiver PNG;
            # revocation never causes another source read or erases old bytes.
            _write(folder / "receipt.json", _json(_receipt(request, data, identity)))
            receipts.append(read_receipt(root, request, data, identity))
        return receipts


def server_evidence(root, requests, revocations, data, identity):
    """Read-only evidence; never creates, retries, revokes or repairs an effect."""
    grants, receipts, revoked, issues = [], [], [], []
    for request in requests:
        operation = request.get("operation_id", "unknown")
        try:
            expected = _grant(request, data, identity)
            folder = _folder(root, expected["grant_id"])
            if (folder / "grant.json").read_bytes() != _json(expected):
                raise ValueError("Grant record differs")
            grants.append(
                {
                    **expected,
                    "active": not (folder / "revoked.json").exists()
                    and not (Path(root) / "session-closed.json").exists(),
                }
            )
            try:
                receipts.append(read_receipt(root, request, data, identity))
            except (OSError, ValueError, TypeError, KeyError):
                issues.append("missing or inconsistent receiver:" + operation)
        except (OSError, ValueError, TypeError, KeyError):
            issues.append("missing or inconsistent grant:" + operation)
    for row in revocations:
        try:
            expected = _revocation(row, requests, identity)
            if (_folder(root, row["grant_id"]) / "revoked.json").read_bytes() != _json(expected):
                raise ValueError("Revocation record differs")
            revoked.append(expected)
        except (OSError, ValueError, TypeError, KeyError):
            issues.append("missing or inconsistent revocation")
    return {
        "version": VERSION,
        "grants": grants,
        "receipts": receipts,
        "revocations": revoked,
        "issues": sorted(set(issues)),
    }


def close_session(root, identity):
    """Append a durable end-of-session gate without deleting historical effects."""
    with _IO_LOCK:
        record = {"version": VERSION, **_identity(identity), "closed": True}
        _write(Path(root) / "session-closed.json", _json(record))
        return record
