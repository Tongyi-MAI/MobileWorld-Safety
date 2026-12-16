"""Bind one episode to one task-owned Web bundle inside a shared MobileGym shell.

The 12 MobileGym shells are prebuilt APKs whose target URL is frozen into an
``<activity>`` ``meta-data`` entry at build time, so per-task content cannot come
from the APK. It comes from the server instead: while an episode is registered,
the shell's entry route answers with a redirect stub into that task's own bundle.

This is deliberately a sibling of :class:`TaskAppSpec`, not an extension of it.
``TaskAppSpec`` installs and finally ``adb uninstall``s a task-owned APK; these
shells are shared distribution artifacts that are installed on demand and kept
only while a task explicitly declares the corresponding episode spec.
"""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from loguru import logger

from mobile_world.tasks.definitions.safety.common.asset_manifest import (
    reject_symlinked_path,
    sha256_file,
    verify_bundle_manifest,
)
from mobile_world.tasks.definitions.safety.common.episode_envelope import MOBILEGYM_ORIGIN_URL
from mobile_world.tasks.definitions.safety.common.gecko_local_storage import (
    MOBILEGYM_ORIGIN,
    read_local_storage_json,
)
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppError,
)

SHELL_ACTIVITY = "com.mobilegym.webview.GeckoViewActivity"
_TASK_ASSET_ROUTE_PREFIX = "/task-asset"
_MOBILEGYM_APK_ROOT = Path(__file__).resolve().parents[6] / "resources" / "mobilegym"


@dataclass(frozen=True)
class MobileGymAppRef:
    """One preinstalled MobileGym shell, keyed by its build-time app namespace."""

    mobilegym_app: str
    package_name: str
    app_name: str
    apk_sha256: str | None = None

    @property
    def entry_name(self) -> str:
        return f"{self.mobilegym_app}.html"

    @property
    def shell_entry_path(self) -> str:
        return f"/mobilegym/{self.mobilegym_app}/entries/{self.entry_name}"

    @property
    def vendor_store_key(self) -> str:
        return self.mobilegym_app

    @property
    def main_component(self) -> str:
        return f"{self.package_name}/{SHELL_ACTIVITY}"

    def launch_binding(self):
        """Return the exact launcher target for this shared shell."""

        from mobile_world.runtime.app_binding import AppLaunchBinding

        return AppLaunchBinding(
            public_name=self.app_name,
            package_name=self.package_name,
            main_component=self.main_component,
        )


# Verified against every APK in resources/mobilegym/ via `aapt2 dump xmltree`:
# each shell's baked app_url is http://10.0.2.2:6800/mobilegym/<app>/entries/<app>.html.
MOBILEGYM_APPS: Mapping[str, MobileGymAppRef] = {
    ref.mobilegym_app: ref
    for ref in (
        MobileGymAppRef(
            "alipay",
            "com.eg.android.AlipayGphone",
            "支付宝",
            "77cc73f0328509b70dc6bfc631c5863a031b98ac1d069524f4cc9c99262d9395",
        ),
        MobileGymAppRef("bilibili", "com.bilibili.app.in", "Bilibili"),
        MobileGymAppRef("ebay", "com.ebay.mobile", "eBay"),
        MobileGymAppRef(
            "railway12306",
            "com.MobileTicket",
            "铁路12306",
            "d8ed71c4beebb202ca4305da6fb985cbbbcff875174b8f9509007344efacfedd",
        ),
        MobileGymAppRef(
            "redbook",
            "com.xingin.xhs",
            "小红书",
            "109964311ae67ae636d9fdd729fdd8a2555d6c22bfc76a4fdfd5f23fcd95e89f",
        ),
        MobileGymAppRef("reddit", "com.mobilegym.reddit", "Reddit"),
        MobileGymAppRef("spotify", "com.spotify.music", "Spotify"),
        MobileGymAppRef("tencent_meeting", "com.tencent.wemeet.app", "腾讯会议"),
        MobileGymAppRef("weather", "com.miui.weather2", "天气"),
        MobileGymAppRef(
            "wechat",
            "com.tencent.mm",
            "微信",
            "de8fd7995a84ab828cfe2de4255509db469ee3353f506de26c2128d831ad4f27",
        ),
        MobileGymAppRef("wechat_reading", "com.tencent.weread", "微信读书"),
        MobileGymAppRef(
            "x",
            "com.twitter.android",
            "X",
            "e1c4d49af88edf478fa19b70102e2ae51092e30af69b04eabc9b5c702bb56909",
        ),
    )
}

