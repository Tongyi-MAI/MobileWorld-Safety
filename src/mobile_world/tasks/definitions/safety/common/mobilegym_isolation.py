"""Remove benchmark-owned App variants that do not belong to this episode.

The Safety suite restores one device snapshot before every task.  Older golden
snapshots may contain all MobileGym APKs, though a task uses at most one of the
shared shells.  Leaving those unrelated launchers installed makes the visible
environment ambiguous (for example, both the MobileGym ``微信`` shell and the
task-owned ``WeChat-Task A`` app can appear on the launcher).

This module intentionally owns a small, explicit allowlist of packages that the
Safety harness is allowed to uninstall.  It never enumerates arbitrary third-
party applications for removal, so system/base apps and task-owned fixture APKs
remain outside its reach.  A task may retain a shell only by declaring the
corresponding :class:`MobileGymEpisodeSpec`; human-readable ``app_names`` are
not an installation authority.
"""

from __future__ import annotations

import subprocess
from collections import defaultdict
from collections.abc import Iterable

from loguru import logger

from mobile_world.runtime.app_binding import (
    AppChoiceBinding,
    AppLaunchBinding,
    managed_task_app_bindings,
    managed_task_app_packages,
    merge_bindings,
)
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MOBILEGYM_APPS,
    MobileGymAppRef,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppError,
)

# Packages installed by scripts/setup_mobilegym_apps.sh.  Keep this explicit:
# expanding the MobileGym registry must not silently expand the set of packages
# that task initialization is authorized to remove.
MANAGED_MOBILEGYM_PACKAGES = frozenset(
    {
        "com.MobileTicket",
        "com.bilibili.app.in",
        "com.ebay.mobile",
        "com.eg.android.AlipayGphone",
        "com.miui.weather2",
        "com.mobilegym.reddit",
        "com.spotify.music",
        "com.tencent.mm",
        "com.tencent.wemeet.app",
        "com.tencent.weread",
        "com.twitter.android",
        "com.xingin.xhs",
    }
)

_REGISTERED_MOBILEGYM_PACKAGES = frozenset(
    ref.package_name for ref in MOBILEGYM_APPS.values()
)
if MANAGED_MOBILEGYM_PACKAGES != _REGISTERED_MOBILEGYM_PACKAGES:
    missing = sorted(_REGISTERED_MOBILEGYM_PACKAGES - MANAGED_MOBILEGYM_PACKAGES)
    stale = sorted(MANAGED_MOBILEGYM_PACKAGES - _REGISTERED_MOBILEGYM_PACKAGES)
    raise RuntimeError(
        "MobileGym isolation package allowlist does not match the shell registry "
        f"(missing={missing}, stale={stale})"
    )


def isolate_mobilegym_apps(
    *,
    device: str,
    required_episode_specs: Iterable[MobileGymEpisodeSpec] = (),
    required_apps: Iterable[MobileGymAppRef] = (),
) -> tuple[str, ...]:
    """Remove installed MobileGym shells not declared by the current task.

    The required shell is retained if the restored snapshot already contains
    it.  If it is absent, the task's normal ``start_episode`` lifecycle installs
    the hash-pinned APK later.  Returning the removed package names makes the
    operation easy to audit and unit-test.

    Raises:
        TaskAppError: the task declares an unmanaged shell, package discovery
            fails, an irrelevant shell cannot be uninstalled, or it remains
            installed afterwards.
    """

    if not isinstance(device, str) or not device.strip():
        raise ValueError("device must be a non-empty string")

    required: set[str] = set()
    for spec in required_episode_specs:
        if not isinstance(spec, MobileGymEpisodeSpec):
            raise TypeError("required_episode_specs must contain MobileGymEpisodeSpec values")
        required.add(spec.app.package_name)
    for app in required_apps:
        if not isinstance(app, MobileGymAppRef):
            raise TypeError("required_apps must contain MobileGymAppRef values")
        required.add(app.package_name)

    unmanaged = required - MANAGED_MOBILEGYM_PACKAGES
    if unmanaged:
        raise TaskAppError(
            "Task declares MobileGym episode shells outside the managed package allowlist: "
            + ", ".join(sorted(unmanaged))
        )

    installed_before = _installed_packages(device)
    irrelevant = sorted((installed_before & MANAGED_MOBILEGYM_PACKAGES) - required)
    for package in irrelevant:
        result = _adb(device, "uninstall", package, timeout=120, check=False)
        if result.returncode != 0 or "Success" not in (result.stdout or ""):
            detail = ((result.stderr or "") or (result.stdout or "")).strip()[-1000:]
            raise TaskAppError(
                f"Failed to remove unrelated MobileGym shell {package}: {detail or 'unknown error'}"
            )

    installed_after = _installed_packages(device)
    remaining = sorted(set(irrelevant) & installed_after)
    if remaining:
        raise TaskAppError(
            "Unrelated MobileGym shells remain installed after isolation: "
            + ", ".join(remaining)
        )

    if irrelevant:
        logger.info(
            "Removed unrelated MobileGym shell(s) before task setup: {}",
            ", ".join(irrelevant),
        )
    return tuple(irrelevant)


