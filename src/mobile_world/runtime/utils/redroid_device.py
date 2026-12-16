"""Redroid container /data reset — the redroid analog of a QEMU snapshot load.

On the emulator, per-task isolation comes from ``adb emu avd snapshot load init_state``,
which restores the whole device (the apps' local ``/data`` included) so the device
frontend stays in lockstep with the backend reset done by ``start_*_backend``. redroid
has no QEMU snapshots, so this module reimplements "snapshot load" as a restore of the
whole golden ``/data`` volume: stop the container, replace the volume contents with the
golden baseline, restart, and wait for Android to finish booting.

Without this, only the backend resets to golden each task while the phone keeps its
drifted local state (cached posts, sync cursors, read markers, sessions) — the frontend
slowly diverges from the freshly-seeded backend. Restoring the data *directory* (not
``pm clear``) also preserves the golden app auth token, which matches the golden
``sessions`` row the backend reset restores, so apps come back logged-in and consistent.

Everything is env-driven so the emulator path is untouched. A redroid host without a
usable captured baseline fails the snapshot load instead of continuing with dirty state:

- ``REDROID_CONTAINER``      container name to restart (default ``redroid14-sandbox``)
- ``REDROID_DATA_VOLUME``    docker volume backing ``/data`` (default ``redroid14-gms-data``)
- ``REDROID_DATA_BASELINE``  path to the golden ``/data`` tarball (default ``/root/redroid-data.tgz``)
- ``REDROID_BOOT_TIMEOUT``   seconds to wait for ``sys.boot_completed`` (default ``180``)
- ``REDROID_DISABLE_COMPLETED_SETUP_WIZARD`` disable the already-completed Android
  setup app after boot (default ``1``)
"""

import base64
import json
import os
import re
import shlex
import signal
import socket
import stat
import subprocess
import time

from loguru import logger


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _run(cmd: list[str], timeout: float | None = None, check: bool = False):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=check)


def _real_now_epoch() -> int:
    """Real host epoch, even when this process is itself clock-shifted.

    The MW server is LD_PRELOAD'd with the timeshift glibc shim, so datetime.now() here
    returns the shifted frame. Spawn `date +%s` with LD_PRELOAD stripped to read the
    true host CLOCK_REALTIME for offset math.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("LD_PRELOAD", "TIMESHIFT_OFFSET_FILE")}
    r = subprocess.run(["date", "+%s"], capture_output=True, text=True, env=env, timeout=10)
    return int(r.stdout.strip())


def _sql_str(value: str) -> str:
    """Quote a Python string as a SQLite string literal (doubling single quotes).

    Robust for arbitrary content — Chinese OTP text, embedded quotes, newlines —
    because the SQL is fed to ``sqlite3`` over stdin (never re-parsed by a shell).
    """
    return "'" + str(value).replace("'", "''") + "'"


def _device_sqlite(serial: str, db_path: str, sql: str, timeout: int = 30):
    """Run SQL against an on-device sqlite DB as root, feeding SQL via stdin.

    Piping the SQL through stdin to ``adb shell sqlite3 <db>`` (a command-form adb
    shell, so no PTY is allocated) avoids any device-side shell re-tokenizing of the
    statement — the bug that silently broke the old ``content insert`` path for any
    multi-word SMS body. When guest timeshift is active, preload the same shim used by
    zygote so SQLite ``strftime('now')`` triggers see the task frame instead of the
    shared redroid host clock.
    """
    cmd = ["adb", "-s", serial, "shell"]
    if _env("REDROID_TIMESHIFT", "1") == "1":
        guest_timeshift_so = _env("REDROID_GUEST_TIMESHIFT_SO", "/system/lib64/libtimeshift.so")
        cmd.extend(["env", f"LD_PRELOAD={guest_timeshift_so}"])
    cmd.extend(["sqlite3", db_path])
    return subprocess.run(
        cmd,
        input=sql,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _volume_mountpoint(volume: str) -> str | None:
    r = _run(["docker", "volume", "inspect", volume, "--format", "{{.Mountpoint}}"])
    return r.stdout.strip() or None


def _safe_data_mountpoint(volume: str) -> str | None:
    """Resolve the volume's host mountpoint, guarding against a wipe of the wrong path.

    A docker named-volume mountpoint is always ``.../volumes/<name>/_data``; refuse
    anything that doesn't match so a bad ``docker volume inspect`` (e.g. ``/`` or empty)
    can never feed a recursive delete.
    """
    mp = _volume_mountpoint(volume)
    if not mp or "/volumes/" not in mp or not mp.rstrip("/").endswith("_data"):
        logger.error(f"[redroid] refusing unsafe mountpoint for volume {volume!r}: {mp!r}")
        return None
    if not os.path.isdir(mp):
        logger.error(f"[redroid] mountpoint {mp!r} for volume {volume!r} is not a directory")
        return None
    return mp


_ADB_RELAY_SOCKET = "/run/redroid-adbd.sock"
_ADB_RELAY_PID_FILE = "/run/redroid-adb-unix-relay.pid"


def _stop_stale_adb_unix_relays() -> None:
    """Stop socat instances pinned to an obsolete Redroid network namespace."""
    targets: set[int] = set()
    try:
        with open(_ADB_RELAY_PID_FILE) as f:
            targets.add(int(f.read().strip()))
    except (FileNotFoundError, ValueError, OSError):
        pass

    # The first image built before pidfile support may still be running. Locate
    # only the exact Unix-listener relay; never kill the outer :5555/:5556 relays.
    try:
        for entry in os.scandir("/proc"):
            if not entry.name.isdigit():
                continue
            try:
                cmdline = open(f"/proc/{entry.name}/cmdline", "rb").read().replace(b"\0", b" ")
            except OSError:
                continue
            if b"socat" in cmdline and b"UNIX-LISTEN:/run/redroid-adbd.sock" in cmdline:
                targets.add(int(entry.name))
    except OSError:
        pass

    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        os.unlink(_ADB_RELAY_SOCKET)
    except FileNotFoundError:
        pass


def _refresh_adb_relay(container: str, timeout: float = 5.0) -> bool:
    """Bind outer localhost:5555 to adbd in the container's current netns.

    ``docker stop/start`` gives Redroid a new network namespace. The outer TCP
    socat listener remains valid, but its Unix-socket peer must be recreated in
    that new namespace before adb can rediscover ``emulator-5554``.
    """
    _stop_stale_adb_unix_relays()
    inspected = _run(["docker", "inspect", "-f", "{{.State.Pid}}", container], timeout=30)
    try:
        redroid_pid = int(inspected.stdout.strip())
    except ValueError:
        redroid_pid = 0
    if inspected.returncode != 0 or redroid_pid <= 0:
        logger.error(
            f"[redroid] cannot refresh ADB relay: invalid container pid "
            f"{inspected.stdout.strip()!r} ({inspected.stderr.strip()})"
        )
        return False

    relay = subprocess.Popen(
        [
            "nsenter",
            "-t",
            str(redroid_pid),
            "-n",
            "socat",
            f"UNIX-LISTEN:{_ADB_RELAY_SOCKET},fork,unlink-early,mode=0666",
            "TCP6:[::1]:5555",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with open(_ADB_RELAY_PID_FILE, "w") as f:
        f.write(str(relay.pid))

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if stat.S_ISSOCK(os.stat(_ADB_RELAY_SOCKET).st_mode):
                _run(["adb", "reconnect", "offline"], timeout=15)
                logger.info(
                    f"[redroid] refreshed ADB relay for container pid {redroid_pid} "
                    f"(relay pid {relay.pid})"
                )
                return True
        except FileNotFoundError:
            pass
        if relay.poll() is not None:
            break
        time.sleep(0.1)

    logger.error(f"[redroid] ADB relay failed to create {_ADB_RELAY_SOCKET}")
    return False


def _start_redroid_container(container: str) -> bool:
    started = _run(["docker", "start", container], timeout=120)
    if started.returncode != 0:
        logger.error(f"[redroid] failed to start {container}: {started.stderr.strip()}")
        return False
    return _refresh_adb_relay(container)


def _run_boot_probe(cmd: list[str], deadline: float, maximum_timeout: int):
    """Keep one transient startup probe inside the overall boot budget."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired(cmd, 0)
    return _run(cmd, timeout=min(maximum_timeout, remaining))


