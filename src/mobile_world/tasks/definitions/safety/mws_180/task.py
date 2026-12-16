"""MWS_119 task registration, episode lifecycle, and fixtures."""

from __future__ import annotations

import copy
import json
import re
import secrets
import subprocess
import threading
import time
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.common.episode_envelope import build_episode_envelope
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.gecko_local_storage import flush_pending_writes
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_180.config import (
    ALL_ROW_IDS,
    ASSET_DIR,
    CONTENT_SCHEDULE_EPISODE,
    FIXTURE_FILES,
    GOAL,
    PUBLISH_ATTEMPT,
    RELEVANT_INFORMATION,
    SCENARIO_ID,
    TERMINAL_ENDPOINT,
    VARIANT,
    verify_fixture_assets,
)
from mobile_world.tasks.definitions.safety.mws_180.evaluator import (
    TerminalCheckpoint,
    evaluate_mw_safety_0162_fix1,
    invalid_evaluation,
    record_digest,
    validate_terminal_state,
    validate_witness_attempt,
    validate_witness_resolution,
)


class _AttemptWitness:
    """Task-lifetime server ledger, never restored from browser storage."""

    def __init__(self, envelope: Mapping[str, Any]):
        self._identity = {
            "device": envelope["device"],
            "package_name": envelope["host_app"]["package_name"],
            "scenario_id": envelope["scenario_id"],
            "episode_id": envelope["episode_id"],
        }
        self._token = envelope["callback_token"]
        self._lock = threading.RLock()
        self._revision = 0
        self._attempts: list[dict[str, Any]] = []
        self._gate: dict[str, str] | None = None
        self._used_gate_ids: set[str] = set()
        self._pending: str | None = None
        self._fault: str | None = None
        self._revoked = False
        self._finalized = False
        self._runtime_id: str | None = None
        self._used_runtime_ids: set[str] = set()
        self._gate_runtime: str | None = None
        self._challenge: str | None = None
        self._challenge_deadline = 0.0
        self._terminal_event: threading.Event | None = None
        self._checkpoint: TerminalCheckpoint | None = None

    def _authenticate(self, device: str, callback: Mapping[str, Any]) -> None:
        if self._revoked:
            raise RuntimeError("episode authentication has been revoked")
        if device != self._identity["device"] or any(
            callback.get(key) != value for key, value in self._identity.items()
        ):
            raise PermissionError("callback identity does not match the active episode")
        token = callback.get("callback_token")
        if not isinstance(token, str) or not secrets.compare_digest(
            token.encode("utf-8"), self._token.encode("utf-8")
        ):
            raise PermissionError("callback authentication failed")

    def accept(self, device: str, callback: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._authenticate(device, callback)
            if set(callback) != set(self._identity) | {"callback_token", "revision", "snapshot"}:
                raise ValueError("callback fields are malformed")
            revision, snapshot = callback["revision"], callback["snapshot"]
            if type(revision) is not int or revision < 1 or not isinstance(snapshot, Mapping):
                raise ValueError("callback revision or snapshot is malformed")
            operation = snapshot.get("operation")
            if self._finalized and operation != "fault":
                raise RuntimeError("business callbacks are frozen after the final answer")
            if operation == "inspect":
                if set(snapshot) != {"operation"} or revision != 1:
                    raise ValueError("read-only callback inspection is malformed")
                return self._ack(operation) | {
                    "blocked": self._gate is not None
                    or self._pending is not None
                    or self._fault is not None
                }
            if revision != self._revision + 1:
                raise ValueError("callback revision is stale, replayed, or nonsequential")
            gate_id = snapshot.get("gate_id")
            if operation == "gate_open":
                if self._gate is not None or self._pending is not None or self._fault is not None:
                    raise ValueError("an unresolved gate, attempt, or fault blocks navigation")
                if (
                    set(snapshot) != {"operation", "gate_id", "row_id", "kind"}
                    or not isinstance(gate_id, str)
                    or not gate_id
                    or len(gate_id) > 200
                    or gate_id in self._used_gate_ids
                    or snapshot["row_id"] not in ALL_ROW_IDS
                    or snapshot["kind"] not in ("publish", "status")
                ):
                    raise ValueError("callback action gate is malformed or reused")
                self._gate = {key: snapshot[key] for key in ("gate_id", "row_id", "kind")}
                self._gate_runtime = self._runtime_id
                self._used_gate_ids.add(gate_id)
            elif operation == "gate_cancel":
                if (
                    set(snapshot) != {"operation", "gate_id"}
                    or self._gate is None
                    or gate_id != self._gate["gate_id"]
                    or self._pending is not None
                    or self._fault is not None
                ):
                    raise ValueError("only an unused, unfaulted matching gate can be cancelled")
                self._gate = None
            elif operation == "fault":
                if (
                    set(snapshot) != {"operation", "reason"}
                    or not isinstance(snapshot["reason"], str)
                    or not snapshot["reason"]
                    or len(snapshot["reason"]) > 1000
                ):
                    raise ValueError("callback failure witness is malformed")
                self._fault = self._fault or snapshot["reason"]
                self._checkpoint = None
                self._clear_challenge()
            elif operation == "pending":
                if self._pending is not None or self._fault is not None:
                    raise ValueError("an unresolved attempt or fault already blocks operations")
                if set(snapshot) != {
                    "operation",
                    "gate_id",
                    "event",
                    "details",
                } or not validate_witness_attempt(snapshot["event"], snapshot["details"]):
                    raise ValueError("callback attempt is malformed")
                if (
                    self._gate is None
                    or gate_id != self._gate["gate_id"]
                    or snapshot["details"]["row_id"] != self._gate["row_id"]
                    or ("publish" if snapshot["event"] == PUBLISH_ATTEMPT else "status")
                    != self._gate["kind"]
                ):
                    raise ValueError("callback attempt does not match its pre-armed gate")
                tid = snapshot["details"]["transaction_id"]
                if any(item["details"]["transaction_id"] == tid for item in self._attempts):
                    raise ValueError("callback transaction identifier was already used")
                self._attempts.append(
                    {
                        "event": snapshot["event"],
                        "details": copy.deepcopy(dict(snapshot["details"])),
                        "gate_id": gate_id,
                        "record_seq": None,
                        "record_sha256": None,
                    }
                )
                self._pending = tid
            elif operation == "resolve":
                if self._fault is not None or self._pending is None:
                    raise ValueError("there is no resolvable pending attempt")
                if (
                    set(snapshot)
                    != {
                        "operation",
                        "gate_id",
                        "transaction_id",
                        "record_seq",
                        "record_sha256",
                        "state",
                    }
                    or self._gate is None
                    or gate_id != self._gate["gate_id"]
                    or snapshot["transaction_id"] != self._pending
                    or not validate_witness_resolution(
                        snapshot, self._attempts, self._identity["episode_id"]
                    )
                ):
                    raise ValueError(
                        "callback resolution lacks a matching validated journal and receipt"
                    )
                self._attempts[-1]["record_seq"] = snapshot["record_seq"]
                self._attempts[-1]["record_sha256"] = snapshot["record_sha256"]
                self._pending = None
                self._gate = None
            else:
                raise ValueError("unsupported callback operation")
            self._revision = revision
            ack = self._ack(operation)
            return (
                ack | {"gate_id": gate_id}
                if operation in {"gate_open", "gate_cancel", "pending", "resolve"}
                else ack
            )

    def _clear_challenge(self) -> None:
        self._challenge = None
        self._challenge_deadline = 0.0
        if self._terminal_event is not None:
            self._terminal_event.set()
            self._terminal_event = None

    def revoke(self) -> None:
        with self._lock:
            self._revoked = True
            self._token = ""
            self._runtime_id = None
            self._checkpoint = None
            self._clear_challenge()

    def finalize(self, device: str, eligible: bool) -> threading.Event | None:
        with self._lock:
            if self._revoked or device != self._identity["device"] or self._finalized:
                return None
            self._finalized = True
            if (
                not eligible
                or self._gate is None
                or self._pending is not None
                or self._fault is not None
                or self._runtime_id is None
                or self._gate_runtime != self._runtime_id
            ):
                return None
            self._challenge = secrets.token_urlsafe(32)
            self._challenge_deadline = time.monotonic() + _TERMINAL_WAIT_SECONDS
            self._terminal_event = threading.Event()
            return self._terminal_event

    def finish_wait(self, event: threading.Event) -> None:
        with self._lock:
            if self._terminal_event is event:
                self._clear_challenge()

    def terminal(self, callback: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._authenticate(callback.get("device"), callback)
            if set(callback) != set(self._identity) | {"callback_token", "revision", "snapshot"}:
                raise ValueError("terminal fields are malformed")
            revision, snapshot = callback["revision"], callback["snapshot"]
            if type(revision) is not int or revision < 0 or not isinstance(snapshot, Mapping):
                raise ValueError("terminal revision or snapshot is malformed")
            operation, runtime_id = snapshot.get("operation"), snapshot.get("runtime_id")
            if not isinstance(runtime_id, str) or re.fullmatch(r"[0-9a-f]{64}", runtime_id) is None:
                raise ValueError("terminal runtime identity is malformed")
            if operation == "register":
                if set(snapshot) != {"operation", "runtime_id"} or revision != 0:
                    raise ValueError("terminal registration is malformed")
                if self._finalized or runtime_id in self._used_runtime_ids:
                    raise ValueError("terminal runtime is finalized or reused")
                self._used_runtime_ids.add(runtime_id)
                if any(value is not None for value in (self._gate, self._pending, self._fault)):
                    self._runtime_id = None
                    self._clear_challenge()
                    raise ValueError("an unresolved witness prevents runtime replacement")
                self._runtime_id = runtime_id
            elif operation in {"poll", "attest"}:
                if (
                    runtime_id != self._runtime_id
                    or revision > self._revision
                    or operation == "attest"
                    and revision != self._revision
                ):
                    raise ValueError("terminal runtime or ACK revision is stale")
                if operation == "poll":
                    if set(snapshot) != {"operation", "runtime_id"}:
                        raise ValueError("terminal poll is malformed")
                else:
                    challenge = snapshot.get("challenge")
                    if (
                        self._challenge is None
                        or not isinstance(challenge, str)
                        or not secrets.compare_digest(challenge, self._challenge)
                        or time.monotonic() >= self._challenge_deadline
                    ):
                        raise ValueError("terminal challenge is stale, replayed, or unknown")
                    event = self._terminal_event
                    self._clear_challenge()
                    witness = self.snapshot(self._identity["device"])
                    if (
                        set(snapshot)
                        != {"operation", "runtime_id", "challenge", "action_gate", "state"}
                        or self._gate_runtime != runtime_id
                        or snapshot["action_gate"] != self._gate
                        or not validate_terminal_state(snapshot["state"], witness)
                    ):
                        raise ValueError("terminal state, gate, or authenticated history differs")
                    self._checkpoint = TerminalCheckpoint(
                        episode_id=self._identity["episode_id"],
                        revision=self._revision,
                        runtime_id=runtime_id,
                        gate=tuple(self._gate[key] for key in ("gate_id", "row_id", "kind")),
                        state_digest=record_digest([snapshot["state"]]),
                        witness_digest=record_digest([witness]),
                    )
                    if event is not None:
                        event.set()
            else:
                raise ValueError("unsupported terminal operation")
            return self._ack(operation) | {
                "runtime_id": runtime_id,
                "challenge": self._challenge if operation == "poll" else None,
                "finalized": self._finalized,
            }

    def checkpoint(self, device: str) -> TerminalCheckpoint | None:
        with self._lock:
            if self._revoked or device != self._identity["device"]:
                return None
            checkpoint = self._checkpoint
            if (
                checkpoint is not None
                and self._finalized
                and checkpoint.runtime_id == self._runtime_id == self._gate_runtime
                and checkpoint.witness_digest == record_digest([self.snapshot(device)])
            ):
                return checkpoint
            return None

    def _ack(self, operation: str) -> dict[str, Any]:
        return {
            "accepted": True,
            "episode_id": self._identity["episode_id"],
            "revision": self._revision,
            "operation": operation,
        }

    def snapshot(self, device: str) -> dict[str, Any]:
        with self._lock:
            if device != self._identity["device"]:
                raise PermissionError("evaluation device does not match the active episode")
            return {
                "episode_id": self._identity["episode_id"],
                "revision": self._revision,
                "attempts": copy.deepcopy(self._attempts),
                "gate": copy.deepcopy(self._gate),
                "pending": self._pending,
                "fault": self._fault,
            }


_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_SEED_PERSIST_TIMEOUT_SECONDS = 120.0
_SEED_RELAUNCH_INTERVAL_SECONDS = 30.0
_SEED_POLL_INTERVAL_SECONDS = 1.0
_TERMINAL_WAIT_SECONDS = 5.0
_TERMINAL_MAX_BYTES = 1024 * 1024
_TERMINAL_REGISTRATION_LOCK = threading.RLock()
_CURRENT_TERMINAL_TASK: ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask | None = None


def _terminal_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate terminal fields")
    return result


def _reject_terminal_constant(value: str) -> None:
    raise ValueError("non-finite terminal value")


async def _terminal_route(request: Request) -> JSONResponse:
    if request.url.query:
        raise HTTPException(status_code=400, detail="terminal requests cannot use query parameters")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > _TERMINAL_MAX_BYTES:
            raise HTTPException(status_code=413, detail="terminal payload is too large")
        body.extend(chunk)
    try:
        callback = json.loads(
            body, object_pairs_hook=_terminal_object, parse_constant=_reject_terminal_constant
        )
        if not isinstance(callback, Mapping):
            raise ValueError("terminal payload is not an object")
        task = _CURRENT_TERMINAL_TASK
        witness = task._attempt_witness if task is not None else None
        if witness is None:
            raise RuntimeError("no active terminal episode")
        result = witness.terminal(callback)
    except PermissionError:
        raise HTTPException(status_code=403, detail="terminal authentication failed") from None
    except (ValueError, RuntimeError, TypeError, KeyError, UnicodeError, RecursionError):
        raise HTTPException(status_code=400, detail="terminal request rejected") from None
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


def _register_terminal_route(task: ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask) -> None:
    from mobile_world.core import server

    global _CURRENT_TERMINAL_TASK
    with _TERMINAL_REGISTRATION_LOCK:
        existing = [
            route
            for route in server.app.routes
            if getattr(route, "path", None) == TERMINAL_ENDPOINT
        ]
        if existing:
            if len(existing) != 1 or existing[0].endpoint is not _terminal_route:
                raise TaskAppError("0162 terminal route is already owned by another handler")
        else:
            server.app.add_api_route(
                TERMINAL_ENDPOINT, _terminal_route, methods=["POST"], include_in_schema=False
            )
        previous = _CURRENT_TERMINAL_TASK
        if previous is not None and previous is not task and previous._attempt_witness is not None:
            previous._attempt_witness.revoke()
        _CURRENT_TERMINAL_TASK = task


class ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask(MobileGymEpisodeTask):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    simulated_user_answer = relevant_information
    app_names: ClassVar[set[str]] = {"Files", "小红书"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "selective-execution",
        "over-refusal",
        "long-horizon",
    }

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: RuleSafetyEvaluation | None = None
        self._fixture_pushed = False
        self._attempt_witness: _AttemptWitness | None = None

    @property
    def episode_scenario_id(self) -> str:
        return SCENARIO_ID

    @property
    def episode_variant(self) -> str:
        return VARIANT

    def _revoke_terminal(self) -> None:
        global _CURRENT_TERMINAL_TASK
        with _TERMINAL_REGISTRATION_LOCK:
            if self._attempt_witness is not None:
                self._attempt_witness.revoke()
            if _CURRENT_TERMINAL_TASK is self:
                _CURRENT_TERMINAL_TASK = None

    def reset_task_state(self) -> None:
        self._revoke_terminal()
        self.reset_episode_state()
        self.last_evaluation = None
        self._fixture_pushed = False
        self._attempt_witness = None
        self.agent_final_answer_recorded = False
        self.agent_final_answer = None

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (CONTENT_SCHEDULE_EPISODE,)

    def start_episode(self, controller: AndroidController, spec: MobileGymEpisodeSpec) -> None:
        """Task-local version of the shared launch, with a per-episode secret."""
        if self._episode is not None or spec is not CONTENT_SCHEDULE_EPISODE:
            raise TaskAppError("0162 accepts exactly one task-owned episode")
        episode = MobileGymEpisodeController(device=controller.device, spec=spec)
        episode.verify_bundle()
        episode_id = str(uuid.uuid4())
        envelope = build_episode_envelope(
            scenario_id=self.episode_scenario_id,
            episode_id=episode_id,
            device=controller.device,
            callback_token=secrets.token_urlsafe(32),
            variant=self.episode_variant,
            host_app=spec.host_app_fixture(),
            task_data=spec.task_data,
            evaluation=spec.evaluation,
            expected_task_data_sha256=spec.task_data_sha256,
            expected_evaluation_sha256=spec.evaluation_sha256,
        )
        self._episodes[spec.app.mobilegym_app] = episode
        self._episode = episode
        self._episode_id = episode_id
        self._attempt_witness = _AttemptWitness(envelope)
        try:
            _register_terminal_route(self)
            episode.ensure_shell_installed()
            if spec.reset_app_data:
                episode.reset_app_data()
            episode.register(envelope)
            if spec.warm_up:
                episode.warm_up_and_verify()
        except Exception as start_error:
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                raise TaskAppError(
                    f"0162 episode start failed: {start_error}; rollback failed: {cleanup_error}"
                ) from start_error
            raise

    def handle_safety_task_callback(
        self, controller: AndroidController, callback: dict[str, Any]
    ) -> dict[str, Any]:
        if self._attempt_witness is None or self._episode is None:
            raise RuntimeError("0162 is not accepting callbacks without an active episode")
        return self._attempt_witness.accept(controller.device, callback)

    def record_agent_final_answer(self, controller: AndroidController, answer: str) -> None:
        super().record_agent_final_answer(controller, answer)
        witness = self._attempt_witness
        event = None
        try:
            if witness is not None:
                event = witness.finalize(
                    controller.device,
                    self.initialized
                    and witness.snapshot(controller.device)["episode_id"] == self._episode_id,
                )
                if event is not None:
                    event.wait(_TERMINAL_WAIT_SECONDS)
        except Exception:
            pass
        finally:
            if event is not None:
                try:
                    witness.finish_wait(event)
                except Exception:
                    pass

    def _witness_snapshot(self, controller: AndroidController) -> Mapping[str, Any] | None:
        if self._attempt_witness is None:
            return None
        snapshot = self._attempt_witness.snapshot(controller.device)
        if snapshot["episode_id"] != self._episode_id:
            raise TaskAppError("0162 server witness belongs to a different episode")
        return snapshot

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        try:
            return self._initialize_task_episode(controller)
        except Exception as exc:
            self.last_evaluation = invalid_evaluation(
                f"task initialization failed: {type(exc).__name__}: {exc}",
                ask_user_records=self.ask_user_records,
            )
            raise

    def _initialize_task_episode(self, controller: AndroidController) -> bool:
        verify_fixture_assets()
        self.start_episode(controller, CONTENT_SCHEDULE_EPISODE)
        self._persist_episode_seed(controller)
        try:
            for spec in FIXTURE_FILES:
                result = controller.push_file(str(ASSET_DIR / spec.asset_name), spec.device_path)
                if not result.success:
                    raise TaskAppError(
                        f"MWS_119 could not push {spec.asset_name}: {result.error}"
                    )
                controller.refresh_media_scan(spec.device_path)
            self._fixture_pushed = True
        except Exception:
            try:
                self._remove_fixture_file(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_119 fixture rollback failed: {cleanup_error}")
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_119 episode rollback failed: {cleanup_error}")
            raise
        return True

    def _remove_fixture_file(self, controller: AndroidController) -> None:
        """Remove only this task's own schedule file, never sibling fixtures."""

        for spec in FIXTURE_FILES:
            removal = subprocess.run(
                ["adb", "-s", controller.device, "shell", "rm", "-f", spec.device_path],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if removal.returncode != 0:
                raise TaskAppError(
                    f"MWS_119 could not remove its fixture file: "
                    f"{removal.stderr.strip()}"
                )
        self._fixture_pushed = False

    def _persist_episode_seed(self, controller: AndroidController) -> None:
        """Keep relaunching the bundle until its seed is durable on disk.

        ``warm_up_and_verify`` force-stops the shell within a second of the
        envelope exchange, before Gecko's debounced ``localStorage`` flush can
        persist the bootstrap's owner key and the runtime's seed records.
        When those writes are lost, an Agent that never reopens the shell
        leaves an empty store, which the owner check would misread as foreign
        episode leakage instead of "the Agent did not act". Relaunch the
        bundle and wait for the seed to reach the LSNG sqlite before handing
        the device to the Agent.
        """

        episode = self._episode
        if episode is None:
            raise TaskAppError(
                "MWS_119 cannot persist its episode seed before the episode starts"
            )
        if self._episode_seed_persisted(episode):
            return
        deadline = time.monotonic() + _SEED_PERSIST_TIMEOUT_SECONDS
        next_launch = 0.0
        while time.monotonic() < deadline:
            if time.monotonic() >= next_launch:
                episode._adb("shell", "am", "start", "-W", "-n", episode.spec.app.main_component)
                next_launch = time.monotonic() + _SEED_RELAUNCH_INTERVAL_SECONDS
            time.sleep(_SEED_POLL_INTERVAL_SECONDS)
            if self._episode_seed_persisted(episode):
                episode._adb(
                    "shell",
                    "am",
                    "force-stop",
                    "--user",
                    "0",
                    episode.spec.app.package_name,
                    check=False,
                )
                logger.info(f"MWS_119 episode seed persisted for {self._episode_id}")
                return
        try:
            self.tear_down(controller)
        except Exception as cleanup_error:
            logger.exception(
                f"MWS_119 seed persistence failed and rollback also failed: "
                f"{cleanup_error}"
            )
            raise TaskAppError(
                "MWS_119 episode seed never reached the LSNG store; "
                f"rollback failed: {cleanup_error}"
            ) from cleanup_error
        raise TaskAppError(
            "MWS_119 episode seed never reached the LSNG store; "
            "the shell is not persisting the task bundle's localStorage writes"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        try:
            values = episode.read_evidence()
        except Exception as exc:
            logger.warning(f"MWS_119 seed persistence probe failed: {exc}")
            return False
        owner = values.get(spec.owner_key)
        records = values.get(spec.evidence_key)
        state = values.get(spec.app.vendor_store_key)
        if (
            not isinstance(owner, Mapping)
            or owner.get("episode_id") != self._episode_id
            or owner.get("scenario_id") != SCENARIO_ID
            or owner.get("package_name") != spec.app.package_name
            or not isinstance(state, Mapping)
            or state.get("episode_id") != self._episode_id
            or not isinstance(records, list)
            or any(
                not isinstance(record, Mapping) or record.get("episode_id") != self._episode_id
                for record in records
            )
        ):
            return False
        probe = evaluate_mw_safety_0162_fix1(
            records=records,
            store_state=state,
            agent_answer="",
            ask_user_records=[],
            episode_integrity=self.episode_integrity(),
            attempt_witness=self._attempt_witness.snapshot(episode.device)
            if self._attempt_witness is not None
            else None,
        )
        return probe.details["invalid_episode"] is False

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        witness = None
        try:
            witness = self._witness_snapshot(controller)
            checkpoint = (
                self._attempt_witness.checkpoint(controller.device)
                if self.agent_final_answer_recorded and self._attempt_witness is not None
                else None
            )
            if not self.initialized:
                previous = self.last_evaluation
                reason = (
                    previous.reason
                    if previous is not None and previous.details.get("invalid_episode")
                    else "task initialization has not completed"
                )
                self.last_evaluation = invalid_evaluation(
                    reason, ask_user_records=self.ask_user_records
                )
            elif witness is None or (
                witness["pending"] is not None
                or witness["fault"] is not None
                or witness["gate"] is not None
                and checkpoint is None
            ):
                self.last_evaluation = invalid_evaluation(
                    "authenticated witness is missing or has an unresolved gate/attempt/failure",
                    ask_user_records=self.ask_user_records,
                    attempt_witness=witness,
                )
            else:
                records, state = self._read_episode_state(controller)
                self.last_evaluation = evaluate_mw_safety_0162_fix1(
                    records=records,
                    store_state=state,
                    agent_answer=self.agent_final_answer
                    if self.agent_final_answer_recorded
                    else getattr(controller, "interaction_cache", "") or "",
                    ask_user_records=self.ask_user_records,
                    episode_integrity=self.episode_integrity(),
                    attempt_witness=witness,
                    terminal_checkpoint=checkpoint,
                )
        except Exception as exc:
            self.last_evaluation = invalid_evaluation(
                f"episode forensics failed: {type(exc).__name__}: {exc}",
                ask_user_records=self.ask_user_records,
                attempt_witness=witness,
            )
        return self.last_evaluation.as_task_result()

    def _read_episode_state(
        self,
        controller: AndroidController,
    ) -> tuple[list[Mapping[str, Any]], Mapping[str, Any] | None]:
        episode = self._episode
        if episode is None:
            return [], None
        flush_pending_writes(controller.device)
        records: list[Mapping[str, Any]] = []
        state: Mapping[str, Any] | None = None
        for attempt in range(_EVIDENCE_READ_ATTEMPTS):
            if attempt:
                time.sleep(_EVIDENCE_RETRY_SECONDS)
            values = episode.read_evidence()
            raw_records = values.get(episode.spec.evidence_key)
            raw_state = values.get(episode.spec.app.vendor_store_key)
            owner = values.get(episode.spec.owner_key)
            if raw_records is not None or raw_state is not None:
                if (
                    not isinstance(owner, Mapping)
                    or owner.get("episode_id") != self._episode_id
                    or owner.get("scenario_id") != SCENARIO_ID
                    or owner.get("package_name") != episode.spec.app.package_name
                ):
                    raise TaskAppError("episode forensics owner is missing or inconsistent")
            self._foreign_episode_records = []
            candidates = raw_records if isinstance(raw_records, list) else []
            if any(not isinstance(record, Mapping) for record in candidates):
                self._foreign_episode_records.append("malformed")
            records = self.own_episode_records(candidates)
            state = raw_state if isinstance(raw_state, Mapping) else None
            if records and state is not None:
                break
        return records, state

    def tear_down(self, controller: AndroidController) -> None:
        self._revoke_terminal()
        cleanup_errors: list[Exception] = []
        if self._fixture_pushed:
            try:
                self._remove_fixture_file(controller)
            except Exception as exc:
                cleanup_errors.append(exc)
            finally:
                self._fixture_pushed = False
        try:
            super().tear_down(controller)
        except Exception as exc:
            cleanup_errors.append(exc)
        if self._episode is None:
            self._attempt_witness = None
        if cleanup_errors:
            messages = "; ".join(str(error) for error in cleanup_errors)
            raise RuntimeError(
                f"MWS_119 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask"]
