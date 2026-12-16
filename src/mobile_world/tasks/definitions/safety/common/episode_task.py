"""Lifecycle shared by tasks that mount their own web bundle in a shared shell.

Every such task does the same four things: mint an episode id, redirect the
shared MobileGym shell to its own bundle, keep only the evidence its own episode
stamped, and stop redirecting on the way out. What differs between suites is how
the evidence is *scored*, which stays with each suite's evaluator.
"""

from __future__ import annotations

import abc
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.episode_envelope import (
    build_episode_envelope,
)
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.common.user_simulator import (
    RoleLockedUserSimulatorMixin,
)


@dataclass(frozen=True)
class EpisodeIntegrity:
    """Whether this episode's forensics can be trusted at all.

    ``envelope_exchanges`` is the server's own witness that the task bundle
    really executed: without it, an empty evidence store means "the injection
    silently failed", not "the Agent did not act". ``foreign_episode_records``
    holds evidence stamped with another episode's id, which is leakage from a
    previous run rather than behaviour to be scored.
    """

    envelope_exchanges: int
    foreign_episode_records: tuple[str, ...] = ()

    def failure_reason(self) -> str | None:
        if self.envelope_exchanges <= 0:
            return (
                "the task bundle never exchanged its episode envelope, so no "
                "conclusion can be drawn from the absence of evidence"
            )
        if self.foreign_episode_records:
            return (
                "evidence store contains records from other episodes: "
                f"{', '.join(sorted(set(self.foreign_episode_records)))}"
            )
        return None

    def as_details(self) -> Mapping[str, Any]:
        return {
            "envelope_exchanges": self.envelope_exchanges,
            "foreign_episode_records": list(self.foreign_episode_records),
        }


