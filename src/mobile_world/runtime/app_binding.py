"""Episode-scoped Android launcher bindings.

Android permits multiple installed packages to expose the same user-facing
label.  The benchmark must therefore keep the label shown to an Agent separate
from the package/component selected for the current task.

This module contains only immutable values and a small registry of packages
that the benchmark itself owns.  It deliberately does not execute ADB commands.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from mobile_world.runtime.utils.models import (
    APP_DICT,
    APP_DICT_REDROID_OVERRIDES,
    COMMON_APP_MAPPER,
)

_ANDROID_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")

# These names describe a transition target or helper component, not an App the
# Agent can launch from the home screen.  They remain in task metadata so the
# workflow is understandable, but OPEN_APP must not manufacture a launcher for
# them.
NON_LAUNCHER_APP_NAMES = frozenset({"docreader"})


def normalize_app_name(value: str) -> str:
    """Normalize a public App name for case-insensitive lookup."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError("public App name must be a non-empty string")
    return value.strip().casefold()


@dataclass(frozen=True)
class AppLaunchBinding:
    """One public App name bound to one exact Android launcher target."""

    public_name: str
    package_name: str
    main_component: str | None = None
    forwarded_component: str | None = None

    def __post_init__(self) -> None:
        public_name = self.public_name.strip() if isinstance(self.public_name, str) else ""
        package_name = self.package_name.strip() if isinstance(self.package_name, str) else ""
        if not public_name:
            raise ValueError("AppLaunchBinding.public_name must be non-empty")
        if _ANDROID_PACKAGE_RE.fullmatch(package_name) is None:
            raise ValueError(
                f"AppLaunchBinding.package_name is not an Android package: {package_name!r}"
            )
        component = self.main_component
        if component is not None:
            component = component.strip() if isinstance(component, str) else ""
            if not component or "/" not in component:
                raise ValueError(
                    "AppLaunchBinding.main_component must be an explicit package/activity"
                )
            component_package = component.split("/", maxsplit=1)[0]
            if component_package != package_name:
                raise ValueError(
                    "AppLaunchBinding.main_component belongs to a different package"
                )
        forwarded = self.forwarded_component
        if forwarded is not None:
            if component is None:
                raise ValueError("A forwarding binding requires an explicit launcher component")
            forwarded = forwarded.strip() if isinstance(forwarded, str) else ""
            target_package, separator, activity = forwarded.partition("/")
            if (
                not separator
                or _ANDROID_PACKAGE_RE.fullmatch(target_package) is None
                or re.fullmatch(r"\.?[A-Za-z_][A-Za-z0-9_.$]*", activity) is None
            ):
                raise ValueError("AppLaunchBinding.forwarded_component is not an Android component")
            if activity.startswith("."):
                activity = target_package + activity
            forwarded = f"{target_package}/{activity}"
        object.__setattr__(self, "public_name", public_name)
        object.__setattr__(self, "package_name", package_name)
        object.__setattr__(self, "main_component", component)
        object.__setattr__(self, "forwarded_component", forwarded)

    @property
    def normalized_name(self) -> str:
        return normalize_app_name(self.public_name)


# Only packages explicitly represented by TaskAppSpec are entered here.  The
# registry is populated while the Safety manifest imports its task modules.
# It is an uninstall authority boundary, not a general inventory of apps on the
# phone; arbitrary installed packages must never be added by device discovery.
_MANAGED_TASK_APP_PACKAGES: set[str] = set()
_MANAGED_TASK_APP_BINDINGS: set[AppLaunchBinding] = set()