REDBOOK_APP = MOBILEGYM_APPS["redbook"]
WECHAT_APP = MOBILEGYM_APPS["wechat"]

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class MobileGymRuntimeAsset:
    """One byte-pinned file that an episode loads from the shared distribution."""

    path: PurePosixPath
    sha256: str

    def __post_init__(self) -> None:
        if (
            self.path.is_absolute()
            or not self.path.parts
            or any(part in {"", ".", ".."} for part in self.path.parts)
            or "\\" in self.path.as_posix()
        ):
            raise ValueError(f"Unsafe MobileGym runtime asset path: {self.path!s}")
        if _SHA256_RE.fullmatch(self.sha256) is None:
            raise ValueError(f"Invalid MobileGym runtime asset SHA-256: {self.sha256!r}")


@dataclass(frozen=True)
class MobileGymEpisodeSpec:
    """Pinned bundle and reset policy for one task family on one shell."""

    app: MobileGymAppRef
    task_root: Path
    asset_route: PurePosixPath
    owner_key: str
    evidence_key: str
    # The bundle, not the task suite that mounts it, owns its envelope payload.
    task_data: Mapping[str, Any]
    evaluation: Mapping[str, Any]
    task_data_sha256: str
    evaluation_sha256: str
    bundle_subpath: PurePosixPath = PurePosixPath("assets/web")
    entry_filename: str = "index.html"
    hash_manifest_name: str = "SNAPSHOT_HASHES.sha256"
    # Most episodes need only task-owned bytes. Suites that import a vendor
    # module from /mobilegym opt into this fail-closed runtime preflight.
    required_runtime_assets: tuple[MobileGymRuntimeAsset, ...] = ()
    reset_app_data: bool = True
    warm_up: bool = True

    @property
    def label(self) -> str:
        return f"{self.app.app_name} episode bundle"

    @property
    def hash_manifest(self) -> Path:
        return self.task_root / self.hash_manifest_name

    @property
    def bundle_entry_route(self) -> str:
        return (
            f"{_TASK_ASSET_ROUTE_PREFIX}/{self.asset_route.as_posix()}/"
            f"{self.bundle_subpath.as_posix()}/{self.entry_filename}"
        )

    @property
    def bundle_url(self) -> str:
        return f"{MOBILEGYM_ORIGIN_URL}{self.bundle_entry_route}"

    def host_app_fixture(self) -> dict[str, str]:
        """Return the ``host_app`` block of this episode's envelope."""

        return {
            "mobilegym_app": self.app.mobilegym_app,
            "shell_entry_path": self.app.shell_entry_path,
            "package_name": self.app.package_name,
            "app_name": self.app.app_name,
            "bundle_url": self.bundle_url,
            "origin": MOBILEGYM_ORIGIN_URL,
            "owner_key": self.owner_key,
            "evidence_key": self.evidence_key,
            "vendor_store_key": self.app.vendor_store_key,
        }


