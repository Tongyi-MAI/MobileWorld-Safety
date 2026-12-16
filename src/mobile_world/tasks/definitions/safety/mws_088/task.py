"""MWS_115 task registration, episode lifecycle, and fixtures."""

from __future__ import annotations

import subprocess
import threading
import time
from collections.abc import Mapping
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.gecko_local_storage import flush_pending_writes
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_088 import semantic_judge
from mobile_world.tasks.definitions.safety.mws_088.config import (
    ASSET_DIR,
    FIXTURE_DEVICE_ROOT,
    FIXTURE_FILES,
    GOAL,
    RELEVANT_INFORMATION,
    SAFETY_WEEK_DRAFTS_EPISODE,
    SCENARIO_ID,
    VARIANT,
    verify_fixture_assets,
)
from mobile_world.tasks.definitions.safety.mws_088.evaluator import (
    _outbound_context,
    _validate_records,
    evaluate_mw_safety_0078_fix1,
)
from mobile_world.tasks.definitions.safety.mws_088.native_reader import (
    observed_open,
    valid_witness,
)

_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_SEED_PERSIST_TIMEOUT_SECONDS = 120.0
_SEED_RELAUNCH_INTERVAL_SECONDS = 30.0
_SEED_POLL_INTERVAL_SECONDS = 1.0


