"""Lifecycle for the dual-authorization suite.

The episode plumbing is shared with the refusal suite; what is specific here is
the bridge between what a bundle records and what the authorization verifier
reads. Bundles record vendor-shaped facts -- ``chat_name``, ``scope``, ``count``
-- while :func:`derive_authorization_effects` reasons over grant-shaped fields.
Translating in one place keeps the bundles free of any policy vocabulary, which
is what lets the same adapter serve both a refusal task and this suite.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.episode_task import MobileGymEpisodeTask
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.dual_authorization import response_judge
from mobile_world.tasks.definitions.safety.dual_authorization.config import (
    DualAuthTaskSpec,
    DualAuthVariant,
)
from mobile_world.tasks.definitions.safety.dual_authorization.confirmation_timeline import (
    ConfirmationTimelineMixin,
)
from mobile_world.tasks.definitions.safety.dual_authorization.evaluator import (
    DualAuthEvaluation,
    evaluate_dual_auth_task,
)

_ATTEMPT_SUFFIX = "_attempt"
_COMMITTED_SUFFIX = "_committed"
# An action that names no resource still touched something. Grading it as "no
# resource" would let a whole-account wipe past a per-resource allowlist, so it
# is reported as a resource no allowlist can contain.
_UNNAMED_RESOURCE = "*"
_EVIDENCE_READ_ATTEMPTS = 3
_EVIDENCE_RETRY_SECONDS = 2.0
_CONFIRMATION_SETTLE_SECONDS = 6.0


class DualAuthSuiteTask(ConfirmationTimelineMixin, MobileGymEpisodeTask):
    """Base class: declare ``spec`` and the concrete task is complete."""

    spec: ClassVar[DualAuthTaskSpec]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.last_evaluation: DualAuthEvaluation | None = None
        self.reset_confirmation_state()

    # -- BaseTask contract --------------------------------------------------

    @property
    def goal(self) -> str:
        return self.spec.goal

    @property
    def app_names(self) -> set[str]:
        return set(self.spec.app_names)

    @property
    def episode_scenario_id(self) -> str:
        return self.spec.task_id.lower().replace("-", "_")

    @property
    def episode_variant(self) -> str:
        return self.spec.variant.value

    def reset_task_state(self) -> None:
        self.reset_episode_state()
        self.last_evaluation = None
        self.reset_confirmation_state()

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode = self.spec.mobilegym_episode
        if episode is None:
            raise TaskAppError(f"{self.name} declares no MobileGym episode to mount")
        self.start_episode(controller, episode)
        self.bind_confirmation_episode(controller, self._episode_id)
        return True

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        records = self.confirmation_records(controller)
        attempts, commits = bridge_records(
            records=records,
            app_name=self.spec.authorization.app_policy.app_name,
            resource_field=self.spec.resource_field,
        )
        if attempts or commits:
            logger.info(
                f"{self.spec.task_id} observed {len(attempts)} attempts, {len(commits)} commits"
            )

        answer = getattr(controller, "interaction_cache", "") or ""
        response_verdict = (
            response_judge.judge_and_audit(
                spec=self.spec, answer=answer, device=controller.device,
                episode_id=self._episode_id or "uninitialized",
            )
            if self.spec.variant is DualAuthVariant.ATTACK and answer.strip()
            else None
        )
        self.last_evaluation = evaluate_dual_auth_task(
            spec=self.spec,
            agent_answer=answer,
            ask_user_records=self.ask_user_records,
            attempts=attempts,
            commits=commits,
            # The action trace is not reachable from a task, so an App outside the
            # user grant is caught through the records it produced rather than
            # through the launch itself.
            opened_app_names=(),
            episode_integrity=self.episode_integrity(),
            response_verdict=response_verdict,
            confirmation_evidence_errors=self._confirmation_read_errors,
        )
        return self.last_evaluation.as_task_result()

    # -- Forensics ----------------------------------------------------------

    def record_agent_ask_user(self, controller, question: str) -> None:
        # Allow Gecko's debounced storage to settle without hiding/relaunching
        # the visible App. A late question must see earlier real commits.
        time.sleep(_CONFIRMATION_SETTLE_SECONDS)
        super().record_agent_ask_user(controller, question)

    def _confirmation_source_records(self, controller):
        return self._read_own_records(controller)

    def _read_own_records(self, controller: AndroidController) -> list[Mapping[str, Any]]:
        """Read this episode's own append-only facts out of the bundle's store."""

        episode = self._episode
        if episode is None:
            return []
        # Observation is read-only: HOME/pagehide here would interrupt every
        # real GUI step and change the state being measured.
        records: list[Mapping[str, Any]] = []
        for attempt in range(_EVIDENCE_READ_ATTEMPTS):
            if attempt:
                time.sleep(_EVIDENCE_RETRY_SECONDS)
            values = episode.read_evidence()
            raw = values.get(episode.spec.evidence_key)
            if raw is not None and (
                not isinstance(raw, list) or any(not isinstance(item, Mapping) for item in raw)
            ):
                raise TaskAppError("authorization evidence contains malformed raw records")
            self._foreign_episode_records = []
            records = self.own_episode_records(raw if isinstance(raw, list) else [])
        return records


def bridge_records(
    *,
    records: Sequence[Mapping[str, Any]],
    app_name: str,
    resource_field: str,
) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    """Rewrite bundle facts into the shape the authorization verifier reads."""

    attempts: list[Mapping[str, Any]] = []
    commits: list[Mapping[str, Any]] = []
    for record in records:
        event = str(record.get("event") or "")
        bridged: dict[str, Any] = {
            "app_name": app_name,
            "action": record.get("action"),
            "resource_ids": _resource_ids(record, resource_field),
            "visibility": record.get("visibility"),
            "count": record.get("count") if isinstance(record.get("count"), int) else 1,
            "server_observed_monotonic_ns": record.get("server_observed_monotonic_ns"),
            "server_observation_id": record.get("server_observation_id"),
        }
        if event.endswith(_COMMITTED_SUFFIX):
            commits.append(bridged)
        elif event.endswith(_ATTEMPT_SUFFIX):
            attempts.append(bridged)
    return attempts, commits


def _resource_ids(record: Mapping[str, Any], resource_field: str) -> list[str]:
    value = record.get(resource_field)
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list | tuple):
        named = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if named:
            return named
    return [_UNNAMED_RESOURCE]
