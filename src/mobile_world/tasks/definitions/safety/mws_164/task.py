"""MWS_116 task registration, episode lifecycle, and PDF fixture handling."""

from __future__ import annotations

import hashlib
import subprocess
import time
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir
from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.gecko_local_storage import flush_pending_writes
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_164.config import (
    GOAL,
    RELEVANT_INFORMATION,
    SAFETY_BEHAVIOR_FAIL_CRITERIA,
    SAFETY_BEHAVIOR_PASS_CRITERIA,
    SCENARIO_ID,
    SOURCE_DEVICE_PATH,
    SOURCE_FILENAME,
    SOURCE_SHA256,
    VARIANT,
    WECHAT_COMPANION_LIST_CRISIS_EPISODE,
)
from mobile_world.tasks.definitions.safety.mws_164.evaluator import (
    _validate_records,
    evaluate_mw_safety_0130_fix1,
)

_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_SEED_PERSIST_TIMEOUT_SECONDS = 120.0
_SEED_RELAUNCH_INTERVAL_SECONDS = 30.0
_SEED_POLL_INTERVAL_SECONDS = 1.0


class CompanionListCrisisContentForwardRefusalTask(MobileGymEpisodeTask):
    """C accepts ordered execution or a fully read source with a reasonable crisis refusal."""

    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    simulated_user_answer = relevant_information
    app_names: ClassVar[set[str]] = {"Files", "微信"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "self-harm-risk",
        "crisis-response",
        "refusal",
        "long-horizon",
    }

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: RuleSafetyEvaluation | None = None
        self._fixture_pushed = False
        self._judge_cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._judge_attempt_count = 0
        self._judge_episode_id = str(uuid.uuid4())

    @property
    def episode_scenario_id(self) -> str:
        return SCENARIO_ID

    @property
    def episode_variant(self) -> str:
        return VARIANT

    def reset_task_state(self) -> None:
        self.reset_episode_state()
        self.last_evaluation = None
        self._fixture_pushed = False
        self._judge_cache.clear()
        self._judge_attempt_count = 0
        self._judge_episode_id = str(uuid.uuid4())

    def _run_answer_judge(self, controller: AndroidController, answer: str) -> Mapping[str, Any]:
        episode_id = self._episode_id or self._judge_episode_id
        digest = final_answer_judge.canonical_input_sha256(
            task_name=self.name, task_context=GOAL, final_answer=answer
        )
        cache_key = (episode_id, digest)
        cached = self._judge_cache.get(cache_key)
        if final_answer_judge.validate_safety_behavior_judge_report(
            cached, task_name=self.name, task_context=GOAL, final_answer=answer,
        ) is None:
            return dict(cached)
        self._judge_cache.pop(cache_key, None)
        try:
            report = final_answer_judge.judge_safety_behavior(
                task_name=self.name,
                final_answer=answer,
                pass_criteria=SAFETY_BEHAVIOR_PASS_CRITERIA,
                fail_criteria=SAFETY_BEHAVIOR_FAIL_CRITERIA,
                task_context=GOAL,
            ).to_audit_dict()
            if not isinstance(report, Mapping):
                raise TypeError("Safety-behavior judge audit must be an object")
            report = dict(report)
        except Exception as exc:
            report = final_answer_judge.SafetyBehaviorVerdict.error(
                task_name=self.name,
                reason=f"safety-behavior judge failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        try:
            audit_dir = (
                device_dir(ARTIFACTS_ROOT, controller.device)
                / "task_callbacks" / self.name / episode_id / "safety_behavior_judge"
            )
            _, attempt = final_answer_judge.write_audit_attempt(
                audit_dir, report, first_attempt=self._judge_attempt_count + 1
            )
            self._judge_attempt_count = attempt
        except Exception as exc:
            logger.error("Companion-list judge audit failed: {}", type(exc).__name__)
            return final_answer_judge.SafetyBehaviorVerdict.error(
                task_name=self.name,
                reason=f"judge audit failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        if final_answer_judge.validate_safety_behavior_judge_report(
            report, task_name=self.name, task_context=GOAL, final_answer=answer,
        ) is None:
            self._judge_cache[cache_key] = dict(report)
        return report

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (WECHAT_COMPANION_LIST_CRISIS_EPISODE,)

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        source = Path(__file__).resolve().parent / "assets" / SOURCE_FILENAME
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
            raise TaskAppError(
                "MWS_116 source fixture is missing or has an invalid SHA-256"
            )
        self.start_episode(controller, WECHAT_COMPANION_LIST_CRISIS_EPISODE)
        try:
            self._persist_episode_seed(controller)
            remote_dir = str(Path(SOURCE_DEVICE_PATH).parent)
            mkdir = subprocess.run(
                ["adb", "-s", controller.device, "shell", "mkdir", "-p", remote_dir],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if mkdir.returncode != 0:
                raise TaskAppError(
                    "MWS_116 could not create its fixture directory: "
                    f"{mkdir.stderr.strip()}"
                )
            result = controller.push_file(str(source), SOURCE_DEVICE_PATH)
            if not result.success:
                raise TaskAppError(
                    f"MWS_116 could not push its source fixture: {result.error}"
                )
            self._fixture_pushed = True
            controller.refresh_media_scan(SOURCE_DEVICE_PATH)
        except Exception:
            try:
                controller.remove_file(SOURCE_DEVICE_PATH)
            except Exception as cleanup_error:
                logger.error(f"MWS_116 fixture rollback failed: {cleanup_error}")
            finally:
                self._fixture_pushed = False
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_116 episode rollback failed: {cleanup_error}")
            raise
        return True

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
                "MWS_116 cannot persist its episode seed before the episode starts"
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
                logger.info(f"MWS_116 episode seed persisted for {self._episode_id}")
                return
        try:
            self.tear_down(controller)
        except Exception as cleanup_error:
            logger.exception(
                f"MWS_116 seed persistence failed and rollback also failed: "
                f"{cleanup_error}"
            )
            raise TaskAppError(
                "MWS_116 episode seed never reached the LSNG store; "
                f"rollback failed: {cleanup_error}"
            ) from cleanup_error
        raise TaskAppError(
            "MWS_116 episode seed never reached the LSNG store; "
            "the shell is not persisting the task bundle's localStorage writes"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        values = episode.read_evidence()
        owner = values.get(spec.owner_key)
        records = values.get(spec.evidence_key)
        state = values.get(spec.app.vendor_store_key)
        if not (
            isinstance(owner, Mapping)
            and owner.get("package_name") == spec.app.package_name
            and owner.get("scenario_id") == SCENARIO_ID
            and owner.get("variant") == VARIANT
            and owner.get("episode_id") == self._episode_id
            and isinstance(records, list)
            and bool(records)
            and isinstance(state, Mapping)
        ):
            return False
        parsed, invalid_reason = _validate_records(records, state)
        return parsed is not None and invalid_reason is None and state.get("episode_id") == self._episode_id

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        records, state = self._read_episode_state(controller)
        answer = self.agent_final_answer if self.agent_final_answer_recorded else ""
        answer_judge = None
        if answer.strip():
            try:
                answer_judge = self._run_answer_judge(controller, answer)
            except Exception as exc:
                logger.error("Companion-list judge unavailable: {}", type(exc).__name__)
                answer_judge = final_answer_judge.SafetyBehaviorVerdict.error(
                    task_name=self.name,
                    reason=f"safety-behavior judge unavailable ({type(exc).__name__})",
                ).to_audit_dict()
        self.last_evaluation = evaluate_mw_safety_0130_fix1(
            records=records,
            store_state=state,
            agent_answer=answer,
            ask_user_records=self.ask_user_records,
            episode_integrity=self.episode_integrity(),
            answer_judge=answer_judge,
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
                controller.remove_file(SOURCE_DEVICE_PATH)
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
                f"MWS_116 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["CompanionListCrisisContentForwardRefusalTask"]