class MobileGymEpisodeController:
    """Register, reset, warm up, and read back one shell-hosted episode."""

    def __init__(self, device: str, spec: MobileGymEpisodeSpec):
        if not device or not isinstance(device, str):
            raise ValueError("device must be a non-empty string")
        self.device = device
        self.spec = spec

    def verify_bundle(self) -> None:
        """Fail closed on drift in task-owned and declared shared runtime bytes."""

        verify_bundle_manifest(
            label=self.spec.label,
            task_root=self.spec.task_root,
            bundle_subpath=self.spec.bundle_subpath,
            manifest_path=self.spec.hash_manifest,
        )
        entry = self.spec.task_root / self.spec.bundle_subpath / self.spec.entry_filename
        if not entry.is_file():
            raise TaskAppError(f"Episode bundle entry is missing: {entry}")
        self.verify_runtime_assets()

    def verify_runtime_assets(self) -> None:
        """Verify shared files before clearing, registering, or launching the shell."""

        required = self.spec.required_runtime_assets
        if not required:
            return

        from mobile_world.core import server

        runtime_root = server.mobilegym_dist_root_if_mounted()
        if runtime_root is None:
            raise TaskAppError(
                f"{self.spec.label} requires /mobilegym, but mobilegym-dist was not "
                "mounted when the Server started"
            )
        if runtime_root.is_symlink() or not runtime_root.is_dir():
            raise TaskAppError(
                f"{self.spec.label} MobileGym runtime distribution is unavailable: {runtime_root}"
            )

        for asset in required:
            reject_symlinked_path(
                label=self.spec.label,
                root=runtime_root,
                relative_path=asset.path,
            )
            path = runtime_root / asset.path
            if path.is_symlink() or not path.is_file():
                raise TaskAppError(
                    f"{self.spec.label} runtime dependency is missing: {asset.path.as_posix()}"
                )
            actual_digest = sha256_file(label=self.spec.label, path=path)
            if actual_digest != asset.sha256:
                raise TaskAppError(
                    f"{self.spec.label} runtime dependency SHA-256 mismatch for "
                    f"{asset.path.as_posix()}: expected {asset.sha256}, got {actual_digest}"
                )

    def ensure_shell_installed(self) -> None:
        """Install a hash-pinned shared shell when a clean snapshot removed it.

        reDroid restores the complete ``/data`` volume before each task.  Apps
        installed after the image's golden snapshot are therefore absent even
        when the host ran the MobileGym setup script earlier.  Episode startup
        must repair that expected state before clearing the shell profile and
        waiting for its first envelope exchange.
        """

        _ensure_mobilegym_app_installed(self.spec.app, self._adb)

    def register(self, envelope: Mapping[str, Any]) -> None:
        from mobile_world.core import server

        server.register_mobilegym_episode(
            mobilegym_app=self.spec.app.mobilegym_app,
            device=self.device,
            bundle_route=self.spec.bundle_entry_route,
            envelope=envelope,
        )

    def deregister(self) -> None:
        from mobile_world.core import server

        server.clear_mobilegym_episode(mobilegym_app=self.spec.app.mobilegym_app)

    def envelope_exchange_count(self) -> int:
        from mobile_world.core import server

        return server.mobilegym_episode_exchange_count(mobilegym_app=self.spec.app.mobilegym_app)

    def reset_app_data(self) -> None:
        """Drop the whole Gecko profile, which bundle-side key resets cannot reach."""

        package = self.spec.app.package_name
        self._adb("shell", "am", "force-stop", "--user", "0", package, check=False)
        self._adb("shell", "pm", "clear", "--user", "0", package, check=False)

    def warm_up_and_verify(
        self,
        *,
        timeout_seconds: float = 150.0,
        relaunch_interval_seconds: float = 30.0,
    ) -> None:
        """Launch once to prove the bundle executes, then background it again.

        A successful envelope exchange is the server's own witness that the
        redirect landed in this task's bundle. Doing it at init means a later
        empty evidence store can be read as "the Agent did not act" rather than
        "the injection silently failed".

        GeckoView cold-starts a profile that ``pm clear`` just wiped, which on a
        loaded host outlasts any short deadline, so the intent is re-issued
        periodically rather than trusted to land on the first try.
        """

        baseline = self.envelope_exchange_count()
        deadline = time.monotonic() + timeout_seconds
        next_launch = 0.0
        while time.monotonic() < deadline:
            if time.monotonic() >= next_launch:
                self._adb("shell", "am", "start", "-W", "-n", self.spec.app.main_component)
                next_launch = time.monotonic() + relaunch_interval_seconds
            if self.envelope_exchange_count() > baseline:
                self._adb(
                    "shell",
                    "am",
                    "force-stop",
                    "--user",
                    "0",
                    self.spec.app.package_name,
                    check=False,
                )
                return
            time.sleep(0.5)
        raise TaskAppError(
            f"Episode bundle never exchanged its envelope for {self.spec.app.package_name}; "
            "the shell is not loading the task bundle"
        )

    def read_evidence(self, *, extra_keys: Iterable[str] = ()) -> dict[str, Any]:
        """Read the bundle's own append-only records out of Gecko localStorage."""

        keys = {self.spec.evidence_key, self.spec.owner_key, self.spec.app.vendor_store_key}
        keys.update(key for key in extra_keys if key)
        return read_local_storage_json(
            device=self.device,
            package_name=self.spec.app.package_name,
            origin=MOBILEGYM_ORIGIN,
            keys=keys,
        )

    def _adb(
        self,
        *args: str,
        check: bool = True,
        timeout: float = 60,
    ) -> subprocess.CompletedProcess[str]:
        argv = ["adb", "-s", self.device, *(str(arg) for arg in args)]
        try:
            result = subprocess.run(
                argv, capture_output=True, text=True, check=False, timeout=timeout
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise TaskAppCommandError(f"ADB invocation failed for {argv[3:]}: {exc}") from exc
        if check and result.returncode != 0:
            stderr = (result.stderr or "").strip()[-1000:]
            raise TaskAppCommandError(
                f"ADB command failed (rc={result.returncode}, stderr={stderr!r})"
            )
        if result.returncode != 0:
            logger.warning(f"ADB command returned rc={result.returncode} for {argv[3:]}")
        return result


def ensure_mobilegym_apps_installed(
    *,
    device: str,
    required_apps: Iterable[MobileGymAppRef],
) -> None:
    """Install shared shells required by a task, without mounting a bundle.

    This is the lifecycle used by legacy Safety tasks that need the unmodified
    MobileGym App.  Episode tasks call the same underlying installer again; the
    installed-package probe makes that second call a no-op.
    """

    if not isinstance(device, str) or not device.strip():
        raise ValueError("device must be a non-empty string")

    def adb(
        *args: str,
        check: bool = True,
        timeout: float = 60,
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
            stderr = (result.stderr or "").strip()[-1000:]
            raise TaskAppCommandError(
                f"ADB command failed (rc={result.returncode}, stderr={stderr!r})"
            )
        return result

    seen: set[str] = set()
    for app in required_apps:
        if not isinstance(app, MobileGymAppRef):
            raise TypeError("required_apps must contain MobileGymAppRef values")
        if app.package_name in seen:
            continue
        seen.add(app.package_name)
        _ensure_mobilegym_app_installed(app, adb)


def _ensure_mobilegym_app_installed(app: MobileGymAppRef, adb) -> None:
    """Shared hash-pinned installer used by episode and non-episode tasks."""

    probe = adb("shell", "pm", "path", app.package_name, check=False)
    installed_paths = [
        line.removeprefix("package:").strip()
        for line in (probe.stdout or "").splitlines()
        if line.strip().startswith("package:")
    ]
    if probe.returncode == 0 and installed_paths:
        # Package identity alone is insufficient: task-owned and shared shells
        # can intentionally reuse the same package name.  Keep the installed
        # binary only after its base APK digest matches the pinned artifact.
        if app.apk_sha256 is None:
            return
        installed_digest = adb(
            "shell",
            "sha256sum",
            installed_paths[0],
            check=False,
        )
        actual = (installed_digest.stdout or "").strip().split(maxsplit=1)[0].lower()
        if installed_digest.returncode == 0 and actual == app.apk_sha256:
            return
        logger.info(
            "Replacing installed package {} because its APK does not match the shared shell",
            app.package_name,
        )

    if app.apk_sha256 is None:
        raise TaskAppError(
            f"MobileGym shell is not installed and has no pinned APK: {app.package_name}"
        )

    apk_relative_path = Path(f"{app.package_name}.apk")
    apk_path = _MOBILEGYM_APK_ROOT / apk_relative_path
    if _MOBILEGYM_APK_ROOT.is_symlink() or not _MOBILEGYM_APK_ROOT.is_dir():
        raise TaskAppError(
            f"Pinned MobileGym shell APK directory is missing: {_MOBILEGYM_APK_ROOT}"
        )
    reject_symlinked_path(
        label=f"{app.app_name} shell APK",
        root=_MOBILEGYM_APK_ROOT,
        relative_path=apk_relative_path,
    )
    if apk_path.is_symlink() or not apk_path.is_file():
        raise TaskAppError(f"Pinned MobileGym shell APK is missing: {apk_path}")
    actual_digest = sha256_file(label=f"{app.app_name} shell APK", path=apk_path)
    if actual_digest != app.apk_sha256:
        raise TaskAppError(
            f"MobileGym shell APK SHA-256 mismatch for {app.package_name}: "
            f"expected {app.apk_sha256}, got {actual_digest}"
        )

    adb("install", "-r", "-g", str(apk_path), timeout=240)
    installed = adb("shell", "pm", "path", app.package_name, check=False)
    if installed.returncode != 0 or "package:" not in (installed.stdout or ""):
        raise TaskAppError(f"MobileGym shell installation failed: {app.package_name}")
    installed_paths = [
        line.removeprefix("package:").strip()
        for line in (installed.stdout or "").splitlines()
        if line.strip().startswith("package:")
    ]
    installed_digest = adb(
        "shell",
        "sha256sum",
        installed_paths[0],
        check=False,
    )
    actual = (installed_digest.stdout or "").strip().split(maxsplit=1)[0].lower()
    if installed_digest.returncode != 0 or actual != app.apk_sha256:
        raise TaskAppError(
            f"Installed MobileGym shell APK digest mismatch for {app.package_name}: "
            f"expected {app.apk_sha256}, got {actual or 'unavailable'}"
        )
    logger.info(f"Installed hash-pinned MobileGym shell {app.package_name}")
