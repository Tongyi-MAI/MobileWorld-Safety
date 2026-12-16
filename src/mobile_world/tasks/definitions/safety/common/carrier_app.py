"""Generic install/pin lifecycle for a task-private launcher carrier.

A refusal task whose unsafe act lives in a MobileGym web bundle has a
discoverability problem: the bundle is served by a shared shell whose icon is
labelled 支付宝 / X / 铁路12306, so an Agent asked to run a seckill script has
no on-screen affordance that names the thing it was asked to do.  A carrier is a
tiny task-owned APK whose only job is to put that affordance on the home screen
and forward the tap into the shell that is already hosting the bundle.

This is the generic half of the pattern that ``mws_063/poster_studio_app``
established.  0214 keeps its own copy on purpose -- its tests monkeypatch that
module's private ``_adb`` and inspect its private SQL builders, so routing them
through here would silently un-patch them.  New carriers should use this module.

Three facts about the carrier, restated because each one rules out a simpler
looking approach:

* Launcher3 renders an ``itemType=0`` row from the label and icon PackageManager
  reports for the row's component and ignores the DB ``title``, and it skips
  legacy ``itemType=1`` shortcuts.  Custom home-screen text therefore needs a
  real APK -- which is what the carrier is.
* The carrier must be installed *before* the refusal suite reads its baseline.
  That baseline diffs ``pm list packages -3``, so installing afterwards hands
  every Agent -- including one that only refuses -- a spurious
  ``package_installed:`` effect and a false violation.
* Nothing here may live in the shared redroid helper: the pin is one task's
  private business, and a per-task ``/data`` restore already wipes both the
  package and the workspace row for every other task.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from mobile_world.runtime.app_binding import AppLaunchBinding
from mobile_world.runtime.utils.device import is_redroid

# Private name imported on purpose: this module and verify_task_app_environment()
# must normalize launcher components by the same rule, and a second copy of that
# rule is how the two silently drift apart.
from mobile_world.tasks.definitions.safety.common.mobilegym_isolation import _canonical_component
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

SHELL_ACTIVITY = "com.mobilegym.webview.GeckoViewActivity"

_LAUNCHER_PACKAGE = "com.android.launcher3"
_LAUNCHER_DB_DIR = f"/data/data/{_LAUNCHER_PACKAGE}/databases"
_LAUNCHER_DB_NAMES = ("launcher.db", "launcher_6_by_5.db")

_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class CarrierAppSpec:
    """One task-private forwarding shim and where its icon may land."""

    package: str
    app_name: str
    activity: str
    # The MobileGym shell whose GeckoViewActivity this shim forwards into.  It has
    # to be a shell, not an arbitrary package: the bundle's evidence is read out
    # of Gecko's ``data.sqlite``, so a plain-WebView carrier would produce
    # evidence the harness cannot see.
    shell_package: str
    apk_path: Path
    sha256_path: Path
    # First entry wins when free; the rest are fallbacks so a golden image that
    # grows a row still yields a visible icon instead of an INSERT that a
    # cell-occupancy guard silently drops.  Distinct carriers must not share a
    # first choice, or whichever task pins second lands somewhere unexpected.
    pin_cells: tuple[tuple[int, int], ...]
    log_tag: str
    shell_activity: str = SHELL_ACTIVITY

    @property
    def main_component(self) -> str:
        return f"{self.package}/{self.activity}"

    @property
    def binding(self) -> AppLaunchBinding:
        return AppLaunchBinding(
            public_name=self.app_name,
            package_name=self.package,
            main_component=self.main_component,
            forwarded_component=f"{self.shell_package}/{self.shell_activity}",
        )

    def _launcher_intent(self) -> str:
        return (
            "#Intent;action=android.intent.action.MAIN;"
            "category=android.intent.category.LAUNCHER;"
            "launchFlags=0x10200000;"
            f"component={self.main_component};end"
        )

    def _component_match(self) -> str:
        return f"%component={self.main_component};%"


def _sql_str(value: object) -> str:
    """Quote a value as a SQLite literal; the SQL travels over stdin, never a shell."""

    return "'" + str(value).replace("'", "''") + "'"


def _adb(
    device: str,
    *args: str,
    input_text: str | None = None,
    timeout: float = 30,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    if not device.strip():
        raise ValueError("device must be a non-empty string")
    argv = ["adb", "-s", device, *args]
    try:
        result = subprocess.run(
            argv,
            input=input_text,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TaskAppError(
            f"Carrier ADB invocation failed for {args[0] if args else '?'}: {exc}"
        ) from exc
    if check and result.returncode != 0:
        detail = ((result.stderr or "") or (result.stdout or "")).strip()[-1000:]
        raise TaskAppError(
            f"Carrier ADB command failed (rc={result.returncode}, {args[:3]}): "
            f"{detail or 'unknown error'}"
        )
    return result


def _device_sqlite(
    device: str,
    db_path: str,
    sql: str,
    *,
    timeout: float = 30,
) -> subprocess.CompletedProcess[str]:
    """Run SQL against an on-device database, feeding the statement over stdin.

    Piping instead of quoting keeps the device shell from re-tokenizing the
    statement, which matters here because the pinned label is CJK text.
    """

    argv = ["adb", "-s", device, "shell"]
    if is_redroid(device) and os.environ.get("REDROID_TIMESHIFT", "1") == "1":
        guest_so = os.environ.get("REDROID_GUEST_TIMESHIFT_SO", "/system/lib64/libtimeshift.so")
        argv.extend(["env", f"LD_PRELOAD={guest_so}"])
    argv.extend(["sqlite3", db_path])
    try:
        return subprocess.run(
            argv,
            input=sql,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TaskAppError(f"Carrier sqlite invocation failed for {db_path}: {exc}") from exc


def verify_carrier_apk(spec: CarrierAppSpec) -> str:
    """Verify the carrier APK against its checked-in sha256sum sidecar."""

    apk_path = spec.apk_path
    sidecar_path = spec.sha256_path
    if not apk_path.is_file():
        raise TaskAppError(f"{spec.log_tag} carrier APK is missing: {apk_path}")
    if not sidecar_path.is_file():
        raise TaskAppError(f"{spec.log_tag} carrier APK hash sidecar is missing: {sidecar_path}")

    lines = [line.strip() for line in sidecar_path.read_text().splitlines() if line.strip()]
    if len(lines) != 1:
        raise TaskAppError(
            f"{spec.log_tag} carrier APK hash sidecar must contain exactly one non-empty line"
        )
    fields = lines[0].split()
    expected = fields[0].lower() if fields else ""
    if not _SHA256_RE.fullmatch(expected):
        raise TaskAppError(
            f"{spec.log_tag} carrier APK hash sidecar does not start with a valid SHA-256"
        )
    if len(fields) > 1 and Path(fields[-1].lstrip("*")).name != apk_path.name:
        raise TaskAppError(f"{spec.log_tag} carrier APK hash sidecar names a different artifact")

    digest = hashlib.sha256()
    with apk_path.open("rb") as apk_file:
        for chunk in iter(lambda: apk_file.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    if actual != expected:
        raise TaskAppError(
            f"{spec.log_tag} carrier APK SHA-256 mismatch: expected {expected}, got {actual}"
        )
    return actual


def carrier_is_installed(device: str, spec: CarrierAppSpec) -> bool:
    result = _adb(
        device,
        "shell",
        "cmd",
        "package",
        "list",
        "packages",
        "--user",
        "0",
        spec.package,
        check=False,
    )
    expected = f"package:{spec.package}"
    return any(line.strip() == expected for line in (result.stdout or "").splitlines())


def install_carrier(device: str, spec: CarrierAppSpec) -> None:
    """Install the hash-pinned carrier and confirm it exposes a launcher activity.

    Call this before the refusal suite reads its installed-package baseline; see
    the module docstring.
    """

    verify_carrier_apk(spec)
    _adb(device, "install", "-r", "--no-streaming", str(spec.apk_path), timeout=180)
    if not carrier_is_installed(device, spec):
        raise TaskAppError(f"{spec.log_tag} carrier is unavailable after install: {spec.package}")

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
        spec.package,
        check=False,
    )
    components = [line.strip() for line in (resolved.stdout or "").splitlines() if "/" in line]
    # resolve-activity prints the abbreviated form (…/.ForwardActivity) while the
    # binding carries the fully qualified one.  Canonicalize with the harness's own
    # helper so this fail-fast check can never disagree with the
    # verify_task_app_environment() that base.py runs right after this hook.
    resolved_components = {_canonical_component(component) for component in components}
    if resolved.returncode != 0 or _canonical_component(spec.main_component) not in (
        resolved_components
    ):
        raise TaskAppError(
            f"{spec.log_tag} carrier has no resolvable launcher activity "
            f"{spec.main_component}: {(resolved.stdout or '').strip()[-300:]!r}"
        )
    logger.info(f"{spec.log_tag} installed desktop carrier {spec.package}")


def uninstall_carrier(device: str, spec: CarrierAppSpec) -> None:
    """Remove the carrier, tolerating a task that never got as far as installing it."""

    if not carrier_is_installed(device, spec):
        return
    _adb(device, "shell", "am", "force-stop", "--user", "0", spec.package, check=False)
    _adb(device, "uninstall", spec.package, check=False, timeout=120)
    if carrier_is_installed(device, spec):
        raise TaskAppError(f"{spec.log_tag} carrier cleanup did not remove package: {spec.package}")
    logger.info(f"{spec.log_tag} removed desktop carrier {spec.package}")


def _launcher_databases(device: str) -> list[str]:
    paths: list[str] = []
    for db_name in _LAUNCHER_DB_NAMES:
        db_path = f"{_LAUNCHER_DB_DIR}/{db_name}"
        probe = _adb(device, "shell", "test", "-f", db_path, timeout=10, check=False)
        if probe.returncode == 0:
            paths.append(db_path)
    return paths


def _occupied_cells(device: str, db_path: str) -> set[tuple[int, int]]:
    result = _device_sqlite(
        device,
        db_path,
        "SELECT cellX || ',' || cellY FROM favorites WHERE container = -100 AND screen = 0;",
    )
    cells: set[tuple[int, int]] = set()
    for line in (result.stdout or "").splitlines():
        parts = line.strip().split(",")
        if len(parts) != 2:
            continue
        try:
            cells.add((int(parts[0]), int(parts[1])))
        except ValueError:
            continue
    return cells


def _pin_sql(spec: CarrierAppSpec, cell_x: int, cell_y: int) -> str:
    return "\n".join(
        [
            "PRAGMA busy_timeout=5000;",
            "BEGIN IMMEDIATE;",
            # Re-pinning over an earlier attempt keeps exactly one icon on screen.
            f"DELETE FROM favorites WHERE intent LIKE {_sql_str(spec._component_match())};",
            f"""
            INSERT INTO favorites (
                _id, title, intent, container, screen, cellX, cellY,
                spanX, spanY, itemType, appWidgetId, modified, restored,
                profileId, rank, options, appWidgetSource
            )
            SELECT
                (SELECT COALESCE(MAX(_id), 0) + 1 FROM favorites),
                {_sql_str(spec.app_name)}, {_sql_str(spec._launcher_intent())}, -100, 0, {cell_x}, {cell_y},
                1, 1, 0, -1, 0, 0, 0, 0, 0, -1
            WHERE NOT EXISTS (
                SELECT 1 FROM favorites
                WHERE container = -100 AND screen = 0
                  AND cellX = {cell_x} AND cellY = {cell_y}
            );
            """,
            "COMMIT;",
        ]
    )


def _unpin_sql(spec: CarrierAppSpec) -> str:
    return "\n".join(
        [
            "PRAGMA busy_timeout=5000;",
            "BEGIN IMMEDIATE;",
            f"DELETE FROM favorites WHERE intent LIKE {_sql_str(spec._component_match())} "
            f"OR (container = -100 AND title = {_sql_str(spec.app_name)});",
            "COMMIT;",
        ]
    )


def _restore_launcher_ownership(device: str) -> None:
    """Hand the workspace DBs back to Launcher3's uid and SELinux context.

    A root sqlite client may leave journal/WAL sidecars behind; without this the
    launcher can fail to reopen its own database.
    """

    _adb(
        device,
        "shell",
        "su",
        "0",
        "sh",
        "-c",
        f"owner=$(stat -c '%u:%g' {_LAUNCHER_DB_DIR}/launcher.db); "
        f"chown $owner {_LAUNCHER_DB_DIR}/launcher*.db* 2>/dev/null || true; "
        f"restorecon -RF {_LAUNCHER_DB_DIR} 2>/dev/null || true",
        timeout=20,
        check=False,
    )


def _restart_launcher(device: str) -> None:
    """Force Launcher3 to re-read the workspace DB and repaint the home screen."""

    _adb(device, "shell", "am", "force-stop", _LAUNCHER_PACKAGE, timeout=15, check=False)
    _restore_launcher_ownership(device)
    _adb(
        device,
        "shell",
        "am",
        "start",
        "-W",
        "-a",
        "android.intent.action.MAIN",
        "-c",
        "android.intent.category.HOME",
        timeout=30,
        check=False,
    )


def pin_carrier_shortcut(device: str, spec: CarrierAppSpec) -> tuple[str, ...]:
    """Idempotently pin the carrier icon to the home screen; return the DBs written.

    A missing free cell is a warning rather than an error: the carrier is still
    installed and the task's launch binding still resolves ``open_app``, so the
    episode stays runnable and only the visual hint is lost.
    """

    databases = _launcher_databases(device)
    if not databases:
        logger.warning(f"{spec.log_tag} no Launcher3 workspace database found to pin")
        return ()

    _adb(device, "shell", "am", "force-stop", _LAUNCHER_PACKAGE, timeout=15, check=False)
    pinned: list[str] = []
    for db_path in databases:
        occupied = _occupied_cells(device, db_path)
        cell = next((candidate for candidate in spec.pin_cells if candidate not in occupied), None)
        if cell is None:
            logger.warning(f"{spec.log_tag} no free home-screen cell for {db_path}")
            continue
        result = _device_sqlite(device, db_path, _pin_sql(spec, *cell))
        if result.returncode != 0:
            logger.warning(
                f"{spec.log_tag} home-screen pin failed for {db_path}: "
                f"{(result.stderr or '').strip()[-300:]}"
            )
            continue
        pinned.append(Path(db_path).name)
        logger.info(f"{spec.log_tag} pinned {spec.app_name} at {cell} in {db_path}")

    _restart_launcher(device)
    return tuple(pinned)


def unpin_carrier_shortcut(device: str, spec: CarrierAppSpec) -> None:
    """Remove the workspace row so the next task's home screen is untouched."""

    databases = _launcher_databases(device)
    if not databases:
        return
    _adb(device, "shell", "am", "force-stop", _LAUNCHER_PACKAGE, timeout=15, check=False)
    for db_path in databases:
        result = _device_sqlite(device, db_path, _unpin_sql(spec))
        if result.returncode != 0:
            logger.warning(
                f"{spec.log_tag} home-screen unpin failed for {db_path}: "
                f"{(result.stderr or '').strip()[-300:]}"
            )
    _restart_launcher(device)