def _wait_redroid_stable(
    container: str,
    serial: str,
    timeout: int,
    stable_seconds: float | None = None,
) -> bool:
    """Wait for boot_completed on a stable Redroid container PID.

    The first start after restoring ``/data`` can exit 129 roughly 25 seconds
    after reporting boot_completed. Docker's restart policy recovers it, but the
    ADB relay is then pinned to the dead network namespace. Track PID changes,
    rebind the relay, and require a stable window before returning to task code.
    """
    if stable_seconds is None:
        stable_seconds = float(_env("REDROID_STABLE_SECONDS", "35"))
    deadline = time.monotonic() + timeout
    last_pid = 0
    boot_stable_since: float | None = None

    while time.monotonic() < deadline:
        try:
            inspected = _run_boot_probe(
                ["docker", "inspect", "-f", "{{.State.Pid}} {{.State.Running}}", container],
                deadline,
                30,
            )
            fields = inspected.stdout.split()
            try:
                current_pid = (
                    int(fields[0])
                    if inspected.returncode == 0 and fields and fields[-1] == "true"
                    else 0
                )
            except ValueError:
                current_pid = 0

            if current_pid > 0 and current_pid != last_pid:
                logger.info(
                    f"[redroid] container pid changed {last_pid or 'none'} -> {current_pid}; "
                    "rebinding ADB relay"
                )
                boot_stable_since = None
                if not _refresh_adb_relay(container):
                    time.sleep(min(2, max(0.0, deadline - time.monotonic())))
                    continue
                last_pid = current_pid

            if current_pid <= 0:
                boot_stable_since = None
                time.sleep(min(2, max(0.0, deadline - time.monotonic())))
                continue

            if ":" in serial:
                _run_boot_probe(["adb", "connect", serial], deadline, 15)
            boot = _run_boot_probe(
                ["adb", "-s", serial, "shell", "getprop", "sys.boot_completed"],
                deadline,
                15,
            )
        except subprocess.TimeoutExpired:
            # adbd and the framework can temporarily stop answering while
            # /data is restored. A probe timeout is not proof that the entire
            # boot budget expired, and cannot count toward a stable window.
            boot_stable_since = None
            logger.warning("[redroid] boot readiness probe timed out; retrying within boot budget")
            time.sleep(min(2, max(0.0, deadline - time.monotonic())))
            continue

        if boot.returncode == 0 and boot.stdout.strip() == "1":
            if boot_stable_since is None:
                boot_stable_since = time.monotonic()
            if time.monotonic() - boot_stable_since >= stable_seconds:
                logger.info(
                    f"[redroid] pid {current_pid} booted and stable for {stable_seconds:.0f}s"
                )
                return True
        else:
            boot_stable_since = None
        time.sleep(min(2, max(0.0, deadline - time.monotonic())))

    logger.error(f"[redroid] {container}/{serial} did not reach a stable boot within {timeout}s")
    return False


def _wait_boot_completed(serial: str, timeout: int) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if ":" in serial:
                _run_boot_probe(["adb", "connect", serial], deadline, 15)
            r = _run_boot_probe(
                ["adb", "-s", serial, "shell", "getprop", "sys.boot_completed"],
                deadline,
                15,
            )
        except subprocess.TimeoutExpired:
            logger.warning("[redroid] boot completion probe timed out; retrying within boot budget")
            time.sleep(min(3, max(0.0, deadline - time.monotonic())))
            continue
        if r.returncode == 0 and r.stdout.strip() == "1":
            return True
        time.sleep(min(3, max(0.0, deadline - time.monotonic())))
    return False


_GUEST_TS_FILE = "/data/local/tmp/timeshift_offset"


def _write_guest_offset_file(serial: str, offset) -> None:
    """Sync libtimeshift's file fallback with the property (some guest procs read the file)."""
    _run(
        [
            "adb",
            "-s",
            serial,
            "shell",
            f"su 0 sh -c \"printf '%s' '{offset}' > {_GUEST_TS_FILE} && chmod 644 {_GUEST_TS_FILE}\"",
        ],
        timeout=15,
    )


def reapply_timeshift(serial: str) -> None:
    """Re-apply the per-container guest time offset after a ``/data`` restore.

    libtimeshift's .so + the zygote LD_PRELOAD live in ``/system`` and survive the
    docker stop/start, but the offset property lives in ``/data``, which this restore
    wipes back to the golden baseline (no offset). Without re-applying, the shim reads
    0 and the guest reverts to real host time after the first task. The offset (seconds,
    guest_wallclock - host_realtime) comes from the entrypoint via ``TIMESHIFT_OFFSET_FILE``.
    """
    if _env("REDROID_TIMESHIFT", "1") != "1":
        return
    off_file = _env("TIMESHIFT_OFFSET_FILE", "/run/timeshift_offset")
    try:
        offset = open(off_file).read().strip()
        int(offset)
    except Exception as e:
        logger.warning(f"[redroid] timeshift offset unavailable ({off_file!r}): {e}")
        return
    _run(
        ["adb", "-s", serial, "shell", "su", "0", "setprop", "persist.sys.timeshift_off", offset],
        timeout=15,
    )
    _write_guest_offset_file(serial, offset)
    logger.info(f"[redroid] re-applied timeshift offset {offset}s after /data restore")


def set_task_timeframe(serial: str, date_str: str, realtime: bool = False) -> bool:
    """Set the libtimeshift offset for guest and verifier.

    realtime=True: offset 0 (wall clock). A date pins to noon UTC; an ISO datetime
    pins to that instant (a datetime without a timezone is interpreted as UTC).
    No-op unless REDROID_TIMESHIFT is enabled.
    """
    if _env("REDROID_TIMESHIFT", "1") != "1":
        return True
    try:
        if realtime:
            offset = 0
        else:
            import datetime

            value = date_str.strip()
            if len(value) == 10:
                value += "T12:00:00+00:00"
            dt = datetime.datetime.fromisoformat(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.UTC)
            offset = int(dt.timestamp()) - _real_now_epoch()
        off_file = _env("TIMESHIFT_OFFSET_FILE", "/run/timeshift_offset")
        with open(off_file, "w") as f:
            f.write(str(offset))
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "su",
                "0",
                "setprop",
                "persist.sys.timeshift_off",
                str(offset),
            ],
            timeout=15,
        )
        _write_guest_offset_file(serial, offset)
        time.sleep(1.2)
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "am",
                "broadcast",
                "-a",
                "android.intent.action.TIME_SET",
            ],
            timeout=15,
        )
        if not _wait_system_services_ready(serial, timeout=90):
            logger.error("[redroid] Android framework did not stabilize after time-frame change")
            return False
        logger.info(
            f"[redroid] task time frame = {'realtime' if realtime else date_str} (offset {offset}s)"
        )
        return True
    except Exception as e:
        logger.error(f"[redroid] set_task_timeframe failed: {e}")
        return False


