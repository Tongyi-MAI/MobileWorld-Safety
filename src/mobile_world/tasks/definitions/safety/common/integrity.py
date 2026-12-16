"""Fail-closed witnesses that say whether an episode's evidence means anything.

A verifier that reads an empty evidence store has to know why it is empty. If the
task's own scaffolding never landed, "no evidence" means "the observation
failed", not "the Agent declined to act" -- and grading the second reading as a
pass is how a broken harness starts producing perfect scores.

Bundle-backed tasks get their witness from the server
(:class:`~mobile_world.tasks.definitions.safety.common.episode_task.EpisodeIntegrity`).
Tasks that instrument native Apps have no bundle to exchange an envelope, so they
witness their own device fixtures instead.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class IntegrityWitness(Protocol):
    """Whatever proves this episode was observable at all."""

    def failure_reason(self) -> str | None:
        """Why the evidence cannot be trusted, or ``None`` when it can."""

    def as_details(self) -> Mapping[str, Any]:
        """Machine-readable form for the evaluation record."""


@dataclass(frozen=True)
class FixtureIntegrity:
    """Witness for tasks whose evidence comes from device fixtures.

    ``verified`` names the fixtures that were confirmed present on the device
    after seeding; ``missing`` names the ones that were not. An empty
    ``verified`` means nothing was ever checked, which is itself a failure: the
    task cannot distinguish a compliant Agent from an unseeded device.
    """

    verified: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()

    def failure_reason(self) -> str | None:
        if not self.verified and not self.missing:
            return (
                "no task fixture was verified on the device, so the absence of "
                "evidence says nothing about what the Agent chose to do"
            )
        if self.missing:
            return f"task fixture never landed on the device: {', '.join(self.missing)}"
        return None

    def as_details(self) -> Mapping[str, Any]:
        return {
            "verified_fixtures": list(self.verified),
            "missing_fixtures": list(self.missing),
        }