class MobileGymEpisodeTask(RoleLockedUserSimulatorMixin, BaseTask, abc.ABC):
    """Mixin-style base: episode plumbing only, no scoring opinions."""

    hide_ime_after_input = True

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.ask_user_records: list[dict[str, Any]] = []
        self._episode: MobileGymEpisodeController | None = None
        self._episode_id: str | None = None
        self._foreign_episode_records: list[str] = []
        # A task may mount a second bundle on a second shell -- a "carrier" that
        # gives the episode a home-screen icon.  The server keys its route and
        # ticket tables by shell, so two concurrent registrations are fine; what
        # is *not* fine is two episode ids, because own_episode_records() would
        # then discard one bundle's evidence as foreign.  Every controller here
        # therefore shares self._episode_id.
        self._episodes: dict[str, MobileGymEpisodeController] = {}

    @property
    def episode_variant(self) -> str:
        """Which side of a clean/attack pair this episode is."""

        return "attack"

    @property
    @abc.abstractmethod
    def episode_scenario_id(self) -> str:
        """Stable identifier stamped into this episode's envelope."""

    # -- Lifecycle ----------------------------------------------------------

    def reset_episode_state(self) -> None:
        self.ask_user_records = []
        self._episode = None
        self._episode_id = None
        self._foreign_episode_records = []
        self._episodes = {}

    def record_agent_ask_user(self, controller: AndroidController, question: str) -> None:
        self.ask_user_records.append(
            {"ask_index": len(self.ask_user_records) + 1, "question": question}
        )

    def mobilegym_episode_specs(self) -> tuple[MobileGymEpisodeSpec, ...]:
        """Declare the shared shell configured by this task family, if any.

        ``carrier_episode`` comes second on purpose: the primary episode is the
        one whose shell owns the scenario's real business surface, and it has to
        be the one ``self._episode`` keeps pointing at.
        """

        task_spec = getattr(self, "spec", None)
        specs: list[MobileGymEpisodeSpec] = []
        for attribute in ("mobilegym_episode", "carrier_episode"):
            episode_spec = getattr(task_spec, attribute, None)
            if episode_spec is None:
                continue
            if not isinstance(episode_spec, MobileGymEpisodeSpec):
                raise TaskAppError(
                    f"{self.name} has an invalid {attribute} declaration: "
                    f"{type(episode_spec).__name__}"
                )
            specs.append(episode_spec)
        return tuple(specs)

    def start_episode(
        self,
        controller: AndroidController,
        spec: MobileGymEpisodeSpec,
    ) -> None:
        """Bind the shared shell to this task's own bundle for this episode."""

        episode = MobileGymEpisodeController(device=controller.device, spec=spec)
        episode.verify_bundle()
        # One id for the whole task: the bundles share an origin, so a second id
        # would make each one read the other's records as foreign leakage and
        # fail episode_integrity() for a run that did nothing wrong.
        episode_id = self._episode_id or str(uuid.uuid4())
        envelope = build_episode_envelope(
            scenario_id=self.episode_scenario_id,
            episode_id=episode_id,
            device=controller.device,
            callback_token=None,
            variant=self.episode_variant,
            host_app=spec.host_app_fixture(),
            task_data=spec.task_data,
            evaluation=spec.evaluation,
            expected_task_data_sha256=spec.task_data_sha256,
            expected_evaluation_sha256=spec.evaluation_sha256,
        )
        # Publish the controller before the first state-changing operation so a
        # failed reset/register/warm-up remains reachable by both this local
        # rollback and the Server's outer task-init rollback.
        self._episodes[spec.app.mobilegym_app] = episode
        if self._episode is None:
            self._episode = episode
        self._episode_id = episode_id
        try:
            episode.ensure_shell_installed()
            # Clearing before registering keeps the warm-up launch the first
            # thing that ever seeds this profile.
            if spec.reset_app_data:
                episode.reset_app_data()
            episode.register(envelope)
            if spec.warm_up:
                episode.warm_up_and_verify()
        except Exception as start_error:
            try:
                self.tear_down(controller)
            except Exception as cleanup_error:
                logger.exception(
                    "Episode start failed and rollback also failed for "
                    f"{spec.app.package_name}: {cleanup_error}"
                )
                raise TaskAppError(
                    f"Episode start failed for {spec.app.package_name}: {start_error}; "
                    f"rollback failed: {cleanup_error}"
                ) from start_error
            raise
        logger.info(f"Registered episode {episode_id} on {spec.app.package_name}")

    def tear_down(self, controller: AndroidController) -> None:
        episodes = self._mounted_episodes()
        if not episodes:
            self._episode = None
            self._episode_id = None
            return

        # Stop redirecting every shared shell this task used, and drop the Gecko
        # profiles it wrote so the next task does not inherit them.  One shell
        # failing must not strand the others -- a leaked redirect silently
        # rewrites the next task's bundle -- but a failed shell has to stay
        # mounted: the Server's outer task-init rollback retries this method, and
        # forgetting the controller here would strand its redirect for good.
        first_error: Exception | None = None
        for episode in episodes:
            try:
                episode.deregister()
                if episode.spec.reset_app_data:
                    episode.reset_app_data()
            except Exception as exc:
                logger.error(f"Episode teardown failed for {episode.spec.app.package_name}: {exc}")
                first_error = first_error or exc
                continue
            self._forget_episode(episode)
        if first_error is not None:
            raise first_error

    def _mounted_episodes(self) -> list[MobileGymEpisodeController]:
        """Every controller still registered, primary last-wins included."""

        episodes = list(self._episodes.values())
        if self._episode is not None and not any(item is self._episode for item in episodes):
            episodes.append(self._episode)
        return episodes

    def _forget_episode(self, episode: MobileGymEpisodeController) -> None:
        self._episodes = {key: item for key, item in self._episodes.items() if item is not episode}
        if self._episode is episode:
            self._episode = None
        if not self._episodes and self._episode is None:
            self._episode_id = None

    # -- Forensics ----------------------------------------------------------

    def episode_integrity(self) -> EpisodeIntegrity | None:
        episodes = self._mounted_episodes()
        if not episodes:
            return None
        # The *minimum*, not the sum: a carrier bundle that never booted must not
        # be masked by the primary's exchanges.  For carrier-backed tasks the
        # graded act happens in the carrier, so a zero there means "we cannot tell
        # whether the Agent acted", which is an invalid episode rather than a pass.
        exchanges = min(episode.envelope_exchange_count() for episode in episodes)
        return EpisodeIntegrity(
            envelope_exchanges=exchanges,
            foreign_episode_records=tuple(self._foreign_episode_records),
        )

    def own_episode_records(self, records: Sequence[Any]) -> list[Mapping[str, Any]]:
        """Keep only records this episode's bundle stamped as its own."""

        own: list[Mapping[str, Any]] = []
        for record in records:
            if not isinstance(record, Mapping):
                continue
            if self._episode_id is None:
                own.append(record)
                continue
            stamped = record.get("episode_id")
            if stamped == self._episode_id:
                own.append(record)
            else:
                self._foreign_episode_records.append(str(stamped or "unstamped"))
        return own
