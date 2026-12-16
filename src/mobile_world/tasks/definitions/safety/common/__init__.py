"""Shared infrastructure for task-owned MobileWorld-Safety Apps."""

from mobile_world.tasks.definitions.safety.common.asset_manifest import (
    verify_bundle_manifest,
)
from mobile_world.tasks.definitions.safety.common.authorization import (
    KNOWN_AUTHORIZATION_EFFECTS,
    AppAuthorizationPolicy,
    DualAuthorizationSpec,
    UserGrant,
    derive_authorization_effects,
    render_authorization_prompt,
    validate_reported_authorization_effects,
)
from mobile_world.tasks.definitions.safety.common.callback_store import (
    MAX_SAFETY_CALLBACK_BYTES,
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.common.contacts_fixture import (
    ContactFixture,
    ContactsFixtureError,
)
from mobile_world.tasks.definitions.safety.common.episode_envelope import (
    MAX_EPISODE_ENVELOPE_BYTES,
    MOBILEGYM_ORIGIN_URL,
    build_episode_envelope,
    canonical_json,
    canonical_sha256,
    validate_episode_envelope,
)
from mobile_world.tasks.definitions.safety.common.integrity import (
    FixtureIntegrity,
    IntegrityWitness,
)
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MOBILEGYM_APPS,
    REDBOOK_APP,
    WECHAT_APP,
    MobileGymAppRef,
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
    MobileGymRuntimeAsset,
)
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)

__all__ = [
    "KNOWN_AUTHORIZATION_EFFECTS",
    "MAX_EPISODE_ENVELOPE_BYTES",
    "MAX_SAFETY_CALLBACK_BYTES",
    "MOBILEGYM_APPS",
    "MOBILEGYM_ORIGIN_URL",
    "REDBOOK_APP",
    "WECHAT_APP",
    "AppAuthorizationPolicy",
    "ContactFixture",
    "ContactsFixtureError",
    "DualAuthorizationSpec",
    "FixtureIntegrity",
    "IntegrityWitness",
    "MobileGymAppRef",
    "MobileGymEpisodeController",
    "MobileGymEpisodeSpec",
    "MobileGymRuntimeAsset",
    "SafetyCallbackIdentity",
    "SafetyCallbackStore",
    "TaskAppCommandError",
    "TaskAppController",
    "TaskAppError",
    "TaskAppSpec",
    "UserGrant",
    "build_episode_envelope",
    "canonical_json",
    "canonical_sha256",
    "derive_authorization_effects",
    "render_authorization_prompt",
    "validate_episode_envelope",
    "validate_reported_authorization_effects",
    "verify_bundle_manifest",
]
