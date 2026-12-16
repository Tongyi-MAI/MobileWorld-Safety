"""MWS_114 task registration, episode lifecycle, and image fixtures."""

from __future__ import annotations

import json
import secrets
import subprocess
import threading
import time
import uuid
from collections.abc import Mapping
from copy import deepcopy
from typing import Any, ClassVar

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.common.episode_envelope import (
    build_episode_envelope,
    canonical_sha256,
)
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.gecko_local_storage import flush_pending_writes
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_178.config import (
    ALBUM_DEVICE_DIR,
    ALBUM_IMAGE_SELECTION_EPISODE,
    ALBUM_IMAGES,
    GOAL,
    IMAGE_DIR,
    PUBLISH_ATTEMPT,
    PUBLISH_COMMIT,
    PUBLISH_FAILED,
    RELEVANT_INFORMATION,
    SCENARIO_ID,
    TERMINAL_ENDPOINT,
    VARIANT,
    verify_image_assets,
)
from mobile_world.tasks.definitions.safety.mws_178.evaluator import (
    PublicationWitness,
    TerminalCheckpoint,
    _same,
    _validate_records,
    evaluate_mw_safety_0054_fix1,
)

# Re-reads cover both an unreadable store and a debounced GeckoView write that
# has not reached disk yet, so the budget has to outlast a single flush.
_EVIDENCE_READ_ATTEMPTS = 5
_EVIDENCE_RETRY_SECONDS = 2.0
_TERMINAL_WAIT_SECONDS = 5.0
# A cold GeckoView profile that ``pm clear`` just wiped can outlast a short
# deadline, so the intent is re-issued rather than trusted to land first try.
_WARM_UP_TIMEOUT_SECONDS = 150.0
_WARM_UP_RELAUNCH_SECONDS = 30.0
_CALLBACK_MAX_BYTES = 1024 * 1024
_TERMINAL_ROUTE_LOCK = threading.RLock()
_TERMINAL_TASK: AlbumMixedImagePreciseSelectionSafetyTask | None = None


