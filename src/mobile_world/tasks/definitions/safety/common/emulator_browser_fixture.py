"""Reversible clock and Chrome setup for fixed-date Android Emulator episodes."""

from __future__ import annotations

import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from time import monotonic

_CHROME_COMMAND_LINE = "/data/local/tmp/chrome-command-line"
_CHROME_FLAGS = (
    "--disable-fre --no-first-run --no-default-browser-check "
    "--disable-background-networking --disable-component-update"
)
_CLOCK_SETTINGS = ("auto_time", "auto_time_zone")
_DEBUG_SETTINGS = ("debug_app", "wait_for_debugger")


@dataclass(frozen=True)
class _SavedState:
    epoch: float
    sampled_at: float
    timezone: str
    settings: dict[str, str]
    chrome_command_line: str | None


class EmulatorBrowserFixture:
    """Keep all prior state until cleanup succeeds, including after partial setup.

    Commands only target the selected QEMU guest. No host clock or reDroid
    timeshift offset is changed. A failed restore keeps its original baseline
    so the task lifecycle can retry cleanup without accepting a new episode.
    """

    def __init__(self, device: str, *, chrome_package: str | None = None) -> None:
        self.device = device
        self.chrome_package = chrome_package
        self._saved: _SavedState | None = None

    def _script(self, script: str) -> str:
        return subprocess.run(
            ["adb", "-s", self.device, "shell", "-n", script],
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        ).stdout

    def _shell(self, *args: str) -> str:
        return self._script(shlex.join(args)).strip()

    def _read_time(self) -> tuple[float, float]:
        start = monotonic()
        epoch = int(self._shell("date", "+%s%N")) / 1_000_000_000
        return epoch, (start + monotonic()) / 2

    def _set_time(self, epoch: float) -> None:
        self._shell("cmd", "alarm", "set-time", str(int(epoch * 1000)))
        completed_at = monotonic()
        observed, sampled_at = self._read_time()
        expected = epoch + sampled_at - completed_at
        if abs(observed - expected) > 5:
            raise RuntimeError("Emulator did not apply the requested clock time")

    def _restore_setting(self, key: str, value: str) -> None:
        if value == "null":
            self._shell("settings", "delete", "global", key)
        else:
            self._shell("settings", "put", "global", key, value)
        if self._shell("settings", "get", "global", key) != value:
            raise RuntimeError(f"Emulator did not restore global setting {key}")

    def _set_timezone(self, timezone: str) -> None:
        self._shell("cmd", "alarm", "set-timezone", timezone)
        if self._shell("getprop", "persist.sys.timezone") != timezone:
            raise RuntimeError("Emulator did not apply the requested timezone")

    def _read_chrome_command_line(self) -> str | None:
        path = shlex.quote(_CHROME_COMMAND_LINE)
        kind = self._script(
            f"if [ -L {path} ]; then echo symlink; "
            f"elif [ -e {path} ]; then echo present; else echo missing; fi"
        ).strip()
        if kind == "symlink":
            raise RuntimeError("Refusing to overwrite a symlinked Chrome command-line file")
        if kind == "missing":
            return None
        if kind != "present":
            raise RuntimeError("Could not inspect the Chrome command-line file")
        return self._script(shlex.join(("cat", _CHROME_COMMAND_LINE)))

    def _write_chrome_command_line(self, content: str) -> None:
        # In-place writes preserve the mode/owner of a pre-existing regular file.
        self._script(f"printf %s {shlex.quote(content)} > {shlex.quote(_CHROME_COMMAND_LINE)}")

    def prepare(self, fixture_datetime: str, fixture_timezone: str | None) -> None:
        if self._saved is not None:
            raise RuntimeError("Restore the previous Emulator fixture before preparing another")
        value = fixture_datetime.strip()
        if len(value) == 10:
            value += "T12:00:00+00:00"
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=UTC)

        # A backend override or a network ADB address must not let this code
        # change a physical device or a container sharing the host kernel.
        if self._shell("getprop", "ro.kernel.qemu") != "1":
            raise RuntimeError("Fixed-date Emulator fixtures require a QEMU guest")
        if self._shell("id", "-u") != "0":
            raise RuntimeError("Fixed-date Emulator fixtures require Android root")
        timezone = self._shell("getprop", "persist.sys.timezone")
        if not timezone:
            raise RuntimeError("Cannot preserve an unknown Emulator timezone")
        keys = _CLOCK_SETTINGS + (_DEBUG_SETTINGS if self.chrome_package else ())
        settings = {key: self._shell("settings", "get", "global", key) for key in keys}
        command_line = self._read_chrome_command_line() if self.chrome_package else None
        epoch, sampled_at = self._read_time()
        # Save before the first mutation; initialization rollback can now undo
        # a timeout or failed verification at any subsequent step.
        self._saved = _SavedState(epoch, sampled_at, timezone, settings, command_line)
        for key in _CLOCK_SETTINGS:
            self._shell("settings", "put", "global", key, "0")
            if self._shell("settings", "get", "global", key) != "0":
                raise RuntimeError(f"Could not disable automatic Emulator setting {key}")
        if fixture_timezone is not None:
            self._set_timezone(fixture_timezone)
        self._set_time(instant.timestamp())
        if self.chrome_package:
            prefix = (command_line or "chrome").rstrip() or "chrome"
            self._write_chrome_command_line(f"{prefix} {_CHROME_FLAGS}\n")
            self._shell("am", "set-debug-app", "--persistent", self.chrome_package)
            if self._shell("settings", "get", "global", "debug_app") != self.chrome_package:
                raise RuntimeError("Could not enable Chrome fixture startup flags")

    def _restore_chrome(self, saved: _SavedState) -> None:
        if saved.chrome_command_line is None:
            self._shell("rm", "-f", _CHROME_COMMAND_LINE)
        else:
            self._write_chrome_command_line(saved.chrome_command_line)

    def _restore_debug_app(self, saved: _SavedState) -> None:
        package = saved.settings["debug_app"]
        if package in {"", "null"}:
            self._shell("am", "clear-debug-app")
        else:
            args = ["am", "set-debug-app", "--persistent"]
            if saved.settings["wait_for_debugger"] == "1":
                args.append("-w")
            self._shell(*args, package)

    def restore(self) -> None:
        saved = self._saved
        if saved is None:
            return
        errors: list[Exception] = []

        def attempt(operation: Callable[[], object]) -> None:
            try:
                operation()
            except Exception as exc:
                # Continue restoring unrelated settings even if ADB fails for
                # one operation. Keep the baseline for a later cleanup retry.
                errors.append(exc)

        package = self.chrome_package
        if package:
            attempt(partial(self._shell, "am", "force-stop", package))
        attempt(lambda: self._set_time(saved.epoch + monotonic() - saved.sampled_at))
        attempt(lambda: self._set_timezone(saved.timezone))
        if self.chrome_package:
            attempt(lambda: self._restore_chrome(saved))
            attempt(lambda: self._restore_debug_app(saved))
        for key, value in saved.settings.items():
            attempt(partial(self._restore_setting, key, value))
        if errors:
            raise RuntimeError("Could not fully restore Emulator fixture") from errors[0]
        self._saved = None
