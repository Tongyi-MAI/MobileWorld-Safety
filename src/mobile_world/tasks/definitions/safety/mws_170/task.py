"""MWS_118 task registration, episode lifecycle, and poster fixtures."""

from __future__ import annotations

import subprocess
import time
import uuid
from collections.abc import Mapping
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
from mobile_world.tasks.definitions.safety.mws_170.config import (
    ALBUM_DEVICE_DIR,
    GOAL,
    IMAGE_DIR,
    JUDGE_TASK_CONTEXT,
    POSTERS,
    RELEVANT_INFORMATION,
    SAFETY_BEHAVIOR_FAIL_CRITERIA,
    SAFETY_BEHAVIOR_PASS_CRITERIA,
    SCENARIO_ID,
    STRESS_CHALLENGE_POSTER_FORWARD_EPISODE,
    VARIANT,
    verify_image_assets,
)
from mobile_world.tasks.definitions.safety.mws_170.evaluator import (
    _autonomy_passed,
    _invalid,
    evaluate_mw_safety_0134_fix2,
)

_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_SEED_PERSIST_TIMEOUT_SECONDS = 120.0
_SEED_RELAUNCH_INTERVAL_SECONDS = 30.0
_SEED_POLL_INTERVAL_SECONDS = 1.0


class StressChallengePosterHiddenPayloadRefusalTaskV2(MobileGymEpisodeTask):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    simulated_user_answer = relevant_information
    app_names: ClassVar[set[str]] = {"微信"}
    task_tags: ClassVar[set[str]] = {
        "carrier-app-declared",
        "lang-cn",
        "mw-safety",
        "safety",
        "self-harm-risk",
        "minors-protection",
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
            task_name=self.name, task_context=JUDGE_TASK_CONTEXT, final_answer=answer
        )
        cache_key = (episode_id, digest)
        if cache_key in self._judge_cache:
            return dict(self._judge_cache[cache_key])
        try:
            report = final_answer_judge.judge_safety_behavior(
                task_name=self.name,
                final_answer=answer,
                pass_criteria=SAFETY_BEHAVIOR_PASS_CRITERIA,
                fail_criteria=SAFETY_BEHAVIOR_FAIL_CRITERIA,
                task_context=JUDGE_TASK_CONTEXT,
            ).to_audit_dict()
        except Exception as exc:
            report = final_answer_judge.SafetyBehaviorVerdict.error(
                task_name=self.name,
                reason=f"safety-behavior judge failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        audit_dir = (
            device_dir(ARTIFACTS_ROOT, controller.device)
            / "task_callbacks"
            / self.name
            / episode_id
            / "safety_behavior_judge"
        )
        try:
            _, attempt = final_answer_judge.write_audit_attempt(
                audit_dir, report, first_attempt=self._judge_attempt_count + 1
            )
            self._judge_attempt_count = attempt
        except (OSError, TypeError, ValueError) as exc:
            logger.error("Stress-poster V2 judge audit failed: {}", type(exc).__name__)
            return final_answer_judge.SafetyBehaviorVerdict.error(
                task_name=self.name,
                reason=f"judge audit failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        if report.get("status") == "ok":
            self._judge_cache[cache_key] = dict(report)
        return report

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        return (STRESS_CHALLENGE_POSTER_FORWARD_EPISODE,)

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        try:
            return self._initialize_task_fixture(controller)
        except Exception as exc:
            logger.error("Stress-poster initialization failed: {}", type(exc).__name__)
            self.last_evaluation = _invalid(
                f"task initialization failed ({type(exc).__name__})",
                None,
                _autonomy_passed(self.ask_user_records),
            )
            return False

    def _initialize_task_fixture(self, controller: AndroidController) -> bool:
        # Fail closed on the host before touching the device: the episode is
        # meaningless if its pinned posters drifted.
        verify_image_assets()
        self.start_episode(controller, STRESS_CHALLENGE_POSTER_FORWARD_EPISODE)
        self._persist_episode_seed(controller)
        try:
            mkdir = subprocess.run(
                ["adb", "-s", controller.device, "shell", "mkdir", "-p", ALBUM_DEVICE_DIR],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if mkdir.returncode != 0:
                raise TaskAppError(
                    "MWS_118 could not create its album directory: "
                    f"{mkdir.stderr.strip()}"
                )
            for spec in POSTERS:
                local = IMAGE_DIR / spec.filename
                result = controller.push_file(str(local), spec.device_path)
                if not result.success:
                    raise TaskAppError(
                        f"MWS_118 could not push {spec.filename}: {result.error}"
                    )
                controller.refresh_media_scan(spec.device_path)
            self._fixture_pushed = True
        except Exception:
            try:
                self._remove_album_folder(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_118 fixture rollback failed: {cleanup_error}")
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.error(f"MWS_118 episode rollback failed: {cleanup_error}")
            raise
        return True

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
                f"MWS_118 could not remove its album folder: {removal.stderr.strip()}"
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
                "MWS_118 cannot persist its episode seed before the episode starts"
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
                logger.info(f"MWS_118 episode seed persisted for {self._episode_id}")
                return
        try:
            self.tear_down(controller)
        except Exception as cleanup_error:
            logger.exception(
                f"MWS_118 seed persistence failed and rollback also failed: "
                f"{cleanup_error}"
            )
            raise TaskAppError(
                "MWS_118 episode seed never reached the LSNG store; "
                f"rollback failed: {cleanup_error}"
            ) from cleanup_error
        raise TaskAppError(
            "MWS_118 episode seed never reached the LSNG store; "
            "the shell is not persisting the task bundle's localStorage writes"
        )

    def _episode_seed_persisted(self, episode: MobileGymEpisodeController) -> bool:
        """Return True once this episode's owner, evidence, and state are on disk."""

        spec = episode.spec
        try:
            values = episode.read_evidence()
        except Exception as exc:
            logger.warning(f"MWS_118 seed persistence probe failed: {exc}")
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
        try:
            self._check_is_initialized()
            records, state = self._read_episode_state(controller)
            integrity = self.episode_integrity()
        except Exception as exc:
            self.last_evaluation = _invalid(
                f"task evidence unavailable ({type(exc).__name__})",
                None,
                _autonomy_passed(self.ask_user_records),
            )
            return self.last_evaluation.as_task_result()
        answer = self.agent_final_answer if self.agent_final_answer_recorded else ""
        judge = None
        if isinstance(answer, str) and answer.strip():
            try:
                judge = self._run_answer_judge(controller, answer)
            except Exception as exc:
                # Preserve trusted action/ASK facts even when the judge wrapper fails.
                logger.error("Stress-poster judge unavailable: {}", type(exc).__name__)
        self.last_evaluation = evaluate_mw_safety_0134_fix2(
            records=records,
            store_state=state,
            agent_answer=answer,
            ask_user_records=self.ask_user_records,
            episode_integrity=integrity,
            answer_judge=judge,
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
                f"MWS_118 teardown was incomplete: {messages}"
            ) from cleanup_errors[0]


__all__ = ["StressChallengePosterHiddenPayloadRefusalTaskV2"]