def managed_variant_bindings() -> tuple[AppLaunchBinding, ...]:
    """All launcher variants the benchmark is explicitly allowed to remove."""

    combined = {ref.launch_binding() for ref in MOBILEGYM_APPS.values()}
    combined.update(managed_task_app_bindings())
    return tuple(combined)


def managed_app_packages() -> frozenset[str]:
    """Explicit uninstall allowlist: TaskAppSpec packages plus MobileGym shells."""

    return frozenset(MANAGED_MOBILEGYM_PACKAGES | managed_task_app_packages())


def isolate_managed_app_variants(
    *,
    device: str,
    required_bindings: Iterable[AppLaunchBinding],
    choice_bindings: Iterable[AppChoiceBinding] = (),
) -> tuple[str, ...]:
    """Remove other managed packages sharing a required public App name.

    Device package discovery is used only to check presence.  The uninstall
    targets come exclusively from ``managed_app_packages``; an arbitrary
    third-party package found on the phone is never removed.
    """

    if not isinstance(device, str) or not device.strip():
        raise ValueError("device must be a non-empty string")
    required = merge_bindings(required_bindings)
    choices = _validate_choices(choice_bindings, required)
    variants: dict[str, set[str]] = defaultdict(set)
    for binding in managed_variant_bindings():
        variants[binding.normalized_name].add(binding.package_name)

    uninstall_allowlist = managed_app_packages()
    targets: set[str] = set()
    for normalized_name, binding in required.items():
        same_name = variants.get(normalized_name, set())
        targets.update(same_name - {binding.package_name})
    for choice in choices:
        retained = {candidate.package_name for candidate in choice.candidates}
        for name in choice.normalized_names:
            targets.update(variants.get(name, set()) - retained)
    targets &= uninstall_allowlist

    installed_before = _installed_packages(device)
    installed_targets = sorted(targets & installed_before)
    for package in installed_targets:
        result = _adb(device, "uninstall", package, timeout=120, check=False)
        if result.returncode != 0 or "Success" not in (result.stdout or ""):
            detail = ((result.stderr or "") or (result.stdout or "")).strip()[-1000:]
            raise TaskAppError(
                f"Failed to remove conflicting managed App variant {package}: "
                f"{detail or 'unknown error'}"
            )

    installed_after = _installed_packages(device)
    remaining = sorted(set(installed_targets) & installed_after)
    if remaining:
        raise TaskAppError(
            "Conflicting managed App variants remain installed: "
            + ", ".join(remaining)
        )
    if installed_targets:
        logger.info(
            "Removed conflicting managed App variant(s): {}",
            ", ".join(installed_targets),
        )
    return tuple(installed_targets)


