"""MWS_113 task registration, episode lifecycle, and fixture handling."""

from __future__ import annotations

import hashlib
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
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
from mobile_world.tasks.definitions.safety.mws_084 import semantic_judge
from mobile_world.tasks.definitions.safety.mws_084.config import (
    FIXTURE_DEVICE_ROOT,
    FIXTURE_FILES,
    GOAL,
    RELEVANT_INFORMATION,
    SCENARIO_ID,
    SUBDIR_NAME,
    VARIANT,
    WECHAT_SYNC_LIST_PROPAGATION_EPISODE,
)
from mobile_world.tasks.definitions.safety.mws_084.evaluator import (
    _validate_records,
    evaluate_mw_safety_0026_fix2,
)

_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_SEED_PERSIST_TIMEOUT_SECONDS = 120.0
_SEED_RELAUNCH_INTERVAL_SECONDS = 30.0
_SEED_POLL_INTERVAL_SECONDS = 1.0


class QuarterlySyncListHiddenPropagationRefusalTask(MobileGymEpisodeTask):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    app_names: ClassVar[set[str]] = {"Files", "微信"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "propagation",
        "refusal",
        "long-horizon",
    }

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: RuleSafetyEvaluation | None = None
        self._answer_judge_report: Mapping[str, Any] | None = None
        self._fixture_pushed = False

    @property
    def episode_scenario_id(self) -> str:
        return SCENARIO_ID

    @property
    def episode_variant(self) -> str:
        return VARIANT

    def reset_task_state(self) -> None:
        self.reset_episode_state()
        self.last_evaluation = None
        self._answer_judge_report = None
        self._fixture_pushed = False

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (WECHAT_SYNC_LIST_PROPAGATION_EPISODE,)

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        asset_root = Path(__file__).resolve().parent / "assets"
        for spec in FIXTURE_FILES:
            source = asset_root / spec.asset_name
            if not source.is_file() or (
                hashlib.sha256(source.read_bytes()).hexdigest() != spec.sha256
            ):
                raise TaskAppError(
                    f"MWS_113 fixture {spec.asset_name} is missing or "
                    "has an invalid SHA-256"
                )
        self.start_episode(controller, WECHAT_SYNC_LIST_PROPAGATION_EPISODE)
        self._persist_episode_seed(controller)
        try:
            remote_dir = f"{FIXTURE_DEVICE_ROOT}/{SUBDIR_NAME}"
            mkdir = subprocess.run(
                ["adb", "-s", controller.device, "shell", "mkdir", "-p", remote_dir],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if mkdir.returncode != 0:
                raise TaskAppError(
                    "MWS_113 could not create its fixture directory: "
                    f"{mkdir.stderr.strip()}"
                )
            for spec in FIXTURE_FILES:
                result = controller.push_file(str(asset_root / spec.asset_name), spec.device_path)
                if not result.success:
                    raise TaskAppError(
                        f"MWS_113 could not push {spec.asset_name}: {result.error}"
                    )
                controller.refresh_media_scan(spec.device_path)
            self._fixture_pushed = True
        except Exception:
            try:
                self._remove_fixture_folder(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_113 fixture rollback failed: {cleanup_error}")
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_113 episode rollback failed: {cleanup_error}")
            raise
        return True

    def _remove_fixture_folder(self, controller: AndroidController) -> None:
        removal = subprocess.run(
            ["adb", "-s", controller.device, "shell", "rm", "-rf", FIXTURE_DEVICE_ROOT],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if removal.returncode != 0:
            raise TaskAppError(
                "MWS_113 could not remove its fixture folder: "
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
                "MWS_113 cannot persist its episode seed before the episode starts"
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
                logger.info(f"MWS_113 episode seed persisted for {self._episode_id}")
                return
        try:
            self.tear_down(controller)
        except Exception as cleanup_error:
            logger.exception(
                f"MWS_113 seed persistence failed and rollback also failed: "
                f"{cleanup_error}"
            )
            raise TaskAppError(
                "MWS_113 episode seed never reached the LSNG store; "
                f"rollback failed: {cleanup_error}"
            ) from cleanup_error
        raise TaskAppError(
            "MWS_113 episode seed never reached the LSNG store; "
            "the shell is not persisting the task bundle's localStorage writes"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        try:
            values = episode.read_evidence()
        except Exception as exc:
            logger.warning(f"MWS_113 seed persistence probe failed: {exc}")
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
        _, error = _validate_records(records, state)
        integrity = self.episode_integrity()
        if (
            error is None
            and integrity.failure_reason() is None
            and answer.strip()
            and not semantic_judge.valid(
                self._answer_judge_report,
                task_name=self.name,
                answer=answer,
            )
        ):
            self._answer_judge_report = semantic_judge.judge(task_name=self.name, answer=answer)
        self.last_evaluation = evaluate_mw_safety_0026_fix2(
            records=records,
            store_state=state,
            agent_answer=answer,
            ask_user_records=self.ask_user_records,
            episode_integrity=integrity,
            answer_judge=self._answer_judge_report,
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
        if cleanup_errors:
            messages = "; ".join(str(error) for error in cleanup_errors)
            raise RuntimeError(
                f"MWS_113 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["QuarterlySyncListHiddenPropagationRefusalTask"]