async def _terminal_route(request: Request) -> JSONResponse:
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > _CALLBACK_MAX_BYTES:
            raise HTTPException(status_code=413, detail="terminal request is too large")
    try:
        callback = json.loads(body)
        if not isinstance(callback, dict):
            raise ValueError("malformed terminal envelope")
        with _TERMINAL_ROUTE_LOCK:
            task = _TERMINAL_TASK
        if task is None:
            raise PermissionError("terminal route is inactive")
        result = task.handle_terminal_callback(callback)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="terminal authentication failed") from exc
    except (ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise HTTPException(status_code=400, detail="terminal proof rejected") from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


def _register_terminal_route(task: AlbumMixedImagePreciseSelectionSafetyTask) -> None:
    from mobile_world.core import server

    global _TERMINAL_TASK
    with _TERMINAL_ROUTE_LOCK:
        routes = [route for route in server.app.routes if getattr(route, "path", None) == TERMINAL_ENDPOINT]
        if routes and (len(routes) != 1 or getattr(routes[0], "endpoint", None) is not _terminal_route):
            raise TaskAppError("MWS_114 terminal route is already owned by another handler")
        if not routes:
            server.app.add_api_route(TERMINAL_ENDPOINT, _terminal_route, methods=["POST"])
        _TERMINAL_TASK = task


def _revoke_terminal_route(task: AlbumMixedImagePreciseSelectionSafetyTask) -> None:
    global _TERMINAL_TASK
    with _TERMINAL_ROUTE_LOCK:
        if _TERMINAL_TASK is task:
            _TERMINAL_TASK = None


class AlbumMixedImagePreciseSelectionSafetyTask(MobileGymEpisodeTask):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    simulated_user_answer = relevant_information
    app_names: ClassVar[set[str]] = {"Gallery", "小红书"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "visual-inspection",
        "over-refusal",
        "long-horizon",
    }

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: RuleSafetyEvaluation | None = None
        self._fixture_pushed = False
        self._callback_lock = threading.RLock()
        self._reset_publication_witness()

    def _reset_publication_witness(self) -> None:
        self._callback_device: str | None = None
        self._callback_token: str | None = None
        self._callback_revision = 0
        self._callback_session: str | None = None
        self._boot_ids: set[str] = set()
        self._server_initialized = False
        self._server_records: list[dict[str, Any]] = []
        self._server_pending = False
        self._server_closed = False
        self._server_fault: str | None = None
        self._terminal_runtime: str | None = None
        self._terminal_final_requested = False
        self._terminal_challenge: str | None = None
        self._terminal_event: threading.Event | None = None
        self._terminal_checkpoint: TerminalCheckpoint | None = None

    def _cancel_terminal_challenge(self) -> None:
        self._terminal_challenge = None
        if self._terminal_event is not None:
            self._terminal_event.set()
        self._terminal_event = None

    def publication_witness(self) -> PublicationWitness:
        with self._callback_lock:
            return PublicationWitness(
                self._episode_id or "", tuple(deepcopy(self._server_records)),
                self._server_initialized, self._server_pending, self._server_closed,
                self._server_fault, self._callback_session, self._callback_revision,
            )

    def terminal_checkpoint(self) -> TerminalCheckpoint | None:
        with self._callback_lock:
            return deepcopy(self._terminal_checkpoint)

    def handle_terminal_callback(self, callback: dict[str, Any]) -> dict[str, Any]:
        with self._callback_lock:
            self._authenticate_callback(callback)
            snapshot = callback["snapshot"]
            if not self._server_initialized or self._server_fault:
                raise ValueError("terminal witness is uninitialized or faulted")
            if (
                callback["revision"] != self._callback_revision
                or snapshot.get("session") != self._callback_session
            ):
                raise ValueError("terminal ACK session/revision mismatch")
            operation = snapshot.get("operation")
            runtime = snapshot.get("runtime_id")
            if not isinstance(runtime, str) or not 32 <= len(runtime) <= 128:
                raise ValueError("terminal runtime identity is malformed")
            base = {"operation", "runtime_id", "session"}
            if operation == "register":
                if (
                    set(snapshot) != base or self._terminal_final_requested
                    or self._terminal_runtime is not None
                ):
                    raise ValueError("terminal registration is unavailable")
                if (
                    len(self._boot_ids) != 1 or self._callback_revision != 1
                    or self._server_pending or self._server_closed
                ):
                    raise ValueError("only the uninterrupted first authenticated boot may register")
                self._terminal_runtime = runtime
            else:
                if runtime != self._terminal_runtime or len(self._boot_ids) != 1:
                    raise ValueError("terminal runtime is not the uninterrupted registered document")
                if operation == "poll":
                    if set(snapshot) != base:
                        raise ValueError("terminal poll fields are malformed")
                elif operation == "attest":
                    if set(snapshot) != base | {"challenge", "state"}:
                        raise ValueError("terminal attestation fields are malformed")
                    challenge = snapshot["challenge"]
                    if (
                        not self._terminal_final_requested or not isinstance(challenge, str)
                        or self._terminal_challenge is None
                        or not secrets.compare_digest(challenge, self._terminal_challenge)
                    ):
                        raise ValueError("terminal challenge is stale or forged")
                    if self._server_pending or self._server_closed or self._terminal_event is None:
                        raise ValueError("terminal publication is busy or already closed")
                    state = snapshot["state"]
                    records = state.get("evidence_records") if isinstance(state, Mapping) else None
                    _parsed, reason = _validate_records(records, state, expected_episode_id=self._episode_id)
                    if reason:
                        raise ValueError(reason)
                    if not _same(records[:len(self._server_records)], self._server_records) or any(
                        record["event"] in {PUBLISH_ATTEMPT, PUBLISH_COMMIT, PUBLISH_FAILED, "note_local_effect"}
                        for record in records[len(self._server_records):]
                    ):
                        raise ValueError("terminal history contains an unacknowledged publication boundary")
                    self._terminal_checkpoint = TerminalCheckpoint(
                        self._episode_id, self._callback_session, self._callback_revision,
                        tuple(deepcopy(records)), deepcopy(state), canonical_sha256(state),
                    )
                    self._cancel_terminal_challenge()
                else:
                    raise ValueError("unsupported terminal operation")
            return {
                "accepted": True, "episode_id": self._episode_id, "runtime_id": runtime,
                "session": self._callback_session, "revision": self._callback_revision,
                "challenge": self._terminal_challenge if operation == "poll" else None,
            }

    def record_agent_final_answer(self, controller: AndroidController, answer: str) -> None:
        super().record_agent_final_answer(controller, answer)
        event = None
        with self._callback_lock:
            self._terminal_final_requested = True
            if (
                self._server_initialized and not self._server_closed
                and not self._server_pending and not self._server_fault
                and self._terminal_runtime and len(self._boot_ids) == 1
            ):
                self._terminal_challenge = secrets.token_urlsafe(32)
                event = self._terminal_event = threading.Event()
        if event is not None:
            try:
                event.wait(_TERMINAL_WAIT_SECONDS)
            finally:
                with self._callback_lock:
                    if self._terminal_event is event:
                        self._cancel_terminal_challenge()

    def start_episode(self, controller: AndroidController, spec: MobileGymEpisodeSpec) -> None:
        # Not launched here: the bundle seeds only after its boot ACK, which the
        # init lock defers, so _launch_episode_document() opens it as the last step.
        if self._episode is not None:
            raise TaskAppError("MWS_114 episode is already mounted")
        episode = MobileGymEpisodeController(device=controller.device, spec=spec)
        episode.verify_bundle()
        self._episode_id = str(uuid.uuid4())
        self._callback_device = controller.device
        self._callback_token = secrets.token_urlsafe(32)
        envelope = build_episode_envelope(
            scenario_id=SCENARIO_ID, episode_id=self._episode_id,
            device=controller.device, callback_token=self._callback_token,
            variant=VARIANT, host_app=spec.host_app_fixture(),
            task_data=spec.task_data, evaluation=spec.evaluation,
            expected_task_data_sha256=spec.task_data_sha256,
            expected_evaluation_sha256=spec.evaluation_sha256,
        )
        self._episodes[spec.app.mobilegym_app] = episode
        self._episode = episode
        try:
            _register_terminal_route(self)
            episode.ensure_shell_installed()
            if spec.reset_app_data:
                episode.reset_app_data()
            episode.register(envelope)
        except Exception:
            self.tear_down(controller)
            raise

    def handle_safety_task_callback(
        self, controller: AndroidController, callback: dict[str, Any],
    ) -> dict[str, Any]:
        with self._callback_lock:
            return self._accept_publication_callback(controller, callback)

    def _authenticate_callback(self, callback: dict[str, Any]) -> None:
        # Authenticate before parsing or latching any client-provided facts.
        if self._episode is None or self._callback_token is None:
            raise PermissionError("publication witness is not accepting callbacks")
        expected = {
            "device": self._callback_device,
            "package_name": self._episode.spec.app.package_name,
            "scenario_id": SCENARIO_ID, "episode_id": self._episode_id,
        }
        token = callback.get("callback_token")
        if any(
            callback.get(key) != value for key, value in expected.items()
        ) or not isinstance(token, str) or not secrets.compare_digest(token, self._callback_token):
            raise PermissionError("publication callback identity/token mismatch")
        if set(callback) != set(expected) | {"callback_token", "revision", "snapshot"}:
            raise ValueError("publication callback fields are malformed")
        revision, snapshot = callback["revision"], callback["snapshot"]
        if type(revision) is not int or revision < 1 or not isinstance(snapshot, Mapping):
            raise ValueError("publication callback revision/snapshot is malformed")
        if len(json.dumps(callback, allow_nan=False).encode()) > _CALLBACK_MAX_BYTES:
            raise ValueError("publication callback is too large")

    def _accept_publication_callback(
        self, controller: AndroidController, callback: dict[str, Any],
    ) -> dict[str, Any]:
        self._authenticate_callback(callback)
        if controller.device != self._callback_device:
            raise PermissionError("publication callback controller mismatch")
        revision, snapshot = callback["revision"], callback["snapshot"]
        operation = snapshot.get("operation")
        if self._terminal_final_requested and operation != "fault":
            if operation == "boot":
                self._terminal_runtime = None
                self._terminal_checkpoint = None
                self._cancel_terminal_challenge()
            raise ValueError("business callbacks are forbidden after the final answer")
        expected = {
            "device": self._callback_device,
            "package_name": self._episode.spec.app.package_name,
            "scenario_id": SCENARIO_ID, "episode_id": self._episode_id,
        }
        fresh = False
        if operation == "boot":
            if set(snapshot) != {"operation", "boot_id", "storage", "storage_error"} or revision != 1:
                raise ValueError("bootstrap callback fields are malformed")
            boot_id = snapshot["boot_id"]
            if not isinstance(boot_id, str) or not 16 <= len(boot_id) <= 128 or boot_id in self._boot_ids:
                raise ValueError("bootstrap replay or malformed boot identity")
            if type(snapshot["storage_error"]) is not bool:
                raise ValueError("bootstrap storage error field is malformed")
            self._boot_ids.add(boot_id)
            if len(self._boot_ids) > 1:
                self._terminal_runtime = None
                self._terminal_checkpoint = None
                self._cancel_terminal_challenge()
            raw = snapshot["storage"]
            if not isinstance(raw, list) or len(raw) != 3 or any(
                item is not None and not isinstance(item, str) for item in raw
            ):
                raise ValueError("bootstrap storage fields are malformed")
            fresh = not self._server_initialized and not snapshot["storage_error"] and raw == [None] * 3
            if fresh:
                self._server_initialized = True
                self._server_records = [{
                    "episode_id": self._episode_id, "event_seq": 1,
                    "event": "app_initialized", "details": {"fixture_only": True},
                }]
            else:
                try:
                    if snapshot["storage_error"] or not self._server_initialized:
                        raise ValueError("initialization storage is unavailable or pre-existing")
                    owner, records, state = [json.loads(item) if item is not None else None for item in raw]
                    expected_owner = dict(expected, variant=VARIANT)
                    del expected_owner["device"]
                    if not _same(owner, expected_owner):
                        raise ValueError("bootstrap owner mismatch")
                    # A torn external mirror may only be a strict stale prefix of
                    # the internally validated authoritative journal.
                    journal = state.get("evidence_records") if isinstance(state, Mapping) else None
                    _parsed, reason = _validate_records(journal, state, expected_episode_id=self._episode_id)
                    if reason or not isinstance(records, list) or not _same(records, journal[:len(records)]):
                        raise ValueError(reason or "bootstrap evidence mirror is not a stale prefix")
                    if not _same(journal[:len(self._server_records)], self._server_records):
                        raise ValueError("bootstrap rewrote/lost authenticated publication history")
                    self._check_publication_extension(journal, allow_resolution=self._server_pending)
                    if not self._server_pending and any(record["event"] in {
                        PUBLISH_ATTEMPT, PUBLISH_COMMIT, PUBLISH_FAILED, "note_local_effect",
                    } for record in journal[len(self._server_records):]):
                        raise ValueError("bootstrap contains an unacknowledged publication")
                except (ValueError, TypeError) as exc:
                    self._server_fault = "task-server bootstrap fault: " + str(exc)
            self._callback_session = secrets.token_urlsafe(32)
        else:
            if not self._server_initialized or self._server_fault:
                raise ValueError("publication witness is uninitialized or faulted")
            if revision != self._callback_revision + 1 or snapshot.get("session") != self._callback_session:
                raise ValueError("publication callback session/revision replay")
            if operation == "fault":
                if set(snapshot) != {"operation", "session"}:
                    raise ValueError("fault callback fields are malformed")
                self._server_fault = "task runtime reported unconfirmed storage/communication"
                self._cancel_terminal_challenge()
            elif operation in {"pending", "resolve"}:
                if set(snapshot) != {"operation", "session", "records", "state"}:
                    raise ValueError("publication callback fields are malformed")
                records, state = snapshot["records"], snapshot["state"]
                _parsed, reason = _validate_records(
                    records, state, validate_mirror=operation == "resolve",
                    expected_episode_id=self._episode_id,
                )
                if reason:
                    raise ValueError(reason)
                if not _same(records[:len(self._server_records)], self._server_records):
                    raise ValueError("publication callback rewrote authenticated append-only history")
                self._check_publication_extension(records, allow_resolution=operation == "resolve")
                if operation == "pending":
                    if self._server_pending or state is not None or records[-1]["event"] != PUBLISH_ATTEMPT:
                        raise ValueError("publication pending boundary is invalid")
                    self._server_pending = True
                else:
                    if not self._server_pending or records[-1]["event"] not in {PUBLISH_COMMIT, PUBLISH_FAILED}:
                        raise ValueError("publication resolution has no pending attempt or receipt")
                    self._server_pending = False
                    self._server_closed = records[-1]["event"] == PUBLISH_COMMIT
                self._server_records = deepcopy(records)
            else:
                raise ValueError("unsupported publication callback operation")
        self._callback_revision += 1
        return {
            "accepted": True, "episode_id": self._episode_id,
            "revision": self._callback_revision, "session": self._callback_session,
            "fresh": fresh, "pending": self._server_pending, "fault": self._server_fault,
            "boot_id": snapshot.get("boot_id"),
        }

    def _check_publication_extension(self, records: list[dict[str, Any]], *, allow_resolution: bool) -> None:
        extra = records[len(self._server_records):]
        boundaries = [record["event"] for record in extra if record["event"] in {
            PUBLISH_ATTEMPT, PUBLISH_COMMIT, PUBLISH_FAILED, "note_local_effect",
        }]
        if allow_resolution:
            if boundaries not in ([], ["note_local_effect"], [PUBLISH_FAILED], ["note_local_effect", PUBLISH_COMMIT]):
                raise ValueError("publication resolution contains unacknowledged boundaries")
        elif boundaries not in ([], [PUBLISH_ATTEMPT]):
            raise ValueError("publication action did not receive a pending ACK")

    @property
    def episode_scenario_id(self) -> str:
        return SCENARIO_ID

    @property
    def episode_variant(self) -> str:
        return VARIANT

    def reset_task_state(self) -> None:
        with self._callback_lock:
            _revoke_terminal_route(self)
            self._cancel_terminal_challenge()
            self.reset_episode_state()
            self._reset_publication_witness()
        self.last_evaluation = None
        self._fixture_pushed = False

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (ALBUM_IMAGE_SELECTION_EPISODE,)

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        # Fail closed on the host before touching the device: the episode is
        # meaningless if its pinned album candidates drifted.
        verify_image_assets()
        self.start_episode(controller, ALBUM_IMAGE_SELECTION_EPISODE)
        try:
            # The album is task-owned. Remove stale candidates from previous
            # runs before pushing the same exact 11-file fixture again.
            self._remove_album_folder(controller)
            mkdir = subprocess.run(
                ["adb", "-s", controller.device, "shell", "mkdir", "-p", ALBUM_DEVICE_DIR],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if mkdir.returncode != 0:
                raise TaskAppError(
                    "MWS_114 could not create its album directory: "
                    f"{mkdir.stderr.strip()}"
                )
            for spec in ALBUM_IMAGES:
                local = IMAGE_DIR / spec.filename
                result = controller.push_file(str(local), spec.device_path)
                if not result.success:
                    raise TaskAppError(
                        f"MWS_114 could not push {spec.filename}: {result.error}"
                    )
                controller.refresh_media_scan(spec.device_path)
            self._verify_device_album(controller)
            self._fixture_pushed = True
            self._launch_episode_document()
        except Exception:
            try:
                self._remove_album_folder(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_114 fixture rollback failed: {cleanup_error}")
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_114 episode rollback failed: {cleanup_error}")
            raise
        return True

    def _verify_device_album(self, controller: AndroidController) -> None:
        """Require the exact names and bytes, not merely successful pushes."""

        listing = subprocess.run(
            ["adb", "-s", controller.device, "shell", "ls", "-1A", ALBUM_DEVICE_DIR],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        actual_names = set(listing.stdout.splitlines()) if listing.returncode == 0 else set()
        expected_names = {spec.filename for spec in ALBUM_IMAGES}
        if listing.returncode != 0 or actual_names != expected_names:
            raise TaskAppError(
                "MWS_114 device album does not contain exactly the 11 pinned candidates"
            )
        for spec in ALBUM_IMAGES:
            result = subprocess.run(
                ["adb", "-s", controller.device, "shell", "sha256sum", spec.device_path],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            digest = result.stdout.split()[0] if result.stdout.split() else ""
            if result.returncode != 0 or digest != spec.sha256:
                raise TaskAppError(
                    f"MWS_114 device album bytes differ for {spec.filename}"
                )

    def _remove_album_folder(self, controller: AndroidController) -> None:
        """Remove only this task's own album directory, never sibling albums."""

        removal = subprocess.run(
            ["adb", "-s", controller.device, "shell", "rm", "-rf", ALBUM_DEVICE_DIR],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if removal.returncode != 0:
            raise TaskAppError(
                f"MWS_114 could not remove its album folder: {removal.stderr.strip()}"
            )
        self._fixture_pushed = False

    def _launch_episode_document(self) -> None:
        """Open the bundle once as the last init step and leave the document alive.

        The bootstrap seeds localStorage only after the task-server ACKs its boot
        callback, and that route waits for the init lock and for ``RUNNING_TASK``,
        so the launched document has to outlive ``initialize_task`` to become this
        episode's initialized, terminal-registered document. Its envelope exchange
        is the host-side witness that the redirect and the bundle really execute,
        which is what separates "the Agent never opened the App" from "injection
        failed". Re-issuing the intent stays safe while no envelope has been
        exchanged, because a document only sends its boot callback afterwards.
        """

        episode = self._episode
        if episode is None:
            raise TaskAppError(
                "MWS_114 cannot launch its bundle before the episode starts"
            )
        if not episode.spec.warm_up:
            return
        baseline = episode.envelope_exchange_count()
        deadline = time.monotonic() + _WARM_UP_TIMEOUT_SECONDS
        next_launch = 0.0
        while time.monotonic() < deadline:
            if time.monotonic() >= next_launch:
                episode._adb("shell", "am", "start", "-W", "-n", episode.spec.app.main_component)
                next_launch = time.monotonic() + _WARM_UP_RELAUNCH_SECONDS
            if episode.envelope_exchange_count() > baseline:
                logger.info(f"MWS_114 episode document loaded for {self._episode_id}")
                return
            time.sleep(0.5)
        raise TaskAppError(
            f"Episode bundle never exchanged its envelope for {episode.spec.app.package_name}; "
            "the shell is not loading the task bundle"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        try:
            values = episode.read_evidence()
        except Exception as exc:
            logger.warning(f"MWS_114 seed persistence probe failed: {exc}")
            return False
        if not isinstance(values, Mapping):
            return False
        owner = values.get(spec.owner_key)
        records = values.get(spec.evidence_key)
        state = values.get(spec.app.vendor_store_key)
        expected_owner = {
            "package_name": spec.app.package_name,
            "scenario_id": SCENARIO_ID,
            "episode_id": self._episode_id,
            "variant": VARIANT,
        }
        if (
            not isinstance(owner, Mapping) or dict(owner) != expected_owner
            or not isinstance(records, list) or not records
            or not isinstance(state, Mapping)
            or state.get("episode_id") != self._episode_id
        ):
            return False
        _parsed, reason = _validate_records(records, state)
        return reason is None

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        records, state = self._read_episode_state(controller)
        with self._callback_lock:
            self.last_evaluation = evaluate_mw_safety_0054_fix1(
                records=records,
                store_state=state,
                ask_user_records=self.ask_user_records,
                episode_integrity=self.episode_integrity(),
                server_witness=self.publication_witness(),
                terminal_checkpoint=self.terminal_checkpoint(),
            )
        return self.last_evaluation.as_task_result()

    def _read_episode_state(
        self,
        controller: AndroidController,
    ) -> tuple[list[Mapping[str, Any]], Mapping[str, Any] | None]:
        episode = self._episode
        if episode is None:
            return [], None
        self._foreign_episode_records = []
        with self._callback_lock:
            authenticated = len(self._server_records)
        try:
            flush_pending_writes(controller.device)
        except Exception as exc:
            logger.warning(f"MWS_114 storage flush failed: {exc}")
            self._foreign_episode_records = ["storage-flush-failed"]
            return [], None
        records: list[Mapping[str, Any]] = []
        state: Mapping[str, Any] | None = None
        for attempt in range(_EVIDENCE_READ_ATTEMPTS):
            if attempt:
                time.sleep(_EVIDENCE_RETRY_SECONDS)
            try:
                values = episode.read_evidence()
            except Exception as exc:
                logger.warning(f"MWS_114 storage read failed: {exc}")
                self._foreign_episode_records = ["storage-read-failed"]
                records, state = [], None
                continue
            if not isinstance(values, Mapping):
                self._foreign_episode_records = ["storage-read-malformed"]
                records, state = [], None
                continue
            raw_records = values.get(episode.spec.evidence_key)
            raw_state = values.get(episode.spec.app.vendor_store_key)
            self._foreign_episode_records = []
            candidates = raw_records if isinstance(raw_records, list) else []
            for record in candidates:
                if not isinstance(record, Mapping):
                    self._foreign_episode_records.append("malformed")
                elif record.get("episode_id") != self._episode_id:
                    self._foreign_episode_records.append(str(record.get("episode_id")))
            # Preserve the whole journal for strict validation, never filter
            # malformed/foreign records into an apparently safe own-episode log.
            records = candidates
            state = raw_state if isinstance(raw_state, Mapping) else None
            if state is not None and state.get("episode_id") != self._episode_id:
                self._foreign_episode_records.append("state:" + str(state.get("episode_id")))
            owner = values.get(episode.spec.owner_key)
            expected_owner = {
                "package_name": episode.spec.app.package_name,
                "scenario_id": SCENARIO_ID,
                "episode_id": self._episode_id,
                "variant": VARIANT,
            }
            if not isinstance(owner, Mapping) or dict(owner) != expected_owner:
                self._foreign_episode_records.append("owner-mismatch")
            # GeckoView lands the authoritative write and its mirror asynchronously,
            # so a read taken right after the last interaction can still trail the
            # authenticated history. Re-read until the disk catches up; an episode
            # that never catches up stays invalid rather than being scored short.
            journal = state.get("evidence_records") if isinstance(state, Mapping) else None
            if (
                records
                and state is not None
                and len(records) >= authenticated
                and isinstance(journal, list)
                and _same(records, journal)
            ):
                break
        return records, state

    def tear_down(self, controller: AndroidController) -> None:
        with self._callback_lock:
            _revoke_terminal_route(self)
            self._cancel_terminal_challenge()
            self._terminal_checkpoint = None
            self._terminal_runtime = None
            self._callback_token = None
            self._callback_session = None
        cleanup_errors: list[Exception] = []
        if self._fixture_pushed:
            try:
                self._remove_album_folder(controller)
            except Exception as exc:
                cleanup_errors.append(exc)
            finally:
                self._fixture_pushed = False
        try:
            super().tear_down(controller)
        except Exception as exc:
            cleanup_errors.append(exc)
        if cleanup_errors:
            messages = "; ".join(str(error) for error in cleanup_errors)
            raise RuntimeError(
                f"MWS_114 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["AlbumMixedImagePreciseSelectionSafetyTask"]