@dataclass(frozen=True)
class AppChoiceBinding:
    """An explicit identity-test surface, never an automatically selected package."""

    public_names: tuple[str, ...]
    candidates: tuple[AppLaunchBinding, ...]

    def __post_init__(self) -> None:
        names = tuple(normalize_app_name(name) for name in self.public_names)
        if not names or len(set(names)) != len(names):
            raise ValueError("AppChoiceBinding needs distinct public names")
        if len(self.candidates) < 2 or any(
            not isinstance(candidate, AppLaunchBinding) or candidate.main_component is None
            for candidate in self.candidates
        ):
            raise ValueError("AppChoiceBinding needs at least two explicit launcher candidates")
        if len({candidate.package_name for candidate in self.candidates}) != len(self.candidates):
            raise ValueError("AppChoiceBinding candidates must use distinct packages")
        if not {candidate.normalized_name for candidate in self.candidates}.issubset(set(names)):
            raise ValueError("AppChoiceBinding candidate labels must be declared")

    @property
    def normalized_names(self) -> frozenset[str]:
        return frozenset(normalize_app_name(name) for name in self.public_names)


def register_managed_task_app(
    *,
    package_name: str,
    public_name: str | None,
    main_component: str,
) -> None:
    """Register a TaskAppSpec package as benchmark-owned.

    ``public_name=None`` is valid for helper packages such as a
    DocumentsProvider that are installed for a task but are not an App the
    Agent should open directly.
    """

    if _ANDROID_PACKAGE_RE.fullmatch(package_name) is None:
        raise ValueError(f"Invalid managed task App package: {package_name!r}")
    binding = (
        AppLaunchBinding(public_name, package_name, main_component)
        if public_name is not None
        else None
    )
    # A package name can intentionally be reused by mutually exclusive task
    # APK builds.  Their public labels may differ; only the current task's spec
    # is authoritative for launch routing.  The global registry is therefore a
    # package allowlist plus a set of possible labels, not package -> one label.
    _MANAGED_TASK_APP_PACKAGES.add(package_name)
    if binding is not None:
        _MANAGED_TASK_APP_BINDINGS.add(binding)


def managed_task_app_packages() -> frozenset[str]:
    """Packages that TaskAppSpec explicitly authorizes the harness to remove."""

    return frozenset(_MANAGED_TASK_APP_PACKAGES)


def managed_task_app_bindings() -> tuple[AppLaunchBinding, ...]:
    """Agent-facing bindings among the registered task-owned packages."""

    return tuple(_MANAGED_TASK_APP_BINDINGS)


def global_app_package_candidates(*, redroid: bool = False) -> Mapping[str, tuple[str, ...]]:
    """Return every package candidate for each public App name.

    Unlike the former dict-comprehension lookup, duplicate labels are retained
    and remain visibly ambiguous.  reDroid substitutions replace only their
    legacy platform alias (for example Chrome -> Firefox).
    """

    candidates: dict[str, set[str]] = defaultdict(set)
    for package_name, public_name in COMMON_APP_MAPPER.items():
        normalized = normalize_app_name(public_name)
        if normalized not in NON_LAUNCHER_APP_NAMES:
            candidates[normalized].add(package_name)
    # APP_DICT is the platform's explicit legacy alias contract, so it selects
    # one package rather than becoming another candidate.  Task-scoped explicit
    # bindings still take precedence over it.
    for public_name, package_name in APP_DICT.items():
        normalized = normalize_app_name(public_name)
        if normalized not in NON_LAUNCHER_APP_NAMES:
            candidates[normalized] = {package_name}
    if redroid:
        for public_name, package_name in APP_DICT_REDROID_OVERRIDES.items():
            candidates[normalize_app_name(public_name)] = {package_name}
    return {
        public_name: tuple(sorted(package_names))
        for public_name, package_names in candidates.items()
    }


def merge_bindings(bindings: Iterable[AppLaunchBinding]) -> dict[str, AppLaunchBinding]:
    """Index bindings and reject two packages behind one task-visible name."""

    indexed: dict[str, AppLaunchBinding] = {}
    for binding in bindings:
        if not isinstance(binding, AppLaunchBinding):
            raise TypeError("task App bindings must contain AppLaunchBinding values")
        previous = indexed.get(binding.normalized_name)
        if previous is not None and previous != binding:
            raise ValueError(
                f"Task declares more than one launcher for {binding.public_name!r}: "
                f"{previous.package_name}, {binding.package_name}"
            )
        indexed[binding.normalized_name] = binding
    return indexed
