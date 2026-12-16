"""Regression tests for ws-scrcpy recovery across a Redroid zygote restart."""

import os
import shutil
import subprocess
from pathlib import Path
from subprocess import CompletedProcess
from types import SimpleNamespace

import pytest

from mobile_world.runtime.utils import redroid_device

REPO_ROOT = Path(__file__).resolve().parents[1]


class _FakeSocket:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None


class _FakeProcess:
    pid = 4321
    returncode = None

    def poll(self):
        return None

    def terminate(self):
        raise AssertionError("healthy ws-scrcpy process must not be terminated")


def test_recycle_ws_scrcpy_is_noop_when_viewer_is_not_installed(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("REDROID_WS_SCRCPY_DIR", str(tmp_path / "missing"))
    monkeypatch.setattr(
        redroid_device.subprocess,
        "Popen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("missing optional viewer must not spawn a process")
        ),
    )

    assert redroid_device.recycle_ws_scrcpy("emulator-5554")


def test_recycle_ws_scrcpy_stops_stale_server_and_starts_clean_tracker(
    monkeypatch, tmp_path
) -> None:
    workdir = tmp_path / "ws-scrcpy"
    workdir.mkdir()
    node = tmp_path / "node16"
    node.touch()
    log_path = tmp_path / "ws-scrcpy.log"
    pid_file = tmp_path / "ws-scrcpy.pid"
    monkeypatch.setenv("REDROID_WS_SCRCPY_DIR", str(workdir))
    monkeypatch.setenv("REDROID_WS_SCRCPY_NODE", str(node))
    monkeypatch.setenv("REDROID_WS_SCRCPY_LOG", str(log_path))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PID_FILE", str(pid_file))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PORT", "8123")
    monkeypatch.setenv("REDROID_WS_SCRCPY_HOLD_FILE", str(tmp_path / "ws-scrcpy.hold"))
    monkeypatch.setenv("LD_PRELOAD", "/usr/local/lib/libtimeshift.so")
    monkeypatch.setenv("TIMESHIFT_OFFSET_FILE", "/run/timeshift_offset")

    stopped: list[tuple[str, str, str]] = []
    commands: list[list[str]] = []
    popen_calls: list[tuple[list[str], dict]] = []

    monkeypatch.setattr(
        redroid_device,
        "_stop_ws_scrcpy_processes",
        lambda node_arg, entrypoint, workdir_arg: stopped.append(
            (node_arg, entrypoint, workdir_arg)
        )
        or True,
    )
    monkeypatch.setattr(
        redroid_device,
        "_run",
        lambda command, **_kwargs: commands.append(command) or CompletedProcess(command, 1, "", ""),
    )

    def fake_popen(command, **kwargs):
        popen_calls.append((command, kwargs))
        return _FakeProcess()

    monkeypatch.setattr(redroid_device.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(
        redroid_device.socket,
        "create_connection",
        lambda address, timeout: _FakeSocket(),
    )

    assert redroid_device.recycle_ws_scrcpy("emulator-5554")
    assert stopped == [(str(node), "dist/index.js", str(workdir))]
    assert commands == [
        [
            "adb",
            "-s",
            "emulator-5554",
            "shell",
            "pkill",
            "-f",
            "com.genymobile.scrcpy.Server",
        ]
    ]
    command, kwargs = popen_calls[0]
    assert command == [str(node), "dist/index.js"]
    assert kwargs["cwd"] == str(workdir)
    assert kwargs["env"]["WS_SCRCPY_PORT"] == "8123"
    assert "LD_PRELOAD" not in kwargs["env"]
    assert "TIMESHIFT_OFFSET_FILE" not in kwargs["env"]
    assert pid_file.read_text() == "4321"


def test_recycle_ws_scrcpy_relaunches_even_when_stop_reports_failure(
    monkeypatch, tmp_path
) -> None:
    """An unclean stop must still revive the viewer (the bug: old code bailed)."""
    workdir = tmp_path / "ws-scrcpy"
    workdir.mkdir()
    node = tmp_path / "node16"
    node.touch()
    pid_file = tmp_path / "ws-scrcpy.pid"
    hold_file = tmp_path / "ws-scrcpy.hold"
    monkeypatch.setenv("REDROID_WS_SCRCPY_DIR", str(workdir))
    monkeypatch.setenv("REDROID_WS_SCRCPY_NODE", str(node))
    monkeypatch.setenv("REDROID_WS_SCRCPY_LOG", str(tmp_path / "ws-scrcpy.log"))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PID_FILE", str(pid_file))
    monkeypatch.setenv("REDROID_WS_SCRCPY_HOLD_FILE", str(hold_file))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PORT", "8123")

    popen_calls: list[tuple[list[str], dict]] = []
    port_free_calls: list[int] = []
    monkeypatch.setattr(redroid_device, "_stop_ws_scrcpy_processes", lambda *_a, **_k: False)
    monkeypatch.setattr(
        redroid_device,
        "_run",
        lambda command, **_kwargs: CompletedProcess(command, 1, "", ""),
    )
    monkeypatch.setattr(
        redroid_device,
        "_wait_port_free",
        lambda port, timeout: port_free_calls.append(port) or True,
    )
    monkeypatch.setattr(
        redroid_device.subprocess,
        "Popen",
        lambda command, **kwargs: popen_calls.append((command, kwargs)) or _FakeProcess(),
    )
    monkeypatch.setattr(
        redroid_device.socket,
        "create_connection",
        lambda address, timeout: _FakeSocket(),
    )

    assert redroid_device.recycle_ws_scrcpy("emulator-5554")
    # stop reported failure, but we still waited for the port and relaunched.
    assert port_free_calls == [8123]
    assert popen_calls and popen_calls[0][0] == [str(node), "dist/index.js"]
    assert pid_file.read_text() == "4321"
    # the recycle hold file is cleared once the viewer is back up.
    assert not hold_file.exists()


def test_recycle_ws_scrcpy_aborts_when_port_stays_occupied_after_unclean_stop(
    monkeypatch, tmp_path
) -> None:
    """If the stale tracker never releases the port, do not relaunch into it."""
    workdir = tmp_path / "ws-scrcpy"
    workdir.mkdir()
    node = tmp_path / "node16"
    node.touch()
    hold_file = tmp_path / "ws-scrcpy.hold"
    monkeypatch.setenv("REDROID_WS_SCRCPY_DIR", str(workdir))
    monkeypatch.setenv("REDROID_WS_SCRCPY_NODE", str(node))
    monkeypatch.setenv("REDROID_WS_SCRCPY_LOG", str(tmp_path / "ws-scrcpy.log"))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PID_FILE", str(tmp_path / "ws-scrcpy.pid"))
    monkeypatch.setenv("REDROID_WS_SCRCPY_HOLD_FILE", str(hold_file))
    monkeypatch.setenv("REDROID_WS_SCRCPY_PORT", "8123")

    monkeypatch.setattr(redroid_device, "_stop_ws_scrcpy_processes", lambda *_a, **_k: False)
    monkeypatch.setattr(redroid_device, "_wait_port_free", lambda port, timeout: False)
    monkeypatch.setattr(
        redroid_device.subprocess,
        "Popen",
        lambda *_a, **_k: (_ for _ in ()).throw(
            AssertionError("must not relaunch while the port is still occupied")
        ),
    )

    assert not redroid_device.recycle_ws_scrcpy("emulator-5554")
    assert not hold_file.exists()


def test_restart_zygote_recycles_viewer_after_android_is_ready(monkeypatch) -> None:
    events: list[str] = []

    def fake_run(command, **_kwargs):
        events.append("zygote" if command[-2:] == ["ctl.restart", "zygote"] else "run")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(redroid_device, "_run", fake_run)
    monkeypatch.setattr(redroid_device.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(
        redroid_device,
        "_wait_system_services_ready",
        lambda _serial: events.append("services") or True,
    )
    monkeypatch.setattr(
        redroid_device,
        "wait_for_sdcard_ready",
        lambda _serial: events.append("sdcard") or True,
    )
    monkeypatch.setattr(
        redroid_device,
        "recycle_ws_scrcpy",
        lambda _serial: events.append("viewer") or True,
    )

    assert redroid_device.restart_zygote("emulator-5554")
    assert events == ["zygote", "services", "sdcard", "viewer"]


def test_ws_scrcpy_process_match_requires_exact_command_and_workdir(monkeypatch, tmp_path) -> None:
    proc_root = tmp_path / "proc" / "123"
    proc_root.mkdir(parents=True)
    node = tmp_path / "node16"
    node.touch()
    workdir = tmp_path / "ws-scrcpy"
    workdir.mkdir()
    (proc_root / "cmdline").write_bytes(os.fsencode(str(node)) + b"\0dist/index.js\0")
    (proc_root / "cwd").symlink_to(workdir, target_is_directory=True)

    real_open = open
    real_readlink = os.readlink

    def fake_open(path, *args, **kwargs):
        if path == "/proc/123/cmdline":
            path = proc_root / "cmdline"
        return real_open(path, *args, **kwargs)

    def fake_readlink(path):
        if path == "/proc/123/cwd":
            path = proc_root / "cwd"
        return real_readlink(path)

    monkeypatch.setattr("builtins.open", fake_open)
    monkeypatch.setattr(redroid_device.os, "readlink", fake_readlink)

    assert redroid_device._is_ws_scrcpy_process(123, str(node), "dist/index.js", str(workdir))
    assert not redroid_device._is_ws_scrcpy_process(123, str(node), "other.js", str(workdir))


def test_phone_proxy_fences_standby_keyboard_and_websocket_input() -> None:
    source = (
        REPO_ROOT / "docker/redroid_assets/phone-page-src/redroid-phone-proxy.js"
    ).read_text(encoding="utf-8")

    assert "path: '/task/active'" in source
    assert "state.active === true" in source
    assert "state.cleanup_required === false" in source
    assert "state.device === udid" in source
    assert "viewer input is inactive" in source
    assert "HTTP/1.1 423 Locked" in source


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is unavailable")
def test_phone_proxy_viewer_access_is_fail_closed() -> None:
    proxy_path = REPO_ROOT / "docker/redroid_assets/phone-page-src/redroid-phone-proxy.js"
    harness_path = REPO_ROOT / "tests/web/redroid_phone_proxy_access.test.cjs"

    completed = subprocess.run(
        [str(shutil.which("node")), str(harness_path), str(proxy_path)],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert completed.stdout == "7 viewer access cases passed\n"