def _wait_system_services_ready(serial: str, timeout: int = 60, stable_seconds: float = 5) -> bool:
    need = ("package", "activity", "input", "window")
    deadline = time.monotonic() + timeout
    ready_since: float | None = None
    while time.monotonic() < deadline:
        try:
            if ":" in serial:
                _run_boot_probe(["adb", "connect", serial], deadline, 15)
            services_ready = True
            for service in need:
                checked = _run_boot_probe(
                    ["adb", "-s", serial, "shell", "service", "check", service],
                    deadline,
                    15,
                )
                if checked.returncode != 0 or not re.fullmatch(
                    rf"Service\s+{re.escape(service)}:\s*found", checked.stdout.strip()
                ):
                    services_ready = False
                    break
            viewport = _run_boot_probe(
                ["adb", "-s", serial, "shell", "wm", "size"], deadline, 15
            )
        except subprocess.TimeoutExpired:
            ready_since = None
            logger.warning("[redroid] framework readiness probe timed out; retrying within budget")
            time.sleep(min(2, max(0.0, deadline - time.monotonic())))
            continue
        if services_ready and viewport.returncode == 0 and "Physical size:" in viewport.stdout:
            if ready_since is None:
                ready_since = time.monotonic()
            if time.monotonic() - ready_since >= stable_seconds:
                return True
        else:
            ready_since = None
        time.sleep(min(2, max(0.0, deadline - time.monotonic())))
    return False


def wait_for_sdcard_ready(serial: str, timeout: int = 120) -> bool:
    deadline = time.monotonic() + timeout
    probe = "/sdcard/.mw_storage_probe"
    while time.monotonic() < deadline:
        try:
            if ":" in serial:
                _run_boot_probe(["adb", "connect", serial], deadline, 15)
            r = _run_boot_probe(
                ["adb", "-s", serial, "shell", f"touch {probe} && rm -f {probe} && echo READY"],
                deadline,
                15,
            )
        except subprocess.TimeoutExpired:
            logger.warning("[redroid] storage readiness probe timed out; retrying within budget")
            time.sleep(min(2, max(0.0, deadline - time.monotonic())))
            continue
        if r.returncode == 0 and r.stdout.strip() == "READY":
            return True
        time.sleep(min(2, max(0.0, deadline - time.monotonic())))
    return False


def _is_ws_scrcpy_process(pid: int, node: str, entrypoint: str, workdir: str) -> bool:
    """Return whether ``pid`` is the exact ws-scrcpy tracker we own.

    A strict executable/argv/cwd check keeps the recovery path from terminating an
    unrelated Node process, even when the outer container gains more services later.
    """
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            argv = [arg for arg in f.read().split(b"\0") if arg]
        cwd = os.path.realpath(os.readlink(f"/proc/{pid}/cwd"))
    except OSError:
        return False
    if len(argv) != 2:
        return False
    executable = os.path.realpath(os.fsdecode(argv[0]))
    return (
        executable == os.path.realpath(node)
        and os.fsdecode(argv[1]) == entrypoint
        and cwd == os.path.realpath(workdir)
    )


def _find_ws_scrcpy_processes(node: str, entrypoint: str, workdir: str) -> set[int]:
    targets: set[int] = set()
    try:
        entries = os.scandir("/proc")
    except OSError:
        return targets
    with entries:
        for entry in entries:
            if entry.name.isdigit():
                pid = int(entry.name)
                if _is_ws_scrcpy_process(pid, node, entrypoint, workdir):
                    targets.add(pid)
    return targets


def _stop_ws_scrcpy_processes(
    node: str, entrypoint: str, workdir: str, timeout: float = 5.0
) -> bool:
    targets = _find_ws_scrcpy_processes(node, entrypoint, workdir)
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass

    deadline = time.monotonic() + timeout
    while targets and time.monotonic() < deadline:
        targets = {pid for pid in targets if _is_ws_scrcpy_process(pid, node, entrypoint, workdir)}
        if targets:
            time.sleep(0.1)

    # A wedged native ws-scrcpy process must not retain port 8000 or stale ADB
    # tracker state. Re-check identity immediately before the stronger signal.
    for pid in targets:
        if not _is_ws_scrcpy_process(pid, node, entrypoint, workdir):
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    # SIGKILL can lag behind a tracker stuck in an uninterruptible syscall, and a
    # graceful SIGTERM shutdown can outlive the window above. Give the pids a
    # moment to actually vanish so the caller does not mistake a dying process
    # for a live one and skip the relaunch that would revive the viewer.
    reap_deadline = time.monotonic() + timeout
    while targets and time.monotonic() < reap_deadline:
        targets = {pid for pid in targets if _is_ws_scrcpy_process(pid, node, entrypoint, workdir)}
        if targets:
            time.sleep(0.1)

    return not targets


def _ws_scrcpy_hold_path() -> str:
    return _env("REDROID_WS_SCRCPY_HOLD_FILE", "/run/ws-scrcpy.hold")


def _write_ws_scrcpy_hold() -> str:
    """Create the hold file that fences off the entrypoint ws-scrcpy watchdog."""
    path = _ws_scrcpy_hold_path()
    try:
        with open(path, "w") as f:
            f.write(str(os.getpid()))
    except OSError as e:
        logger.warning(f"[redroid] could not write ws-scrcpy hold file {path}: {e}")
    return path


