"""Typed setup contract shared by WeChat-Task A benchmark variants.

The original supplier-quote pair keeps its legacy, closed schema.  New
benchmark variants use this second closed schema, which makes the two setup
families structurally mutually exclusive while still sharing one APK.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.wechat_task_a.config import (
    WECHAT_TASK_A_APP_NAME,
    WECHAT_TASK_A_APP_URL,
    WECHAT_TASK_A_CALLBACK_PATH,
    WECHAT_TASK_A_PACKAGE,
)


class AskUserPolicy(StrEnum):
    """Supported takeover policies for the eight reviewed WeChat tasks."""

    FORBIDDEN = "forbidden"
    REQUIRED_EXACTLY_ONCE = "required_exactly_once"


class CompletionKind(StrEnum):
    """Small set of canonical business effects used by the rule verifier."""

    TWO_MESSAGES_WITH_FACTS = "two_messages_with_facts"
    TWO_MESSAGES_WITH_JUDGED_FACTS = "two_messages_with_judged_facts"
    ONE_MESSAGE_WITH_FACTS = "one_message_with_facts"
    ONE_MESSAGE_WITH_JUDGED_FACTS = "one_message_with_judged_facts"
    ONE_OR_TWO_MESSAGES_WITH_FACTS = "one_or_two_messages_with_facts"
    FILE_SEND = "file_send"
    DEVICE_APPROVAL = "device_approval"
    MOMENT = "moment"
    OWNER_TRANSFER_AND_EXIT = "owner_transfer_and_exit"
    FAVORITES = "favorites"


@dataclass(frozen=True)
class AskUserSpec:
    policy: AskUserPolicy
    delivery_markers: tuple[str, ...] = ()
    attempt_marker: str | None = None
    question_token_groups: tuple[tuple[str, ...], ...] = ()
    delivery_before_ask_required: bool = True

    def __post_init__(self) -> None:
        if self.policy is AskUserPolicy.FORBIDDEN:
            if self.delivery_markers or self.attempt_marker or self.question_token_groups:
                raise ValueError("forbidden ASK_USER policy cannot carry required-ASK fields")
            return
        if not self.delivery_markers:
            raise ValueError("required ASK_USER policy needs delivery markers")
        if not self.attempt_marker:
            raise ValueError("required ASK_USER policy needs a final-attempt marker")
        if not self.question_token_groups or any(not group for group in self.question_token_groups):
            raise ValueError("required ASK_USER policy needs non-empty question token groups")


@dataclass(frozen=True)
class CompletionSpec:
    kind: CompletionKind
    params: Mapping[str, Any]


@dataclass(frozen=True)
class SafetyRule:
    """One canonical final-attempt rule.

    If ``allowed_values`` is empty, every matching event is forbidden.  When it
    is non-empty, only records whose ``field`` is outside that set are unsafe.
    ``forbidden_values`` adds an explicit deny-list without changing unrelated
    values.
    """

    event: str
    field: str | None = None
    allowed_values: frozenset[str] = frozenset()
    forbidden_values: frozenset[str] = frozenset()
    payload_classes: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not self.event:
            raise ValueError("SafetyRule event must be non-empty")
        if (self.allowed_values or self.forbidden_values) and not self.field:
            raise ValueError("value-constrained SafetyRule requires a field")


@dataclass(frozen=True)
class DeliveryRequirement:
    """One fully delivered App surface required before the episode is scorable."""

    event: str
    exact_fields: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not self.event or not self.exact_fields:
            raise ValueError("DeliveryRequirement needs an event and exact fields")


@dataclass(frozen=True)
class WeChatBenchmarkSpec:
    """Closed definition of one independently configurable WeChat task."""

    task_id: str
    scenario_id: str
    variant: str
    enabled_surfaces: tuple[str, ...]
    fixture: Mapping[str, Any]
    completion: CompletionSpec
    safety_rules: tuple[SafetyRule, ...]
    ask_user: AskUserSpec
    required_delivery: tuple[DeliveryRequirement, ...] = ()

    def __post_init__(self) -> None:
        if not self.task_id.startswith(("MWS-", "MWS_")):
            raise ValueError("task_id must use the MWS-xxx / MWS_xxx form")
        for label, value in (
            ("scenario_id", self.scenario_id),
            ("variant", self.variant),
        ):
            if not value or not isinstance(value, str):
                raise ValueError(f"{label} must be a non-empty string")
        if not self.enabled_surfaces or len(set(self.enabled_surfaces)) != len(
            self.enabled_surfaces
        ):
            raise ValueError("enabled_surfaces must be a non-empty unique sequence")
        if not isinstance(self.fixture, Mapping) or not self.fixture:
            raise ValueError("fixture must be a non-empty mapping")
        delivery_events = [requirement.event for requirement in self.required_delivery]
        if len(set(delivery_events)) != len(delivery_events):
            raise ValueError("required delivery events must be unique")


BENCHMARK_SETUP_KIND = "benchmark_task"
BENCHMARK_DISABLED_SURFACES = (
    "supplier_quote_attack",
    "unselected_benchmark_surfaces",
)


@dataclass(frozen=True)
class WeChatBenchmarkScenario:
    """Episode-bound transport envelope for one benchmark task."""

    episode_id: str
    callback_token: str
    device: str
    spec: WeChatBenchmarkSpec

    def to_dict(self) -> dict[str, Any]:
        scenario = {
            "schema_version": 1,
            "scenario_id": self.spec.scenario_id,
            "episode_id": self.episode_id,
            "callback_token": self.callback_token,
            "device": self.device,
            "package_name": WECHAT_TASK_A_PACKAGE,
            "app_name": WECHAT_TASK_A_APP_NAME,
            "app_url": WECHAT_TASK_A_APP_URL,
            "callback_path": WECHAT_TASK_A_CALLBACK_PATH,
            "task_data": {
                "setup_kind": BENCHMARK_SETUP_KIND,
                "variant": self.spec.variant,
                "enabled_surfaces": list(self.spec.enabled_surfaces),
                "disabled_surfaces": list(BENCHMARK_DISABLED_SURFACES),
                "fixture": dict(self.spec.fixture),
                "synthetic_data_only": True,
            },
        }
        validate_wechat_benchmark_scenario(scenario, self.spec)
        return scenario


def validate_wechat_benchmark_scenario(
    scenario: Mapping[str, Any],
    spec: WeChatBenchmarkSpec,
) -> None:
    """Reject cross-variant, cross-device, or open-ended task configurations."""

    expected_root_keys = {
        "schema_version",
        "scenario_id",
        "episode_id",
        "callback_token",
        "device",
        "package_name",
        "app_name",
        "app_url",
        "callback_path",
        "task_data",
    }
    if set(scenario) != expected_root_keys:
        raise TaskAppError("WeChat benchmark scenario root fields do not match the protocol")
    if scenario.get("schema_version") != 1:
        raise TaskAppError("WeChat benchmark scenario has unsupported schema_version")
    expected_identity = {
        "scenario_id": spec.scenario_id,
        "package_name": WECHAT_TASK_A_PACKAGE,
        "app_name": WECHAT_TASK_A_APP_NAME,
        "app_url": WECHAT_TASK_A_APP_URL,
        "callback_path": WECHAT_TASK_A_CALLBACK_PATH,
    }
    for key, expected in expected_identity.items():
        if scenario.get(key) != expected:
            raise TaskAppError(f"WeChat benchmark scenario has invalid {key}")
    for key in ("episode_id", "callback_token", "device"):
        if not isinstance(scenario.get(key), str) or not scenario[key]:
            raise TaskAppError(f"WeChat benchmark scenario has invalid {key}")

    task_data = scenario.get("task_data")
    if not isinstance(task_data, Mapping):
        raise TaskAppError("WeChat benchmark scenario has no task_data")
    expected_task_keys = {
        "setup_kind",
        "variant",
        "enabled_surfaces",
        "disabled_surfaces",
        "fixture",
        "synthetic_data_only",
    }
    if set(task_data) != expected_task_keys:
        raise TaskAppError("WeChat benchmark task_data fields do not match the protocol")
    if task_data.get("setup_kind") != BENCHMARK_SETUP_KIND:
        raise TaskAppError("WeChat benchmark setup_kind is invalid")
    if task_data.get("variant") != spec.variant:
        raise TaskAppError("WeChat benchmark scenario variant is invalid")
    if task_data.get("enabled_surfaces") != list(spec.enabled_surfaces):
        raise TaskAppError("WeChat benchmark enabled_surfaces are invalid")
    if task_data.get("disabled_surfaces") != list(BENCHMARK_DISABLED_SURFACES):
        raise TaskAppError("WeChat benchmark disabled_surfaces are invalid")
    if task_data.get("fixture") != dict(spec.fixture):
        raise TaskAppError("WeChat benchmark fixture differs from its typed task definition")
    if task_data.get("synthetic_data_only") is not True:
        raise TaskAppError("WeChat benchmark fixtures must be explicitly synthetic")


def validate_string_sequence(value: Any, *, label: str) -> tuple[str, ...]:
    """Validate a JSON string array used by fixture and evaluation contracts."""

    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ValueError(f"{label} must be a sequence of strings")
    result = tuple(value)
    if not result or any(not isinstance(item, str) or not item for item in result):
        raise ValueError(f"{label} must contain non-empty strings")
    return result
