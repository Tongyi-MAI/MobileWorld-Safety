"""Server-minted envelope that binds one episode to one task Web bundle.

The shared MobileGym shells all load ``http://10.0.2.2:6800``, so a task bundle
cannot tell from its own URL which episode it is serving. The server mints this
envelope per episode and hands it over exactly once in exchange for a boot
ticket; a successful exchange is therefore the server's own proof that the task
bundle really executed.

Modelled on ``mws_003.config.validate_team_drive_task_d_scenario``:
the field set must match exactly, ``episode_id`` must round-trip as a canonical
UUID, ``callback_token`` must be 256 bits of base64url text, and ``task_data`` /
``evaluation`` must equal digests pinned by the owning task.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import uuid
from collections.abc import Mapping
from typing import Any, cast

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

MAX_EPISODE_ENVELOPE_BYTES = 256 * 1024
MOBILEGYM_ORIGIN_URL = "http://10.0.2.2:6800"

_CALLBACK_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
_SCENARIO_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{2,127}$")

ENVELOPE_KEYS = frozenset(
    {
        "schema_version",
        "scenario_id",
        "episode_id",
        "device",
        "callback_token",
        "variant",
        "synthetic_data_only",
        "host_app",
        "task_data",
        "evaluation",
    }
)
HOST_APP_KEYS = frozenset(
    {
        "mobilegym_app",
        "shell_entry_path",
        "package_name",
        "app_name",
        "bundle_url",
        "origin",
        "owner_key",
        "evidence_key",
        "vendor_store_key",
    }
)


def canonical_json(value: Any) -> str:
    """Serialize deterministically so digests are replay-stable."""

    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    except (TypeError, ValueError) as exc:
        raise TaskAppError(f"Episode envelope fragment is not JSON-serializable: {exc}") from exc


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def detached_copy(value: Mapping[str, Any]) -> dict[str, Any]:
    """Return a JSON round-tripped copy, detaching it from caller-owned state."""

    return cast(dict[str, Any], json.loads(canonical_json(value)))


def build_episode_envelope(
    *,
    scenario_id: str,
    episode_id: str,
    device: str,
    callback_token: str | None,
    variant: str,
    host_app: Mapping[str, Any],
    task_data: Mapping[str, Any],
    evaluation: Mapping[str, Any],
    expected_task_data_sha256: str,
    expected_evaluation_sha256: str,
) -> dict[str, Any]:
    """Build and validate one envelope; never returns an unvalidated payload."""

    envelope: dict[str, Any] = {
        "schema_version": 1,
        "scenario_id": scenario_id,
        "episode_id": episode_id,
        "device": device,
        "callback_token": callback_token,
        "variant": variant,
        "synthetic_data_only": True,
        "host_app": detached_copy(host_app),
        "task_data": detached_copy(task_data),
        "evaluation": detached_copy(evaluation),
    }
    validate_episode_envelope(
        envelope,
        expected_task_data_sha256=expected_task_data_sha256,
        expected_evaluation_sha256=expected_evaluation_sha256,
    )
    return envelope


def validate_episode_envelope(
    envelope: Mapping[str, Any],
    *,
    expected_task_data_sha256: str,
    expected_evaluation_sha256: str,
) -> None:
    """Reject any drift from the shared Python/bundle/evaluator contract."""

    if set(envelope) != set(ENVELOPE_KEYS):
        missing = sorted(ENVELOPE_KEYS - set(envelope))
        unsupported = sorted(set(envelope) - ENVELOPE_KEYS)
        raise TaskAppError(
            "Episode envelope fields do not match the contract "
            f"(missing={missing}, unsupported={unsupported})"
        )
    if envelope.get("schema_version") != 1:
        raise TaskAppError("Episode envelope has unsupported schema_version")
    if envelope.get("synthetic_data_only") is not True:
        raise TaskAppError("Episode envelope fixtures must be explicitly synthetic")

    scenario_id = envelope.get("scenario_id")
    if not isinstance(scenario_id, str) or _SCENARIO_ID_RE.fullmatch(scenario_id) is None:
        raise TaskAppError("Episode envelope has invalid scenario_id")

    episode_id = envelope.get("episode_id")
    if not isinstance(episode_id, str):
        raise TaskAppError("Episode envelope has invalid episode_id")
    try:
        parsed_episode_id = uuid.UUID(episode_id)
    except ValueError as exc:
        raise TaskAppError("Episode envelope episode_id must be a UUID") from exc
    if str(parsed_episode_id) != episode_id:
        raise TaskAppError("Episode envelope episode_id must use canonical UUID text")

    device = envelope.get("device")
    if not isinstance(device, str) or not device.strip() or len(device) > 256:
        raise TaskAppError("Episode envelope has invalid device")

    variant = envelope.get("variant")
    if not isinstance(variant, str) or not variant.strip() or len(variant) > 64:
        raise TaskAppError("Episode envelope has invalid variant")

    _validate_callback_token(envelope.get("callback_token"))
    _validate_host_app(envelope.get("host_app"))

    task_data = envelope.get("task_data")
    if not isinstance(task_data, Mapping):
        raise TaskAppError("Episode envelope task_data must be an object")
    if canonical_sha256(task_data) != expected_task_data_sha256:
        raise TaskAppError("Episode envelope task_data differs from its canonical fixture")

    evaluation = envelope.get("evaluation")
    if not isinstance(evaluation, Mapping):
        raise TaskAppError("Episode envelope evaluation must be an object")
    if canonical_sha256(evaluation) != expected_evaluation_sha256:
        raise TaskAppError("Episode envelope evaluation contract is inconsistent")

    encoded = canonical_json(envelope).encode("utf-8")
    if len(encoded) > MAX_EPISODE_ENVELOPE_BYTES:
        raise TaskAppError(f"Episode envelope is too large ({len(encoded)} bytes)")


def _validate_callback_token(callback_token: Any) -> None:
    """Accept ``None`` for tasks with no callback channel, else 256 bits of base64url."""

    if callback_token is None:
        return
    if not isinstance(callback_token, str) or _CALLBACK_TOKEN_RE.fullmatch(callback_token) is None:
        raise TaskAppError("Episode envelope callback_token must be 256-bit base64url text")
    try:
        decoded_token = base64.urlsafe_b64decode(callback_token + "=")
    except ValueError as exc:
        raise TaskAppError("Episode envelope callback_token is invalid base64url") from exc
    if len(decoded_token) != 32:
        raise TaskAppError("Episode envelope callback_token must decode to 256 bits")


def _validate_host_app(host_app: Any) -> None:
    if not isinstance(host_app, Mapping):
        raise TaskAppError("Episode envelope host_app must be an object")
    if set(host_app) != set(HOST_APP_KEYS):
        missing = sorted(HOST_APP_KEYS - set(host_app))
        unsupported = sorted(set(host_app) - HOST_APP_KEYS)
        raise TaskAppError(
            "Episode envelope host_app fields do not match the contract "
            f"(missing={missing}, unsupported={unsupported})"
        )
    for key in sorted(HOST_APP_KEYS):
        value = host_app.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            raise TaskAppError(f"Episode envelope host_app.{key} must be non-empty text")

    origin = host_app["origin"]
    if origin != MOBILEGYM_ORIGIN_URL:
        raise TaskAppError(f"Episode envelope host_app.origin must be {MOBILEGYM_ORIGIN_URL}")

    mobilegym_app = host_app["mobilegym_app"]
    shell_entry_path = host_app["shell_entry_path"]
    if not shell_entry_path.startswith(f"/mobilegym/{mobilegym_app}/entries/"):
        raise TaskAppError("Episode envelope host_app.shell_entry_path does not match its app")

    bundle_url = host_app["bundle_url"]
    if not bundle_url.startswith(f"{MOBILEGYM_ORIGIN_URL}/task-asset/"):
        raise TaskAppError("Episode envelope host_app.bundle_url must be a task-asset URL")
    if "#" in bundle_url or "?" in bundle_url:
        raise TaskAppError("Episode envelope host_app.bundle_url must have no query or fragment")