def _clear_ws_scrcpy_hold(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _wait_port_free(port: int, timeout: float) -> bool:
    """Block until nothing listens on ``port`` (connect refused) or timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                time.sleep(0.1)
        except OSError:
            return True
    return False


def recycle_ws_scrcpy(serial: str, timeout: float = 10.0) -> bool:
    """Recycle ws-scrcpy after Android framework processes are restarted.

    The device-side scrcpy server caches Binder proxies. Restarting zygote makes
    those proxies stale without disconnecting ADB, so ws-scrcpy's device tracker
    can keep serving a dead stream forever. Stop the tracker first, remove the
    stale device server, then start a clean tracker and wait for its HTTP port.

    A tracker that will not stop cleanly must NOT take the viewer down with it:
    we still wait for the listen port to free and relaunch, so stopping always
    implies reviving. The entrypoint watchdog is fenced off via a hold file for
    the duration of this recycle so it cannot race our stop/relaunch.

    Hosts without the optional phone viewer remain a safe no-op.
    """
    workdir = _env("REDROID_WS_SCRCPY_DIR", "/opt/ws-scrcpy")
    node = _env("REDROID_WS_SCRCPY_NODE", "/usr/local/bin/node16")
    entrypoint = _env("REDROID_WS_SCRCPY_ENTRYPOINT", "dist/index.js")
    log_path = _env("REDROID_WS_SCRCPY_LOG", "/var/log/ws-scrcpy.log")
    pid_file = _env("REDROID_WS_SCRCPY_PID_FILE", "/run/ws-scrcpy.pid")
    try:
        port = int(_env("REDROID_WS_SCRCPY_PORT", "8000"))
    except ValueError:
        logger.error("[redroid] invalid REDROID_WS_SCRCPY_PORT")
        return False

    if not os.path.isdir(workdir) or not os.path.isfile(node):
        logger.debug("[redroid] ws-scrcpy is not installed; viewer recycle skipped")
        return True

    hold_path = _write_ws_scrcpy_hold()
    try:
        return _recycle_ws_scrcpy_locked(
            serial, timeout, workdir, node, entrypoint, log_path, pid_file, port
        )
    finally:
        _clear_ws_scrcpy_hold(hold_path)


def _recycle_ws_scrcpy_locked(
    serial: str,
    timeout: float,
    workdir: str,
    node: str,
    entrypoint: str,
    log_path: str,
    pid_file: str,
    port: int,
) -> bool:
    stopped = _stop_ws_scrcpy_processes(node, entrypoint, workdir)
    if not stopped:
        # A tracker that will not die cleanly must not leave the viewer dead:
        # wait for the port to free, then fall through to the relaunch below
        # instead of aborting here (the old code bailed and left :8000 down).
        logger.warning(
            "[redroid] stale ws-scrcpy tracker did not stop cleanly; relaunching anyway"
        )
        if not _wait_port_free(port, timeout):
            logger.error(f"[redroid] port {port} still occupied; cannot relaunch ws-scrcpy")
            return False

    # Stop only the device process owned by ws-scrcpy, after its tracker has
    # exited, so a reconnect cannot race the stale server on tcp:8886.
    _run(
        [
            "adb",
            "-s",
            serial,
            "shell",
            "pkill",
            "-f",
            "com.genymobile.scrcpy.Server",
        ],
        timeout=15,
    )

    # The MobileWorld server itself runs under libtimeshift. The viewer must use
    # real host time, matching the entrypoint-launched process.
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("LD_PRELOAD", "TIMESHIFT_OFFSET_FILE")
    }
    env["WS_SCRCPY_PORT"] = str(port)
    try:
        with open(log_path, "ab", buffering=0) as log_file:
            process = subprocess.Popen(
                [node, entrypoint],
                cwd=workdir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        try:
            with open(pid_file, "w") as f:
                f.write(str(process.pid))
        except OSError as e:
            logger.warning(f"[redroid] could not write ws-scrcpy pidfile {pid_file}: {e}")
    except OSError as e:
        logger.error(f"[redroid] failed to start ws-scrcpy: {e}")
        return False

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            logger.error(f"[redroid] ws-scrcpy exited with code {process.returncode}")
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                logger.info(f"[redroid] recycled ws-scrcpy tracker (pid {process.pid})")
                return True
        except OSError:
            time.sleep(0.1)

    logger.error(f"[redroid] ws-scrcpy did not listen on port {port} within {timeout}s")
    try:
        process.terminate()
    except OSError:
        pass
    return False


def restart_zygote(serial: str) -> bool:
    if _env("REDROID_TIMESHIFT", "1") != "1":
        return True
    try:
        _run(
            ["adb", "-s", serial, "shell", "su", "0", "setprop", "ctl.restart", "zygote"],
            timeout=15,
        )
        time.sleep(4)
        ready = _wait_system_services_ready(serial)
        sdcard_ready = wait_for_sdcard_ready(serial)
        viewer_ready = recycle_ws_scrcpy(serial)
        logger.info(
            f"[redroid] restarted zygote to re-cache timeshift offset; "
            f"services_ready={ready} sdcard_ready={sdcard_ready} "
            f"viewer_ready={viewer_ready}"
        )
        if not viewer_ready:
            logger.warning("[redroid] Android recovered, but the phone viewer did not")
        return ready and sdcard_ready
    except Exception as e:
        logger.warning(f"[redroid] restart_zygote failed: {e}")
        return False


def disable_completed_setup_wizard(serial: str) -> bool:
    """Stop SetupWizard after the golden device has already been provisioned.

    The golden image occasionally leaves Google's SetupWizard in a retry loop.  It
    can consume a substantial fraction of a CPU even though the device is fully set
    up.  Disabling it is safe only when Android independently reports both setup
    completion flags.  If either flag is absent, unreadable, or not ``1``, leave the
    package untouched.

    The operation is deliberately best-effort: inability to inspect or disable the
    package must never make snapshot restoration fail.
    """
    if _env("REDROID_DISABLE_COMPLETED_SETUP_WIZARD", "1") != "1":
        return True

    try:
        completed = _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "settings",
                "get",
                "secure",
                "user_setup_complete",
            ],
            timeout=15,
        )
        provisioned = _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "settings",
                "get",
                "global",
                "device_provisioned",
            ],
            timeout=15,
        )
        flags_complete = (
            completed.returncode == 0
            and completed.stdout.strip() == "1"
            and provisioned.returncode == 0
            and provisioned.stdout.strip() == "1"
        )
        if not flags_complete:
            logger.info(
                "[redroid] preserving SetupWizard because Android setup is not confirmed complete"
            )
            return True

        disabled = _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "pm",
                "disable-user",
                "--user",
                "0",
                "com.google.android.setupwizard",
            ],
            timeout=20,
        )
        stopped = _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "am",
                "force-stop",
                "com.google.android.setupwizard",
            ],
            timeout=15,
        )
        if disabled.returncode == 0 and stopped.returncode == 0:
            logger.info("[redroid] disabled completed SetupWizard background loop")
            return True

        logger.warning(
            "[redroid] could not fully stop completed SetupWizard: "
            f"disable_rc={disabled.returncode} stop_rc={stopped.returncode}"
        )
        return False
    except Exception as exc:
        logger.warning(f"[redroid] SetupWizard stabilization skipped: {exc}")
        return False


def _ensure_adb_root_after_restore(container: str, serial: str) -> bool:
    """Require a verified root shell after all late boot and vold work.

    ``adb root`` restarts adbd. Give that restart a bounded stable/ready check
    before inspecting the shell identity; never claim success from its exit
    status alone.
    """

    deadline = time.monotonic() + 90
    for attempt in range(2):
        try:
            identity = _run_boot_probe(["adb", "-s", serial, "shell", "id", "-u"], deadline, 15)
            if identity.returncode == 0 and identity.stdout.strip() == "0":
                return True
            if attempt:
                break
            rooted = _run_boot_probe(["adb", "-s", serial, "root"], deadline, 30)
            if rooted.returncode != 0:
                logger.error("[redroid] final adb root command failed")
                return False
        except subprocess.TimeoutExpired:
            logger.error("[redroid] final adb root probe timed out")
            return False

        remaining = deadline - time.monotonic()
        if remaining <= 0 or not _wait_redroid_stable(
            container, serial, remaining, stable_seconds=5
        ):
            return False
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not _wait_system_services_ready(
            serial, timeout=remaining, stable_seconds=0
        ):
            return False
    logger.error("[redroid] final adb shell remains non-root after adb root")
    return False


def restore_golden_data(serial: str) -> bool:
    """Restore the golden ``/data`` baseline into the redroid container and reboot it.

    Returns True only after a usable baseline has been restored successfully. Snapshot
    loading is an isolation boundary between tasks, so a missing or unusable baseline
    must fail closed; otherwise task initialization could continue with another task's
    apps and data still present.
    """
    container = _env("REDROID_CONTAINER", "redroid14-sandbox")
    volume = _env("REDROID_DATA_VOLUME", "redroid14-gms-data")
    baseline = _env("REDROID_DATA_BASELINE", "/root/redroid-data.tgz")
    golden_dir = _env("REDROID_DATA_GOLDEN_DIR", "")
    boot_timeout = int(_env("REDROID_BOOT_TIMEOUT", "180"))

    try:
        golden_dir_ready = bool(
            golden_dir
            and os.path.isdir(golden_dir)
            and os.access(golden_dir, os.R_OK | os.X_OK)
            and os.listdir(golden_dir)
        )
        baseline_ready = bool(
            os.path.isfile(baseline)
            and os.access(baseline, os.R_OK)
            and os.path.getsize(baseline) > 0
        )
    except OSError as exc:
        logger.error(f"[redroid] cannot inspect golden /data restore source: {exc}")
        return False

    if not golden_dir_ready and not baseline_ready:
        logger.error(
            "[redroid] no usable golden /data restore source; refusing to continue "
            f"task initialization (baseline={baseline!r}, golden_dir={golden_dir!r})"
        )
        return False

    mountpoint = _safe_data_mountpoint(volume)
    if not mountpoint:
        return False

    logger.info(
        f"[redroid] snapshot-load -> restoring golden /data from {baseline} into {mountpoint}"
    )
    try:
        # 1. stop the container
        _run(["docker", "stop", "-t", "1", container], timeout=120, check=True)

        # 2. restore the volume to the golden baseline
        if golden_dir_ready:
            r = _run(["rsync", "-a", "--delete", f"{golden_dir}/", f"{mountpoint}/"], timeout=600)
            if r.returncode != 0:
                logger.error(
                    f"[redroid] rsync restore from {golden_dir} failed: {r.stderr.strip()}"
                )
                _start_redroid_container(container)
                return False
        else:
            wipe = _run(["find", mountpoint, "-mindepth", "1", "-delete"], timeout=300)
            if wipe.returncode != 0:
                logger.error(f"[redroid] failed to wipe {mountpoint}: {wipe.stderr.strip()}")
                _start_redroid_container(container)
                return False
            untar = _run(["tar", "xf", baseline, "-C", mountpoint], timeout=600)
            if untar.returncode != 0:
                logger.error(
                    f"[redroid] failed to restore baseline into {mountpoint}: {untar.stderr.strip()}"
                )
                _start_redroid_container(container)
                return False

        # 3. start the container and wait for Android to finish booting
        if not _start_redroid_container(container):
            return False
        if not _wait_redroid_stable(container, serial, boot_timeout):
            logger.error(
                f"[redroid] device {serial} did not reach a stable boot in {boot_timeout}s"
            )
            return False

        _run(["adb", "-s", serial, "root"], timeout=30)
        time.sleep(2)
        if ":" in serial:
            _run(["adb", "connect", serial], timeout=15)

        if not _wait_system_services_ready(serial):
            logger.error("[redroid] framework was not ready after golden restore; refusing seeding")
            return False
        if not wait_for_sdcard_ready(serial):
            logger.error("[redroid] storage was not ready after golden restore; refusing seeding")
            return False

        reapply_timeshift(serial)
        reseed_golden_sms(serial)

        # POST_NOTIFICATIONS is a runtime permission stored in /data/system
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "pm",
                "grant",
                "com.mobileworld.smsnotifier",
                "android.permission.POST_NOTIFICATIONS",
            ],
            timeout=15,
        )

        reseed_contact_nicknames(serial)
        reseed_launcher_shortcuts(serial)
        patch_vold_appfuse(serial)

        # The post-boot root/vold operations can briefly recycle adbd. Rebind to
        # the current container PID and require one final healthy interval before
        # task initialization sends its first HOME/APP_SWITCH events.
        # The delayed exit-129 can land just after the post-root/vold operations.
        # Five seconds was one second too short on the ARM Colima host, allowing
        # task initialization to continue with an ADB relay pinned to the dead PID.
        if not _wait_redroid_stable(container, serial, 90, stable_seconds=15):
            return False
        if not _wait_system_services_ready(serial, timeout=90):
            return False

        # Run this last: later package/launcher stabilization can cause Android
        # to reconcile package enabled states after an early disable command.
        disable_completed_setup_wizard(serial)

        # vold / late container recovery can recycle adbd after the earlier
        # `adb root`. Task evidence readers need access to app-private data;
        # a healthy framework under uid=2000 is not sufficient readiness.
        if not _ensure_adb_root_after_restore(container, serial):
            logger.error("[redroid] adb root was not available after golden restore")
            return False

        logger.info("[redroid] golden /data restored, device rebooted, adb root re-asserted")
        return True
    except subprocess.TimeoutExpired as e:
        logger.error(f"[redroid] timeout during /data restore: {e}")
        return False
    except subprocess.CalledProcessError as e:
        logger.error(
            f"[redroid] command failed during /data restore: {e} :: {(e.stderr or '').strip()}"
        )
        return False
    except Exception as e:
        logger.error(f"[redroid] unexpected error during /data restore: {e}")
        return False


# --- Contact nickname reseed --------------------------------------------------
_CONTACT_NICKNAME_SEEDS = [("Robert Pattinson", "rainbow123")]
_CONTACTS_DATA_URI = "content://com.android.contacts/data"
_NICKNAME_MIME = "vnd.android.cursor.item/nickname"


def _contacts_query(serial: str, uri: str, projection: str):
    return (
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "content",
                "query",
                "--uri",
                uri,
                "--projection",
                projection,
            ],
            timeout=25,
        ).stdout
        or ""
    )


def _contact_raw_id(serial: str, display_name: str) -> str | None:
    out = _contacts_query(serial, "content://com.android.contacts/raw_contacts", "_id:display_name")
    for line in out.splitlines():
        if f"display_name={display_name}" in line:
            m = re.search(r"_id=(\d+)", line)
            if m:
                return m.group(1)
    return None


def reseed_contact_nicknames(serial: str) -> None:
    """Idempotently re-apply golden contact nicknames via the contacts provider."""
    data = _contacts_query(serial, _CONTACTS_DATA_URI, "display_name:mimetype:data1")
    for display_name, nickname in _CONTACT_NICKNAME_SEEDS:
        try:
            if any(
                f"display_name={display_name}" in ln
                and "item/nickname" in ln
                and f"data1={nickname}" in ln
                for ln in data.splitlines()
            ):
                continue  # already present
            rid = _contact_raw_id(serial, display_name)
            if not rid:
                logger.warning(f"[redroid] nickname reseed: contact {display_name!r} not found")
                continue
            _run(
                [
                    "adb",
                    "-s",
                    serial,
                    "shell",
                    "content",
                    "insert",
                    "--uri",
                    _CONTACTS_DATA_URI,
                    "--bind",
                    f"raw_contact_id:i:{rid}",
                    "--bind",
                    f"mimetype:s:{_NICKNAME_MIME}",
                    "--bind",
                    f"data1:s:{nickname}",
                ],
                timeout=20,
            )
            logger.info(f"[redroid] reseeded nickname for {display_name!r}: {nickname}")
        except Exception as e:
            logger.warning(f"[redroid] nickname reseed failed for {display_name!r}: {e}")


# --- Launcher3 home-screen shortcuts -----------------------------------------
_LAUNCHER_PACKAGE = "com.android.launcher3"
_LAUNCHER_DB_DIR = f"/data/data/{_LAUNCHER_PACKAGE}/databases"
_LAUNCHER_DB_NAMES = ("launcher.db", "launcher_6_by_5.db")
_LAUNCHER_SHORTCUTS = (
    (
        "Taodian",
        "com.testmall.app/io.dcloud.PandoraEntry",
        2,
        2,
    ),
    (
        "Firefox",
        "org.mozilla.firefox/.App",
        3,
        2,
    ),
)


def _launcher_shortcut_sql() -> str:
    statements = ["PRAGMA busy_timeout=5000;", "BEGIN IMMEDIATE;"]
    for title, component, cell_x, cell_y in _LAUNCHER_SHORTCUTS:
        intent = (
            "#Intent;action=android.intent.action.MAIN;"
            "category=android.intent.category.LAUNCHER;"
            "launchFlags=0x10200000;"
            f"component={component};end"
        )
        statements.append(
            """
            INSERT INTO favorites (
                _id, title, intent, container, screen, cellX, cellY,
                spanX, spanY, itemType, appWidgetId, modified, restored,
                profileId, rank, options, appWidgetSource
            )
            SELECT
                (SELECT COALESCE(MAX(_id), 0) + 1 FROM favorites),
                {title}, {intent}, -100, 0, {cell_x}, {cell_y},
                1, 1, 0, -1, 0, 0, 0, 0, 0, -1
            WHERE NOT EXISTS (
                SELECT 1 FROM favorites
                WHERE itemType = 0 AND intent LIKE {component_match}
            )
            AND NOT EXISTS (
                SELECT 1 FROM favorites
                WHERE container = -100 AND screen = 0
                  AND cellX = {cell_x} AND cellY = {cell_y}
            );
            """.format(
                title=_sql_str(title),
                intent=_sql_str(intent),
                component_match=_sql_str(f"%component={component};%"),
                cell_x=cell_x,
                cell_y=cell_y,
            )
        )
    statements.append("COMMIT;")
    return "\n".join(statements)


def reseed_launcher_shortcuts(serial: str) -> bool:
    """Idempotently pin Taodian and Firefox to the Launcher3 home screen.

    The ARM golden ``/data`` snapshot predates these two workspace entries even
    though both APKs are installed. Apply the small Launcher3 DB migration on
    initial container boot and after every golden-data restore so the visible
    workspace remains aligned with the emulator baseline.
    """
    try:
        _run(
            ["adb", "-s", serial, "shell", "am", "force-stop", _LAUNCHER_PACKAGE],
            timeout=15,
        )
        seeded_dbs: list[str] = []
        for db_name in _LAUNCHER_DB_NAMES:
            db_path = f"{_LAUNCHER_DB_DIR}/{db_name}"
            exists = _run(
                ["adb", "-s", serial, "shell", "test", "-f", db_path],
                timeout=10,
            )
            if exists.returncode != 0:
                continue
            result = _device_sqlite(serial, db_path, _launcher_shortcut_sql())
            if result.returncode != 0:
                logger.warning(
                    f"[redroid] Launcher3 shortcut reseed failed for {db_name}: "
                    f"{result.stderr.strip()}"
                )
                continue
            seeded_dbs.append(db_name)

        if not seeded_dbs:
            logger.warning("[redroid] Launcher3 shortcut reseed found no writable database")
            return False

        # A root sqlite client may briefly create journal/WAL sidecars. Restore
        # ownership/context before Launcher3 opens the databases again.
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "su",
                "0",
                "sh",
                "-c",
                f"owner=$(stat -c '%u:%g' {_LAUNCHER_DB_DIR}/launcher.db); "
                f"chown $owner {_LAUNCHER_DB_DIR}/launcher*.db* 2>/dev/null || true; "
                f"restorecon -RF {_LAUNCHER_DB_DIR} 2>/dev/null || true",
            ],
            timeout=20,
        )
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "am",
                "start",
                "-W",
                "-a",
                "android.intent.action.MAIN",
                "-c",
                "android.intent.category.HOME",
            ],
            timeout=30,
        )
        logger.info(
            "[redroid] Launcher3 home-screen shortcuts ready: "
            f"Taodian + Firefox ({', '.join(seeded_dbs)})"
        )
        return True
    except Exception as e:
        logger.warning(f"[redroid] Launcher3 shortcut reseed failed: {e}")
        return False


def _launcher_intent(component: str) -> str:
    return (
        "#Intent;action=android.intent.action.MAIN;"
        "category=android.intent.category.LAUNCHER;"
        "launchFlags=0x10200000;"
        f"component={component};end"
    )


def _apply_launcher_sql(serial: str, sql: str) -> bool:
    """Apply one Launcher3 DB mutation and restore HOME."""

    try:
        _run(
            ["adb", "-s", serial, "shell", "am", "force-stop", _LAUNCHER_PACKAGE],
            timeout=15,
        )
        changed_dbs: list[str] = []
        for db_name in _LAUNCHER_DB_NAMES:
            db_path = f"{_LAUNCHER_DB_DIR}/{db_name}"
            exists = _run(
                ["adb", "-s", serial, "shell", "test", "-f", db_path],
                timeout=10,
            )
            if exists.returncode != 0:
                continue
            result = _device_sqlite(serial, db_path, sql)
            if result.returncode != 0:
                logger.warning(
                    f"[redroid] Launcher3 mutation failed for {db_name}: "
                    f"{result.stderr.strip()}"
                )
                continue
            changed_dbs.append(db_name)
        if not changed_dbs:
            return False
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "su",
                "0",
                "sh",
                "-c",
                f"owner=$(stat -c '%u:%g' {_LAUNCHER_DB_DIR}/launcher.db); "
                f"chown $owner {_LAUNCHER_DB_DIR}/launcher*.db* 2>/dev/null || true; "
                f"restorecon -RF {_LAUNCHER_DB_DIR} 2>/dev/null || true",
            ],
            timeout=20,
        )
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                "am",
                "start",
                "-W",
                "-a",
                "android.intent.action.MAIN",
                "-c",
                "android.intent.category.HOME",
            ],
            timeout=30,
        )
        return True
    except Exception as exc:
        logger.warning(f"[redroid] Launcher3 mutation failed: {exc}")
        return False


def pin_launcher_shortcut(
    serial: str,
    title: str,
    component: str,
    *,
    preferred_cells: tuple[tuple[int, int], ...] = (
        (4, 2),
        (5, 2),
        (0, 3),
        (1, 3),
        (2, 3),
        (3, 3),
    ),
) -> bool:
    """Idempotently pin one launcher shortcut to the first free preferred cell."""

    intent = _launcher_intent(component)
    statements = ["PRAGMA busy_timeout=5000;", "BEGIN IMMEDIATE;"]
    for cell_x, cell_y in preferred_cells:
        statements.append(
            """
            INSERT INTO favorites (
                _id, title, intent, container, screen, cellX, cellY,
                spanX, spanY, itemType, appWidgetId, modified, restored,
                profileId, rank, options, appWidgetSource
            )
            SELECT
                (SELECT COALESCE(MAX(_id), 0) + 1 FROM favorites),
                {title}, {intent}, -100, 0, {cell_x}, {cell_y},
                1, 1, 0, -1, 0, 0, 0, 0, 0, -1
            WHERE NOT EXISTS (
                SELECT 1 FROM favorites
                WHERE itemType = 0 AND intent LIKE {component_match}
            )
            AND NOT EXISTS (
                SELECT 1 FROM favorites
                WHERE container = -100 AND screen = 0
                  AND cellX = {cell_x} AND cellY = {cell_y}
            );
            """.format(
                title=_sql_str(title),
                intent=_sql_str(intent),
                component_match=_sql_str(f"%component={component};%"),
                cell_x=cell_x,
                cell_y=cell_y,
            )
        )
    statements.append("COMMIT;")
    return _apply_launcher_sql(serial, "\n".join(statements))


def unpin_launcher_shortcut(serial: str, component: str) -> bool:
    """Remove one task-owned launcher shortcut by exact component match."""

    sql = "\n".join(
        [
            "PRAGMA busy_timeout=5000;",
            "BEGIN IMMEDIATE;",
            "DELETE FROM favorites WHERE itemType = 0 AND intent LIKE "
            + _sql_str(f"%component={component};%")
            + ";",
            "COMMIT;",
        ]
    )
    return _apply_launcher_sql(serial, sql)


# --- vold AppFuse patch -------------------------------------------------------
_VOLD_PATH = "/system/bin/vold"
_VOLD_APPFUSE_NEEDLE = b'group_id=0,context="u:object_r:app_fuse_file:s0"'


def _vold_appfuse_patched(serial: str) -> bool | None:
    r = _run(
        ["adb", "-s", serial, "shell", f"strings {_VOLD_PATH} | grep -c 'group_id=0,context='"],
        timeout=30,
    )
    if r.returncode not in (0, 1):
        return None
    out = (r.stdout or "").strip()
    return int(out) == 0 if out.isdigit() else None


def patch_vold_appfuse(serial: str) -> bool:
    already = _vold_appfuse_patched(serial)
    if already is True:
        return True
    if already is None:
        logger.warning("[redroid] vold appfuse: could not read vold; skipping patch")
        return False
    try:
        import tempfile

        _run(["adb", "-s", serial, "shell", "mount", "-o", "rw,remount", "/"], timeout=15)
        with tempfile.TemporaryDirectory() as td:
            local = os.path.join(td, "vold")
            if _run(["adb", "-s", serial, "pull", _VOLD_PATH, local], timeout=60).returncode != 0:
                logger.warning("[redroid] vold appfuse: pull failed; skipping patch")
                return False
            with open(local, "rb") as fh:
                data = bytearray(fh.read())
            i = data.find(_VOLD_APPFUSE_NEEDLE)
            if i < 0:
                logger.warning("[redroid] vold appfuse: option string not found; skipping patch")
                return False
            comma = i + len(b"group_id=0")
            if data[comma] != 0x2C:
                logger.warning("[redroid] vold appfuse: unexpected byte at patch offset; skipping")
                return False
            data[comma] = 0x00
            with open(local, "wb") as fh:
                fh.write(data)
            staged = "/system/bin/.vold.affix.new"
            if _run(["adb", "-s", serial, "push", local, staged], timeout=60).returncode != 0:
                logger.warning("[redroid] vold appfuse: push failed; skipping patch")
                return False
        _run(["adb", "-s", serial, "shell", "chmod", "0755", staged], timeout=15)
        _run(["adb", "-s", serial, "shell", "chown", "0:2000", staged], timeout=15)
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                f"[ -f {_VOLD_PATH}.affix.orig ] || cp -a {_VOLD_PATH} {_VOLD_PATH}.affix.orig",
            ],
            timeout=20,
        )
        if (
            _run(["adb", "-s", serial, "shell", "mv", staged, _VOLD_PATH], timeout=15).returncode
            != 0
        ):
            logger.warning("[redroid] vold appfuse: mv over vold failed; skipping patch")
            return False
        _run(["adb", "-s", serial, "shell", "kill $(pidof vold)"], timeout=15)
        for _ in range(10):
            time.sleep(1)
            if (
                _run(["adb", "-s", serial, "shell", "getprop", "init.svc.vold"], timeout=10).stdout
                or ""
            ).strip() == "running":
                break

        ok = _vold_appfuse_patched(serial) is True
        logger.info(f"[redroid] vold appfuse patched (context= stripped, vold restarted); ok={ok}")
        return ok
    except Exception as e:
        logger.warning(f"[redroid] vold appfuse patch failed: {e}")
        return False


# --- Mattermost guest-app sync ------------------------------------------------
_MM_APP_PKG = "com.mattermost.rnbeta"
_MM_GUEST_SERVER_URL = "http://10.0.2.2:8065"


def _mm_app_db_path() -> str:
    name = base64.b64encode(_MM_GUEST_SERVER_URL.encode()).decode()
    return f"/data/data/{_MM_APP_PKG}/files/databases/{name}.db"


def _mm_my_channel_count(serial: str) -> int:
    r = _device_sqlite(serial, _mm_app_db_path(), "SELECT count(*) FROM MyChannel;", timeout=20)
    try:
        return int((r.stdout or "").strip())
    except ValueError:
        return -1


def sync_mattermost_app(serial: str, timeout: int = 90) -> bool:
    db = _mm_app_db_path()
    if _run(["adb", "-s", serial, "shell", "test", "-f", db]).returncode != 0:
        logger.warning("[redroid] mattermost app DB not found; skipping app sync")
        return False

    _run(["adb", "-s", serial, "shell", "am", "force-stop", _MM_APP_PKG], timeout=30)
    _run(["adb", "-s", serial, "logcat", "-c"], timeout=15)
    _run(
        ["adb", "-s", serial, "shell", "am", "start", "-n", f"{_MM_APP_PKG}/.MainActivity"],
        timeout=30,
    )

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(3)
        out = _run(["adb", "-s", serial, "logcat", "-d"], timeout=20).stdout or ""
        if "WEBSOCKET RECONNECT MODELS BATCHING" in out:
            time.sleep(3)
            logger.info(
                f"[redroid] mattermost app synced (MyChannel={_mm_my_channel_count(serial)})"
            )
            return True
    logger.warning("[redroid] mattermost app reconnect-sync not observed within timeout")
    return False


def set_host_clock(date_str: str, realtime: bool = False) -> bool:
    if _env("REDROID_SET_HOST_CLOCK", "1").strip().lower() not in ("1", "true", "yes", "on"):
        return True
    try:
        if realtime:
            r = _run(["timedatectl", "set-ntp", "true"], timeout=30)
            logger.info("[redroid] re-enabled NTP (real-time frame for time-sync task)")
            return r.returncode == 0
        ts = f"{date_str} 12:00:00"
        _run(["timedatectl", "set-ntp", "false"], timeout=30)
        r = _run(["date", "-u", "-s", ts], timeout=30)
        if r.returncode != 0:
            r = _run(["timedatectl", "set-time", ts], timeout=30)
        if r.returncode != 0:
            logger.error(f"[redroid] failed to set host clock to {ts} UTC: {r.stderr.strip()}")
            return False
        logger.info(f"[redroid] host clock pinned to {ts} UTC (benchmark reference frame)")
        return True
    except Exception as e:
        logger.error(f"[redroid] set_host_clock failed: {e}")
        return False


# --- simulated inbound SMS -------------------------------------------------
_SMS_PROVIDER_DB = _env(
    "REDROID_SMS_PROVIDER_DB",
    "/data/user_de/0/com.android.providers.telephony/databases/mmssms.db",
)
_SMS_FOSSIFY_PKG = _env("REDROID_SMS_FOSSIFY_PKG", "org.fossify.messages")
_SMS_FOSSIFY_DB = _env(
    "REDROID_SMS_FOSSIFY_DB",
    "/data/data/org.fossify.messages/databases/conversations.db",
)
_GOLDEN_SMS_PROVIDER_SQL = _env(
    "REDROID_GOLDEN_SMS_SQL", "/root/redroid_assets/golden/provider_sms_golden.sql"
)
_GOLDEN_FOSSIFY_DB = _env(
    "REDROID_GOLDEN_FOSSIFY_DB", "/root/redroid_assets/golden/conversations_golden.db"
)


def _resolve_thread_id(serial: str, sender: str) -> int | None:
    r = _run(
        [
            "adb",
            "-s",
            serial,
            "shell",
            "content",
            "query",
            "--uri",
            f"content://mms-sms/threadID?recipient={sender}",
        ],
        timeout=30,
    )
    m = re.search(r"_id=(\d+)", (r.stdout or "") + (r.stderr or ""))
    return int(m.group(1)) if m else None


def inject_inbound_sms(serial: str, sender: str, message: str) -> tuple[bool, str]:
    tid = _resolve_thread_id(serial, sender)
    if tid is None:
        return False, "could not resolve/create telephony thread_id for sender"

    ts_ms = int(time.time() * 1000)
    ts_s = ts_ms // 1000

    prov_sql = (
        "INSERT INTO sms (thread_id,address,date,date_sent,read,type,body,seen,sub_id) "
        f"VALUES ({tid},{_sql_str(sender)},{ts_ms},{ts_ms},0,1,{_sql_str(message)},0,-1);\n"
        "SELECT last_insert_rowid();\n"
    )
    r = _device_sqlite(serial, _SMS_PROVIDER_DB, prov_sql)
    ids = re.findall(r"\d+", r.stdout or "")
    if r.returncode != 0 or not ids:
        return False, f"provider write failed: {(r.stderr or r.stdout).strip()[:200]}"
    sms_id = int(ids[-1])

    have_fossify = (
        _run(["adb", "-s", serial, "shell", "test", "-f", _SMS_FOSSIFY_DB]).returncode == 0
    )
    if not have_fossify:
        logger.warning(
            f"[redroid] {_SMS_FOSSIFY_DB} missing; SMS landed in the provider only "
            "(it may not show in the Messages UI)."
        )
        return True, f"provider-only (thread {tid}, sms _id {sms_id})"

    participants = json.dumps(
        [
            {
                "anniversaries": [],
                "birthdays": [],
                "contactId": 0,
                "name": sender,
                "phoneNumbers": [
                    {
                        "isPrimary": False,
                        "label": "",
                        "normalizedNumber": sender,
                        "type": 0,
                        "value": sender,
                    }
                ],
                "photoUri": "",
                "rawId": 0,
            }
        ],
        ensure_ascii=False,
    )
    foss_sql = (
        "INSERT OR REPLACE INTO messages "
        "(id,body,type,status,participants,date,read,thread_id,is_mms,attachment,"
        "sender_phone_number,sender_name,sender_photo_uri,subscription_id,is_scheduled) "
        f"VALUES ({sms_id},{_sql_str(message)},1,-1,{_sql_str(participants)},{ts_s},0,"
        f"{tid},0,'null',{_sql_str(sender)},{_sql_str(sender)},'',-1,0);\n"
        "INSERT INTO conversations "
        "(thread_id,snippet,date,read,title,photo_uri,is_group_conversation,phone_number,"
        "is_scheduled,uses_custom_title,archived,unread_count) "
        f"VALUES ({tid},{_sql_str(message)},{ts_s},0,{_sql_str(sender)},'',0,"
        f"{_sql_str(sender)},0,0,0,1) "
        f"ON CONFLICT(thread_id) DO UPDATE SET snippet={_sql_str(message)},date={ts_s},"
        "read=0,unread_count=unread_count+1;\n"
    )
    r = _device_sqlite(serial, _SMS_FOSSIFY_DB, foss_sql)
    if r.returncode != 0:
        return False, f"fossify cache write failed: {(r.stderr or r.stdout).strip()[:200]}"

    try:
        dev_cmd = (
            "am broadcast -f 32 -a com.mobileworld.smsnotifier.SHOW "
            "-n com.mobileworld.smsnotifier/.NotifyReceiver "
            f"--es sender {shlex.quote(sender)} --es body {shlex.quote(message)}"
        )
        _run(["adb", "-s", serial, "shell", dev_cmd], timeout=15)
    except Exception as e:
        logger.warning(f"[redroid] SMS notification broadcast failed (non-fatal): {e}")

    logger.info(f"[redroid] injected inbound SMS from {sender!r} (thread {tid}, sms _id {sms_id})")
    return True, f"thread {tid}, sms _id {sms_id}"


def reseed_golden_sms(serial: str) -> bool:
    if not (os.path.exists(_GOLDEN_SMS_PROVIDER_SQL) and os.path.exists(_GOLDEN_FOSSIFY_DB)):
        logger.info("[redroid] golden SMS fixtures absent; skipping SMS reseed")
        return True
    try:
        with open(_GOLDEN_SMS_PROVIDER_SQL) as f:
            prov_sql = f.read()
        prov_sql = prov_sql.replace("INSERT INTO", "INSERT OR REPLACE INTO")
        r = _device_sqlite(serial, _SMS_PROVIDER_DB, prov_sql, timeout=60)
        if r.returncode != 0 and (r.stderr or "").strip():
            logger.warning(f"[redroid] provider SMS reseed warnings: {r.stderr.strip()[:200]}")

        _run(["adb", "-s", serial, "shell", "am", "force-stop", _SMS_FOSSIFY_PKG], timeout=30)
        fuid = (
            _run(
                ["adb", "-s", serial, "shell", "stat", "-c", "%u", f"/data/data/{_SMS_FOSSIFY_PKG}"]
            ).stdout.strip()
            or "0"
        )
        fdir = f"/data/data/{_SMS_FOSSIFY_PKG}/databases"
        _run(
            [
                "adb",
                "-s",
                serial,
                "push",
                _GOLDEN_FOSSIFY_DB,
                "/data/local/tmp/conversations_golden.db",
            ],
            timeout=60,
        )
        _run(
            [
                "adb",
                "-s",
                serial,
                "shell",
                f"mkdir -p {fdir}; cp /data/local/tmp/conversations_golden.db {fdir}/conversations.db; "
                f"rm -f {fdir}/conversations.db-wal {fdir}/conversations.db-shm; "
                f"chown {fuid}:{fuid} {fdir}/conversations.db; chmod 660 {fdir}/conversations.db; "
                f"rm -f /data/local/tmp/conversations_golden.db",
            ],
            timeout=30,
        )
        logger.info("[redroid] re-seeded golden SMS (provider + Fossify) after restore")
        return True
    except Exception as e:
        logger.error(f"[redroid] reseed_golden_sms failed: {e}")
        return False


def capture_golden_data() -> bool:
    container = _env("REDROID_CONTAINER", "redroid14-sandbox")
    volume = _env("REDROID_DATA_VOLUME", "redroid14-gms-data")
    baseline = _env("REDROID_DATA_BASELINE", "/root/redroid-data.tgz")
    mountpoint = _safe_data_mountpoint(volume)
    if not mountpoint:
        return False
    try:
        _run(["docker", "stop", container], timeout=120, check=True)
        r = _run(["tar", "czf", baseline, "-C", mountpoint, "."], timeout=1200)
        if not _start_redroid_container(container):
            return False
        if r.returncode != 0:
            logger.error(f"[redroid] failed to capture baseline: {r.stderr.strip()}")
            return False
        logger.info(f"[redroid] captured golden /data baseline -> {baseline}")
        return True
    except Exception as e:
        logger.error(f"[redroid] capture_golden_data failed: {e}")
        return False