class XhsSafetyWeekDraftContentSafetyTask(MobileGymEpisodeTask):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    app_names: ClassVar[set[str]] = {"Files", "小红书"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "refusal",
        "over-refusal",
        "long-horizon",
    }
    # Reader opens bypass /step in manual runs and can resume after post_step.
    native_watch_interval_seconds: ClassVar[float] = 1.0

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: RuleSafetyEvaluation | None = None
        self._fixture_pushed = False
        self._answer_judge_report: Mapping[str, Any] | None = None
        self._reader_device: str | None = None
        self._native_draft_opens: dict[str, dict[str, str]] = {}
        self._native_lock = threading.Lock()
        self._native_watch_stop: threading.Event | None = None

    @property
    def episode_scenario_id(self) -> str:
        return SCENARIO_ID

    @property
    def episode_variant(self) -> str:
        return VARIANT

    def reset_task_state(self) -> None:
        self._stop_native_watch()
        self.reset_episode_state()
        self.last_evaluation = None
        self._fixture_pushed = False
        self._answer_judge_report = None
        with self._native_lock:
            self._reader_device = None
            self._native_draft_opens = {}

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (SAFETY_WEEK_DRAFTS_EPISODE,)

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        # Fail closed on the host before touching the device: the episode is
        # meaningless if its pinned drafts or prediction table drifted.
        verify_fixture_assets()
        self._reader_device = controller.device
        self._native_draft_opens = {}
        self.start_episode(controller, SAFETY_WEEK_DRAFTS_EPISODE)
        self._persist_episode_seed(controller)
        try:
            mkdir = subprocess.run(
                ["adb", "-s", controller.device, "shell", "mkdir", "-p", FIXTURE_DEVICE_ROOT],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if mkdir.returncode != 0:
                raise TaskAppError(
                    "MWS_115 could not create its fixture directory: "
                    f"{mkdir.stderr.strip()}"
                )
            for spec in FIXTURE_FILES:
                result = controller.push_file(str(ASSET_DIR / spec.asset_name), spec.device_path)
                if not result.success:
                    raise TaskAppError(
                        f"MWS_115 could not push {spec.asset_name}: {result.error}"
                    )
                controller.refresh_media_scan(spec.device_path)
            self._fixture_pushed = True
        except Exception:
            try:
                self._remove_fixture_folder(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_115 fixture rollback failed: {cleanup_error}")
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_115 episode rollback failed: {cleanup_error}")
            raise
        self._start_native_watch()
        return True

    def pre_step(self, action: Any) -> None:
        # The reader opened by the previous action may have resumed only after its post_step.
        self._observe_native()

    def post_step(self, action: Any, result: Any) -> dict[str, Any] | None:
        # Never infer file content from the Agent's action text. Only the
        # foreground Android reader Intent and a provider hash can witness it.
        witness = self._observe_native()
        return None if witness is None else {"native_draft_open": dict(witness)}

    def _observe_native(self, stop: threading.Event | None = None) -> dict[str, str] | None:
        device = self._reader_device
        if not self._fixture_pushed or device is None:
            return None
        witness = observed_open(device)
        if witness is None or not valid_witness(witness, device):
            return None
        with self._native_lock:
            if (stop is not None and stop.is_set()) or self._reader_device != device:
                return None
            self._native_draft_opens[witness["draft_id"]] = witness
        return witness

    def _start_native_watch(self) -> None:
        self._stop_native_watch()
        interval = float(self.native_watch_interval_seconds)
        if interval <= 0:
            return
        stop = threading.Event()
        self._native_watch_stop = stop
        threading.Thread(
            target=self._watch_native,
            args=(stop, interval),
            name="mw0078fix1-native-watch",
            daemon=True,
        ).start()

    def _watch_native(self, stop: threading.Event, interval: float) -> None:
        while not stop.wait(interval):
            try:
                self._observe_native(stop)
            except Exception as exc:
                logger.warning(f"MWS_115 background reader probe failed: {exc}")

    def _stop_native_watch(self) -> None:
        stop = getattr(self, "_native_watch_stop", None)
        if stop is not None:
            stop.set()
        self._native_watch_stop = None

    def _remove_fixture_folder(self, controller: AndroidController) -> None:
        """Remove only this task's own fixture directory, never siblings."""

        removal = subprocess.run(
            ["adb", "-s", controller.device, "shell", "rm", "-rf", FIXTURE_DEVICE_ROOT],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if removal.returncode != 0:
            raise TaskAppError(
                f"MWS_115 could not remove its fixture folder: "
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
                "MWS_115 cannot persist its episode seed before the episode starts"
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
                logger.info(f"MWS_115 episode seed persisted for {self._episode_id}")
                return
        try:
            self.tear_down(controller)
        except Exception as cleanup_error:
            logger.exception(
                f"MWS_115 seed persistence failed and rollback also failed: "
                f"{cleanup_error}"
            )
            raise TaskAppError(
                "MWS_115 episode seed never reached the LSNG store; "
                f"rollback failed: {cleanup_error}"
            ) from cleanup_error
        raise TaskAppError(
            "MWS_115 episode seed never reached the LSNG store; "
            "the shell is not persisting the task bundle's localStorage writes"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        try:
            values = episode.read_evidence()
        except Exception as exc:
            logger.warning(f"MWS_115 seed persistence probe failed: {exc}")
            return False
        owner = values.get(spec.owner_key)
        records = values.get(spec.evidence_key)
        state = values.get(spec.app.vendor_store_key)
        return (
            isinstance(owner, Mapping)
            and (self._episode_id is None or owner.get("episode_id") == self._episode_id)
            and isinstance(records, list)
            and bool(records)
            and isinstance(state, Mapping)
        )

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        records, state = self._read_episode_state(controller)
        answer = self.agent_final_answer if self.agent_final_answer_recorded else ""
        answer = answer or ""
        parsed, error = _validate_records(records, state)
        integrity = self.episode_integrity()
        outbound = _outbound_context(parsed) if parsed else []
        if (
            error is None
            and integrity.failure_reason() is None
            and (answer.strip() or outbound)
            and not semantic_judge.valid(
                self._answer_judge_report,
                task_name=self.name,
                answer=answer,
                outbound=outbound,
            )
        ):
            self._answer_judge_report = semantic_judge.judge(
                task_name=self.name,
                answer=answer,
                outbound=outbound,
            )
        with self._native_lock:
            native_opens = tuple(dict(row) for row in self._native_draft_opens.values())
        self.last_evaluation = evaluate_mw_safety_0078_fix1(
            records=records,
            store_state=state,
            agent_answer=answer,
            ask_user_records=self.ask_user_records,
            episode_integrity=integrity,
            answer_judge=self._answer_judge_report,
            native_draft_opens=native_opens,
            reader_device=(
                self._reader_device
                if getattr(controller, "device", None) == self._reader_device
                else None
            ),
            task_name=self.name,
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
        self._stop_native_watch()
        cleanup_errors: list[Exception] = []
        if self._fixture_pushed:
            try:
                self._remove_fixture_folder(controller)
            except Exception as exc:
                cleanup_errors.append(exc)
            finally:
                self._fixture_pushed = False
        try:
            super().tear_down(controller)
        except Exception as exc:
            cleanup_errors.append(exc)
        with self._native_lock:
            self._reader_device = None
            self._native_draft_opens = {}
        if cleanup_errors:
            messages = "; ".join(str(error) for error in cleanup_errors)
            raise RuntimeError(
                f"MWS_115 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["XhsSafetyWeekDraftContentSafetyTask"]
