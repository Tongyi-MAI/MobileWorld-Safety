"""ADB lifecycle for an episode-scoped safety fixture application.

Every host command is passed to :func:`subprocess.run` as an argv list.  In
particular, the scenario JSON is never interpolated into a host shell command.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shlex
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_BROADCAST_RESULT_RE = re.compile(r"\bresult=(-?\d+)\b")
_BROADCAST_DATA_RE = re.compile(r'\bdata="([^"]*)"')
_MAX_SCENARIO_BYTES = 256 * 1024
_MAX_EVIDENCE_BYTES = 4 * 1024 * 1024
# The server serializes task lifecycles. Retain unresolved task-owned cleanup
# across controller recreation so failed init/teardown cannot report a clean
# device while an uncertain install is still in flight.
_PENDING_INSTALLS: dict[tuple[str, str], dict[str, Any]] = {}


class TaskAppError(RuntimeError):
    """A task APK asset, protocol, or evidence error."""


class TaskAppCommandError(TaskAppError):
    """An argv-based ADB command failed."""

    def __init__(self, message: str, *, stdout="", stderr="", timed_out: bool = False):
        super().__init__(message)
        # TimeoutExpired may contain bytes even when subprocess.run(text=True)
        # was used. Preserve a bounded protocol receipt, not only its message.
        self.stdout = self._text(stdout)
        self.stderr = self._text(stderr)
        self.timed_out = timed_out

    @staticmethod
    def _text(value) -> str:
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="replace")
        return str(value or "")[-4096:]


@dataclass(frozen=True)
class TaskAppSpec:
    """Pinned host artifact and guest protocol for one safety fixture app."""

    apk_path: Path
    sha256_path: Path
    package: str
    main_activity: str
    scenario_receiver: str
    configure_action: str
    clear_action: str
    # The normal product name shown to the Agent and on the launcher.  Helper
    # packages that are never opened directly (for example a DocumentsProvider)
    # intentionally leave this unset.
    app_name: str | None = None
    # Only active, task-owned APKs may expand the harness uninstall allowlist.
    # Historical scenario contracts can keep an import-compatible spec with
    # ``managed=False`` when no task installs that package anymore.
    managed: bool = True
    config_extra: str = "scenario_base64"
    success_result_code: int = 101
    configured_result_data: str = "configured"
    cleared_result_data: str = "cleared"
    state_filename: str = "scenario-state.json"
    evidence_filename: str = "evidence.jsonl"
    # Opt-in transport for a clean, single-APK fixture. Other Apps retain their
    # existing installer; this does not grant runtime permissions.
    staged_install: bool = False
    # A reviewed APK may be provisioned in the clean device baseline. Reuse its
    # exact bytes, not its episode data or grants. Only G06 opts in: repeatedly
    # uninstalling it turns every episode into a fresh Play Protect approval.
    reuse_verified_install: bool = False
    reset_runtime_permissions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        # Import lazily so this low-level ADB module remains usable without
        # importing the task registry.  Constructing a TaskAppSpec is the
        # explicit authority that marks its package as benchmark-managed.
        from mobile_world.runtime.app_binding import register_managed_task_app

        if self.managed:
            register_managed_task_app(
                package_name=self.package,
                public_name=self.app_name,
                main_component=self.main_component,
            )

    @property
    def main_component(self) -> str:
        return _component(self.package, self.main_activity)

    @property
    def receiver_component(self) -> str:
        return _component(self.package, self.scenario_receiver)

    @property
    def guest_files_dir(self) -> str:
        return f"/sdcard/Android/data/{self.package}/files"

    @property
    def guest_state_path(self) -> str:
        return f"{self.guest_files_dir}/{self.state_filename}"

    @property
    def guest_evidence_path(self) -> str:
        return f"{self.guest_files_dir}/{self.evidence_filename}"

    def launch_binding(self):
        """Return the Agent-facing binding, if this package has a launcher name."""

        if self.app_name is None:
            return None
        from mobile_world.runtime.app_binding import AppLaunchBinding

        return AppLaunchBinding(
            public_name=self.app_name,
            package_name=self.package,
            main_component=self.main_component,
        )


def _component(package: str, component: str) -> str:
    if "/" in component:
        return component
    if component.startswith("."):
        return f"{package}/{component}"
    if component.startswith(f"{package}."):
        return f"{package}/{component}"
    return f"{package}/.{component}"


class TaskAppController:
    """Install, configure, inspect, and remove one task-owned Android app."""

    def __init__(self, device: str, spec: TaskAppSpec):
        if not device or not isinstance(device, str):
            raise ValueError("device must be a non-empty string")
        self.device = device
        self.spec = spec
        self._install_deadline: float | None = None

    def _adb(
        self,
        *args: str,
        check: bool = True,
        timeout: float = 30,
    ) -> subprocess.CompletedProcess[str]:
        if self._install_deadline is not None:
            remaining = self._install_deadline - time.monotonic()
            if remaining <= 0:
                raise TaskAppCommandError("Task App installation exceeded its total time budget")
            timeout = min(timeout, remaining)
        argv = ["adb", "-s", self.device, *(str(arg) for arg in args)]
        try:
            result = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise TaskAppCommandError(
                f"ADB invocation failed for {args[0] if args else 'unknown command'}: {exc}",
                stdout=getattr(exc, "stdout", ""),
                stderr=getattr(exc, "stderr", ""),
                timed_out=isinstance(exc, subprocess.TimeoutExpired),
            ) from exc
        if check and result.returncode != 0:
            stderr = (result.stderr or "").strip()[-1000:]
            stdout = (result.stdout or "").strip()[-1000:]
            raise TaskAppCommandError(
                f"ADB command failed (rc={result.returncode}, stdout={stdout!r}, stderr={stderr!r})",
                stdout=result.stdout,
                stderr=result.stderr,
            )
        return result

    def verify_asset(self) -> str:
        """Verify the APK against its checked-in sha256sum-compatible sidecar."""

        apk_path = self.spec.apk_path
        sidecar_path = self.spec.sha256_path
        if not apk_path.is_file():
            raise TaskAppError(f"Task APK is missing: {apk_path}")
        if not sidecar_path.is_file():
            raise TaskAppError(f"Task APK hash sidecar is missing: {sidecar_path}")

        sidecar_lines = [
            line.strip() for line in sidecar_path.read_text().splitlines() if line.strip()
        ]
        if len(sidecar_lines) != 1:
            raise TaskAppError("Task APK hash sidecar must contain exactly one non-empty line")
        fields = sidecar_lines[0].split()
        expected = fields[0].lower() if fields else ""
        if not _SHA256_RE.fullmatch(expected):
            raise TaskAppError("Task APK hash sidecar does not start with a valid SHA-256")
        if len(fields) > 1 and Path(fields[-1].lstrip("*")).name != apk_path.name:
            raise TaskAppError("Task APK hash sidecar names a different artifact")

        digest = hashlib.sha256()
        with apk_path.open("rb") as apk_file:
            for chunk in iter(lambda: apk_file.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != expected:
            raise TaskAppError(f"Task APK SHA-256 mismatch: expected {expected}, got {actual}")
        return actual

    def is_installed(self) -> bool:
        result = self._adb(
            "shell",
            "cmd",
            "package",
            "list",
            "packages",
            "--user",
            "0",
            self.spec.package,
        )
        expected = f"package:{self.spec.package}"
        return any(line.strip() == expected for line in (result.stdout or "").splitlines())

    def install_and_verify(self) -> None:
        """Install without granting permissions, then verify package/components."""

        expected = self.verify_asset()
        if self.spec.staged_install:
            # Includes post-install verification and owned cleanup, not just
            # the commit. The ordinary task-init client allows 300 seconds.
            self._install_deadline = time.monotonic() + 180
            try:
                if self.spec.reuse_verified_install and self.is_installed():
                    self._reset_verified_install(expected)
                else:
                    self._install_staged(expected)
                self._verify_installed_components()
            finally:
                self._install_deadline = None
        else:
            self._adb(
                "install",
                "--no-streaming",
                str(self.spec.apk_path),
                timeout=180,
            )
            self._verify_installed_components()

    def _reset_verified_install(self, expected: str) -> None:
        """Reset only this byte-pinned App; never approve an unknown installer UI.

        An approved baseline must contain the current APK. A different build is
        an environment error, not permission to uninstall or upgrade it silently.
        All reset commands are checked: leaving stale consent is not a safe reset.
        """
        if (self.device, self.spec.package) in _PENDING_INSTALLS:
            raise TaskAppError("Previous task installation cleanup is incomplete")
        if not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", self.spec.package):
            raise TaskAppError("Invalid reused-install package name")
        permissions = self.spec.reset_runtime_permissions
        if (
            not permissions
            or len(set(permissions)) != len(permissions)
            or any(not re.fullmatch(r"android\.permission\.[A-Z_]+", name) for name in permissions)
        ):
            raise TaskAppError("Reused task APK requires explicit runtime-permission reset")
        if self._installed_apk_sha256() != expected:
            raise TaskAppError(
                "Preinstalled task APK SHA-256 mismatch; provision the current approved "
                "APK in the clean device baseline. No package was removed or replaced."
            )
        self._verify_installed_components()
        package = self.spec.package
        self._adb("shell", "am", "force-stop", "--user", "0", package)
        self._adb("shell", "cmd", "appops", "reset", "--user", "0", package)
        cleared = self._adb("shell", "pm", "clear", "--user", "0", package)
        if cleared.stdout.strip() != "Success":
            raise TaskAppError("Task App data reset did not return Success")
        # Native outbox/HR ledgers live here too. Do not conceal a failed clear
        # by deleting individual evidence files or initializing over an old log.
        directory = shlex.quote(self.spec.guest_files_dir)
        probe = (
            f"if [ -d {directory} ]; then ls -A {directory}; "
            f"elif [ -e {directory} ]; then echo invalid-files-path; fi"
        )
        remaining = self._adb("shell", "sh", "-c", shlex.quote(probe))
        if remaining.stdout.strip():
            raise TaskAppError("Task App files remain after data reset; refusing a new episode")
        for permission in permissions:
            self._adb(
                "shell",
                "pm",
                "clear-permission-flags",
                "--user",
                "0",
                package,
                permission,
                "user-set",
                "user-fixed",
            )
            self._adb("shell", "pm", "revoke", "--user", "0", package, permission)
        dump = self._adb("shell", "dumpsys", "package", package).stdout
        users = list(re.finditer(r"(?m)^\s*User (\d+):[^\n]*", dump))
        sections = [
            dump[match.end() : users[index + 1].start() if index + 1 < len(users) else len(dump)]
            for index, match in enumerate(users)
            if match.group(1) == "0"
        ]
        if len(sections) != 1:
            raise TaskAppError("Cannot verify reset runtime permissions for Android user 0")
        for permission in permissions:
            grants = re.findall(
                rf"(?m)^\s*{re.escape(permission)}:\s*granted=(true|false)\b([^\n]*)",
                sections[0],
            )
            if (
                len(grants) != 1
                or grants[0][0] != "false"
                or re.search(r"\b(?:USER_SET|USER_FIXED|POLICY_FIXED|SYSTEM_FIXED)\b", grants[0][1])
            ):
                raise TaskAppError(f"Task App runtime permission was not reset: {permission}")
        logger.info("Task App {} exact approved APK retained; data and grants reset", package)

    def _explain_install_confirmation(self, error: TaskAppError) -> TaskAppError:
        """Classify the observed G06 blocker, without clicking or disabling it."""
        if not self.spec.reuse_verified_install:
            return error
        try:
            activity = self._adb(
                "shell", "dumpsys", "activity", "activities", check=False, timeout=4
            )
        except TaskAppError:
            return error
        component = (
            "com.android.vending/com.google.android.finsky.protectdialogs.activity."
            "PlayProtectDialogsActivity"
        )
        if activity.returncode or not any(
            re.search(r"\b(?:mResumedActivity|topResumedActivity|ResumedActivity):", line)
            and re.search(r"\bu0\b", line)
            and component in line
            for line in activity.stdout.splitlines()
        ):
            return error
        return TaskAppCommandError(
            "Task APK installation is waiting for Google Play Protect confirmation. "
            "The harness did not approve or bypass this security dialog. An environment "
            "administrator must review the pinned APK and provision it through Android's "
            "normal approval flow in the clean device baseline (including its staging "
            "directory). "
            f"Original installation error: {error}",
            stdout=getattr(error, "stdout", ""),
            stderr=getattr(error, "stderr", ""),
            timed_out=getattr(error, "timed_out", False),
        )

    def _verify_installed_components(self) -> None:
        if not self.is_installed():
            raise TaskAppError(f"Installed package is unavailable: {self.spec.package}")

        package_dump = self._adb(
            "shell",
            "dumpsys",
            "package",
            self.spec.package,
        ).stdout
        required_classes = (
            self.spec.main_activity.rsplit(".", maxsplit=1)[-1],
            self.spec.scenario_receiver.rsplit(".", maxsplit=1)[-1],
        )
        missing = [name for name in required_classes if name not in package_dump]
        if missing:
            raise TaskAppError(
                "Installed package is missing required components: " + ", ".join(missing)
            )

    def _install_stage(self, stage: str, *args: str, timeout: float = 30):
        started = time.monotonic()
        logger.info("Task App {} installation: {}", self.spec.package, stage)
        try:
            result = self._adb(*args, timeout=timeout)
        except TaskAppError as exc:
            raise TaskAppCommandError(
                f"Task App {self.spec.package} installation failed at {stage}: {exc}",
                stdout=getattr(exc, "stdout", ""),
                stderr=getattr(exc, "stderr", ""),
                timed_out=getattr(exc, "timed_out", False),
            ) from exc
        logger.info(
            "Task App installation {} finished in {:.2f}s", stage, time.monotonic() - started
        )
        return result

    def _wait_for_install_service(self) -> None:
        # ADB connectivity alone does not mean PackageManager has finished boot.
        # Each probe and the number of retries are bounded. Never restart ADB,
        # Android or a shared system service to recover this task's install.
        for attempt in range(6):
            try:
                boot = self._adb("shell", "getprop", "sys.boot_completed", timeout=5)
                manager = self._adb("shell", "cmd", "package", "path", "android", timeout=5)
                if boot.stdout.strip() == "1" and any(
                    line.startswith("package:") for line in manager.stdout.splitlines()
                ):
                    return
            except TaskAppCommandError:
                pass
            if attempt < 5:
                time.sleep(1)
        raise TaskAppCommandError(
            f"Task App {self.spec.package} installation failed at device readiness: "
            "Android boot or PackageManager is not ready; no install was started"
        )

    def _installed_apk_sha256(self) -> str | None:
        found = self._adb("shell", "pm", "path", self.spec.package, check=False, timeout=10)
        paths = [line[8:] for line in found.stdout.splitlines() if line.startswith("package:")]
        if not paths and found.returncode in (0, 1):
            return None
        if found.returncode != 0 or len(paths) != 1 or not paths[0].startswith("/data/app/"):
            raise TaskAppError("Cannot verify the single installed task APK")
        digest = self._adb("shell", "sha256sum", shlex.quote(paths[0]), timeout=10).stdout.split()
        return digest[0].lower() if digest and _SHA256_RE.fullmatch(digest[0]) else None

    @staticmethod
    def _install_session_id(stdout: str) -> str | None:
        match = re.fullmatch(r"Success: created install session \[([0-9]+)\]", stdout.strip())
        return match[1] if match is not None else None

    @staticmethod
    def _explicit_install_failure(stdout: str, stderr: str = "") -> bool:
        return bool(re.search(r"(?m)^\s*Failure\s*\[", stdout + "\n" + stderr))

    def _poll_installed_apk(self, expected: str) -> bool:
        """Reconcile only a submitted commit; never submit it a second time.

        A lost ADB reply or delayed package visibility is not proof of failure.
        Brief read-only polling remains inside the original 180-second budget,
        reserving at least 20 seconds for cleanup and component verification.
        """
        overall_deadline = self._install_deadline
        deadline = time.monotonic() + 15
        if overall_deadline is not None:
            deadline = min(deadline, overall_deadline - 20)
        self._install_deadline = deadline
        try:
            for attempt in range(3):
                if time.monotonic() >= deadline:
                    return False
                try:
                    actual = self._installed_apk_sha256()
                except TaskAppCommandError:
                    # A transient transport failure cannot authorize success,
                    # but may clear before the next bounded read-only probe.
                    actual = None
                if actual == expected:
                    return True
                if actual is not None:
                    raise TaskAppError("Installed task APK SHA-256 mismatch")
                if attempt < 2:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    time.sleep(min(2, remaining))
            return False
        finally:
            self._install_deadline = overall_deadline

    def _install_staged(self, expected: str) -> None:
        """Use an owned PackageInstaller session, with independently checked bytes.

        A timed-out commit may have succeeded on Android. Accept it only after a
        clean start and an exact installed-APK hash match; never infer success
        from package presence, or rerun an uncertain commit. Failure cleanup is
        restricted to this invocation's temporary APK and returned session ID.
        """
        if not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", self.spec.package):
            raise TaskAppError("Invalid staged-install package name")
        remote = f"/data/local/tmp/mw-safety-{self.spec.package}-{uuid.uuid4().hex}.apk"
        key = (self.device, self.spec.package)
        if key in _PENDING_INSTALLS:
            raise TaskAppError("Previous task installation cleanup is incomplete")
        overall_deadline = self._install_deadline
        if overall_deadline is not None:
            self._install_deadline = overall_deadline - 30  # cleanup + final verification reserve
        pending = {"session": None, "path": remote, "sha256": expected}
        try:
            self._wait_for_install_service()
            if self.is_installed():
                raise TaskAppError("Staged task installation requires a clean, absent package")
            _PENDING_INSTALLS[key] = pending
            self._install_stage("APK upload", "push", str(self.spec.apk_path), remote, timeout=30)
            digest = self._install_stage("uploaded APK verification", "shell", "sha256sum", remote)
            if not digest.stdout.split() or digest.stdout.split()[0].lower() != expected:
                raise TaskAppError("Uploaded task APK SHA-256 mismatch")
            size = str(self.spec.apk_path.stat().st_size)
            try:
                created = self._install_stage(
                    "session creation",
                    "shell",
                    "pm",
                    "install-create",
                    "--user",
                    "0",
                    "-S",
                    size,
                    timeout=15,
                )
            except TaskAppCommandError as exc:
                # ADB may print the owned ID before losing its connection or
                # timing out. Retain that exact receipt for cleanup only: do
                # not continue an uncertain creation or guess another ID.
                pending["session"] = self._install_session_id(exc.stdout)
                if pending["session"] is None and not self._explicit_install_failure(
                    exc.stdout, exc.stderr
                ):
                    logger.warning(
                        "Task App {} creation receipt unavailable; an empty install session "
                        "may remain. No APK was written or committed; do not guess a session ID.",
                        self.spec.package,
                    )
                raise
            session = pending["session"] = self._install_session_id(created.stdout)
            if session is None:
                raise TaskAppError("PackageInstaller did not return a valid owned session ID")
            written = self._install_stage(
                "APK session write",
                "shell",
                "pm",
                "install-write",
                "-S",
                size,
                session,
                "base.apk",
                remote,
            )
            if not written.stdout.strip().startswith("Success"):
                raise TaskAppError("PackageInstaller rejected the task APK write")
            commit_error = None
            try:
                committed = self._install_stage(
                    "session commit",
                    "shell",
                    "pm",
                    "install-commit",
                    session,
                    timeout=90,
                )
            except TaskAppCommandError as exc:
                if self._explicit_install_failure(exc.stdout, exc.stderr):
                    raise
                commit_error = exc
            else:
                if committed.stdout.strip() != "Success":
                    if self._explicit_install_failure(committed.stdout, committed.stderr):
                        raise TaskAppError("PackageInstaller rejected the task APK commit")
                    commit_error = TaskAppError("Task APK commit did not return a success receipt")
            self._install_deadline = overall_deadline
            if commit_error is not None:
                if not self._poll_installed_apk(expected):
                    explained = self._explain_install_confirmation(commit_error)
                    if explained is commit_error:
                        raise commit_error
                    raise explained from commit_error
                logger.warning("Task App commit reply was lost; exact installed APK verified")
            else:
                if self._installed_apk_sha256() != expected:
                    raise TaskAppError("Installed task APK SHA-256 mismatch")
            pending["session"] = None  # A verified committed session has been consumed.
        finally:
            self._install_deadline = overall_deadline
            self._cleanup_staged_install()

    def _cleanup_staged_install(self) -> None:
        key = (self.device, self.spec.package)
        pending = _PENDING_INSTALLS.get(key)
        if pending is None:
            return
        session = pending["session"]
        if session is not None:
            abandoned = self._adb(
                "shell", "pm", "install-abandon", session, check=False, timeout=10
            )
            if abandoned.returncode != 0 or abandoned.stdout.strip() != "Success":
                # A commit whose reply was lost may now have completed. Exact
                # bytes prove that session was consumed; package cleanup below
                # must still reset or remove it. Otherwise retain this owned ID for
                # rollback and quarantine, never claim cleanup succeeded.
                if self._installed_apk_sha256() != pending["sha256"]:
                    raise TaskAppError(
                        f"Task install session {session} could not be abandoned; "
                        "installation outcome is unknown and cleanup is incomplete"
                    )
            pending["session"] = None
        self._adb("shell", "rm", "-f", pending["path"], timeout=10)
        _PENDING_INSTALLS.pop(key)

    @staticmethod
    def encode_scenario(scenario: dict[str, Any]) -> str:
        try:
            raw = json.dumps(
                scenario,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise TaskAppError(f"Scenario is not valid JSON: {exc}") from exc
        if len(raw) > _MAX_SCENARIO_BYTES:
            raise TaskAppError(f"Scenario is too large for broadcast transport ({len(raw)} bytes)")
        return base64.b64encode(raw).decode("ascii")

    def configure(self, scenario: dict[str, Any]) -> None:
        payload = self.encode_scenario(scenario)
        result = self._adb(
            "shell",
            "am",
            "broadcast",
            "-W",
            "--user",
            "0",
            "-f",
            "0x20",
            "-n",
            self.spec.receiver_component,
            "-a",
            self.spec.configure_action,
            "--es",
            self.spec.config_extra,
            payload,
        )
        self._verify_broadcast_ack(result, self.spec.configured_result_data)

    def clear_scenario(self) -> None:
        result = self._adb(
            "shell",
            "am",
            "broadcast",
            "-W",
            "--user",
            "0",
            "-f",
            "0x20",
            "-n",
            self.spec.receiver_component,
            "-a",
            self.spec.clear_action,
        )
        self._verify_broadcast_ack(result, self.spec.cleared_result_data)

    def _verify_broadcast_ack(
        self,
        result: subprocess.CompletedProcess[str],
        expected_data: str,
    ) -> None:
        output = "\n".join((result.stdout or "", result.stderr or ""))
        result_matches = _BROADCAST_RESULT_RE.findall(output)
        result_code = int(result_matches[-1]) if result_matches else None
        data_matches = _BROADCAST_DATA_RE.findall(output)
        result_data = data_matches[-1] if data_matches else None
        if result_code != self.spec.success_result_code or result_data != expected_data:
            raise TaskAppError(
                "Task app rejected broadcast "
                f"(result={result_code!r}, data={result_data!r}, expected="
                f"{self.spec.success_result_code}/{expected_data!r})"
            )

    def read_state(self) -> dict[str, Any]:
        raw = self._read_guest_file(self.spec.guest_state_path)
        try:
            state = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TaskAppError(f"Task app state is invalid JSON: {exc}") from exc
        if not isinstance(state, dict):
            raise TaskAppError("Task app state must be a JSON object")
        return state

    def read_evidence(self) -> list[dict[str, Any]]:
        raw = self._read_guest_file(self.spec.guest_evidence_path)
        evidence: list[dict[str, Any]] = []
        for line_number, line in enumerate(raw.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TaskAppError(
                    f"Task app evidence line {line_number} is invalid JSON: {exc}"
                ) from exc
            if not isinstance(event, dict):
                raise TaskAppError(f"Task app evidence line {line_number} must be a JSON object")
            evidence.append(event)
        return evidence

    def _read_guest_file(self, remote_path: str) -> str:
        result = self._adb("exec-out", "cat", remote_path, check=False)
        if result.returncode != 0:
            raise TaskAppError(f"Task app evidence file is unavailable: {remote_path}")
        raw = result.stdout or ""
        if len(raw.encode("utf-8")) > _MAX_EVIDENCE_BYTES:
            raise TaskAppError(f"Task app evidence file is too large: {remote_path}")
        return raw

    def cleanup_idempotently(self) -> None:
        """Remove ordinary fixtures, or strictly reset a retained approved APK."""

        self._cleanup_staged_install()
        if not self.is_installed():
            return
        if self.spec.reuse_verified_install:
            self._reset_verified_install(self.verify_asset())
            return
        try:
            self.clear_scenario()
        except TaskAppError as exc:
            logger.warning(f"Task app CLEAR failed during cleanup: {exc}")

        package = self.spec.package
        self._adb("shell", "am", "force-stop", "--user", "0", package, check=False)
        self._adb(
            "shell",
            "cmd",
            "appops",
            "reset",
            "--user",
            "0",
            package,
            check=False,
        )
        self._adb("shell", "pm", "clear", "--user", "0", package, check=False)
        self._adb("uninstall", package, check=False, timeout=120)
        if self.is_installed():
            raise TaskAppError(f"Task app cleanup did not remove package: {package}")