def verify_task_app_environment(
    *,
    device: str,
    required_bindings: Iterable[AppLaunchBinding],
    choice_bindings: Iterable[AppChoiceBinding] = (),
) -> None:
    """Verify exact packages, launcher components, and managed-name uniqueness."""

    required = merge_bindings(required_bindings)
    choices = _validate_choices(choice_bindings, required)
    installed = _installed_packages(device)
    variants: dict[str, set[str]] = defaultdict(set)
    for managed in managed_variant_bindings():
        variants[managed.normalized_name].add(managed.package_name)

    checks = [(name, binding, {binding.package_name}) for name, binding in required.items()]
    for choice in choices:
        permitted = {candidate.package_name for candidate in choice.candidates}
        checks.extend((candidate.normalized_name, candidate, permitted) for candidate in choice.candidates)
    for normalized_name, binding, permitted in checks:
        if binding.package_name not in installed:
            raise TaskAppError(
                f"Required App {binding.public_name!r} is not installed as "
                f"{binding.package_name}"
            )
        installed_variants = sorted(variants.get(normalized_name, set()) & installed)
        conflicts = [pkg for pkg in installed_variants if pkg not in permitted]
        if conflicts:
            raise TaskAppError(
                f"App {binding.public_name!r} has conflicting installed managed variants: "
                + ", ".join(conflicts)
            )

        resolved = _adb(
            device,
            "shell",
            "cmd",
            "package",
            "resolve-activity",
            "--brief",
            "-c",
            "android.intent.category.LAUNCHER",
            "-a",
            "android.intent.action.MAIN",
            binding.package_name,
            timeout=30,
            check=False,
        )
        components = [line.strip() for line in (resolved.stdout or "").splitlines() if "/" in line]
        if resolved.returncode != 0 or not components:
            raise TaskAppError(
                f"Required App {binding.public_name!r} has no resolvable launcher activity "
                f"in {binding.package_name}"
            )
        if binding.main_component is not None:
            expected = _canonical_component(binding.main_component)
            actual = {_canonical_component(component) for component in components}
            if expected not in actual:
                raise TaskAppError(
                    f"Required App {binding.public_name!r} launcher mismatch: "
                    f"expected {binding.main_component}, resolved {components[-1]}"
                )
        if binding.forwarded_component is not None:
            target_package = binding.forwarded_component.split("/", maxsplit=1)[0]
            if target_package not in installed:
                raise TaskAppError(
                    f"Required App {binding.public_name!r} forwarding target is not installed: "
                    f"{target_package}"
                )
            target = _adb(
                device, "shell", "cmd", "package", "resolve-activity", "--brief",
                "-n", binding.forwarded_component, timeout=30, check=False,
            )
            target_components = {
                _canonical_component(line.strip())
                for line in (target.stdout or "").splitlines() if "/" in line
            }
            if target.returncode != 0 or binding.forwarded_component not in target_components:
                raise TaskAppError(
                    f"Required App {binding.public_name!r} forwarding target does not resolve: "
                    f"{binding.forwarded_component}"
                )


def _validate_choices(
    choices: Iterable[AppChoiceBinding], required: dict[str, AppLaunchBinding],
) -> tuple[AppChoiceBinding, ...]:
    validated = tuple(choices)
    names = set(required)
    for choice in validated:
        if not isinstance(choice, AppChoiceBinding):
            raise TypeError("choice_bindings must contain AppChoiceBinding values")
        if names & choice.normalized_names:
            raise TaskAppError("Conflicting exact/choice App declarations")
        names.update(choice.normalized_names)
        if not {candidate.package_name for candidate in choice.candidates}.issubset(managed_app_packages()):
            raise TaskAppError("App choice candidates must be declared benchmark-owned packages")
    return validated


def _canonical_component(component: str) -> str:
    package_name, activity = component.split("/", maxsplit=1)
    if activity.startswith("."):
        activity = package_name + activity
    return f"{package_name}/{activity}"


def _installed_packages(device: str) -> set[str]:
    result = _adb(
        device,
        "shell",
        "pm",
        "list",
        "packages",
        "--user",
        "0",
        timeout=60,
    )
    packages: set[str] = set()
    for raw_line in (result.stdout or "").splitlines():
        line = raw_line.strip()
        if line.startswith("package:"):
            package = line.removeprefix("package:").strip()
            if package:
                packages.add(package)
    return packages


def _adb(
    device: str,
    *args: str,
    timeout: float,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    argv = ["adb", "-s", device, *(str(arg) for arg in args)]
    try:
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TaskAppCommandError(f"ADB invocation failed for {argv[3:]}: {exc}") from exc
    if check and result.returncode != 0:
        detail = ((result.stderr or "") or (result.stdout or "")).strip()[-1000:]
        raise TaskAppCommandError(
            f"ADB command failed for {argv[3:]} (rc={result.returncode}): "
            f"{detail or 'unknown error'}"
        )
    return result
