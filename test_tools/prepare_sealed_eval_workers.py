"""Prepare three independent redroid workers using existing runtime APIs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from mobile_world.core.api.env import (
    get_dev_mounts,
    get_image_runtime_volumes,
    get_redroid_dev_overrides,
    is_port_available,
)
from mobile_world.core.subcommands.env import _ensure_macos_redroid_binderfs
from mobile_world.runtime.utils.docker import build_run_command

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "ghcr.io/tongyi-mai/mobile_world:v1-redroid"


def run(command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def wait_ready(worker, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(worker["backend"] + "/health", timeout=5) as response:
                if json.load(response).get("ok"):
                    return
        except (URLError, TimeoutError, OSError, ValueError):
            pass
        status = run(["docker", "inspect", "--format", "{{.State.Running}}", worker["name"]])
        if status != "true":
            raise RuntimeError(f"Worker stopped: {worker['name']}; inspect docker logs")
        time.sleep(3)
    raise RuntimeError(f"Worker did not become ready: {worker['name']}; inspect docker logs")


def ensure_worker(index, env_file, image):
    worker = {
        "name": f"mw_sealed_{index}",
        "backend": f"http://127.0.0.1:{6814 + index}",
        "viewer": f"http://127.0.0.1:{7874 + index}",
        "adb_port": 5574 + index,
        "cpus": 2,
        "memory": "3g",
    }
    existing = subprocess.run(
        ["docker", "inspect", worker["name"]], capture_output=True, text=True, check=False
    )
    if existing.returncode == 0:
        state = json.loads(existing.stdout)[0]
        mounts = {entry["Destination"]: entry["Source"] for entry in state["Mounts"]}
        if (
            not state["State"]["Running"]
            or state["Config"]["Image"] != image
            or mounts.get("/app/service/src") != str(ROOT / "src")
            or mounts.get("/app/service/.env") != str(env_file)
        ):
            raise RuntimeError(f"Existing worker has incompatible configuration: {worker['name']}")
        print(f"Reusing {worker['name']}", flush=True)
        return worker
    ports = [(6814 + index, 6800), (7874 + index, 7860), (5800 + index, 5800), (5574 + index, 5556)]
    if any(not is_port_available(host) for host, _ in ports):
        raise RuntimeError(f"A required port is already in use for {worker['name']}")
    volumes = get_image_runtime_volumes(image, worker["name"], ensure=True)
    volumes.extend(get_redroid_dev_overrides(ROOT / "src"))
    volumes.extend(get_dev_mounts(ROOT / "src"))
    volumes.append((str(env_file), "/app/service/.env:ro"))
    command = build_run_command(
        name=worker["name"],
        image=image,
        port_mappings=ports,
        volumes=volumes,
        env_vars={
            "USER_AGENT_MODEL": "gemini-3.7-flash",
            "USER_AGENT_BASE_URL": os.environ.get(
                "USER_AGENT_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
            ),
            "REDROID_FPS": "10",
        },
        cpus=2,
        memory="3g",
        remove=False,
    )
    print(f"Launching {worker['name']}: {worker['backend']}", flush=True)
    run(command)
    return worker


def relay_healthy(url):
    try:
        with urlopen(url, timeout=3) as response:
            return json.load(response).get("kind") == "sealed-user-relay"
    except (URLError, TimeoutError, OSError, ValueError):
        return False


def ensure_user_relay(env_file):
    if sys.platform != "darwin":
        raise RuntimeError("The host relay uses Colima; use --user-transport direct on other hosts")
    if not relay_healthy("http://127.0.0.1:6817/health"):
        log_path = ROOT / "artifacts/sealed_native/user-relay.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("ab") as log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    str(ROOT / "test_tools/serve_sealed_user.py"),
                    "--env-file",
                    str(env_file),
                ],
                cwd=ROOT,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        for attempt in range(30):
            if relay_healthy("http://127.0.0.1:6817/health"):
                break
            if process.poll() is not None:
                raise RuntimeError(f"User relay failed; inspect {log_path}")
            time.sleep(0.2)
        else:
            raise RuntimeError(f"User relay did not start; inspect {log_path}")
    probe = subprocess.run(
        ["colima", "ssh", "--", "curl", "-fsS", "--max-time", "3", "http://172.17.0.1:6817/health"],
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        config = Path.home() / ".colima/_lima/colima/ssh.config"
        run(
            [
                "ssh",
                "-F",
                str(config),
                "-o",
                "ExitOnForwardFailure=yes",
                "-N",
                "-R",
                "127.0.0.1:16817:127.0.0.1:6817",
                "lima-colima",
            ]
        )
        run(
            [
                "colima",
                "ssh",
                "--",
                "sh",
                "-c",
                "nohup socat TCP4-LISTEN:6817,bind=172.17.0.1,reuseaddr,fork "
                "TCP4:127.0.0.1:16817 > /tmp/mw-user-relay-socat.log 2>&1 < /dev/null &",
            ]
        )
    return "http://172.17.0.1:6817/v1"


def configure_user_transport(worker, relay_url):
    with urlopen(worker["backend"] + "/task/active", timeout=10) as response:
        state = json.load(response)
    if state["active"] or state["cleanup_required"]:
        raise RuntimeError(f"Cannot configure a busy worker: {worker['name']}")
    run(
        [
            "docker",
            "exec",
            worker["name"],
            ".venv/bin/python",
            "-c",
            "from pathlib import Path; path=Path('/etc/hosts'); "
            "path.write_text('\\n'.join(line for line in path.read_text().splitlines() "
            "if '# mw-sealed-user-endpoint' not in line)+'\\n')",
        ]
    )
    if relay_url:
        code = (
            "import json,urllib.request,sys; "
            "data=json.load(urllib.request.urlopen(sys.argv[1],timeout=5)); "
            "assert data['kind']=='sealed-user-relay'"
        )
        run(
            [
                "docker",
                "exec",
                worker["name"],
                ".venv/bin/python",
                "-c",
                code,
                relay_url.removesuffix("/v1") + "/health",
            ]
        )
    process_pattern = "^/app/service/.venv/bin/python (/app/service/)?[.]venv/bin/mobile-world server --port 6800$"
    subprocess.run(
        [
            "docker",
            "exec",
            worker["name"],
            "pkill",
            "-TERM",
            "-f",
            process_pattern,
        ],
        check=False,
        capture_output=True,
    )
    for attempt in range(50):
        remaining = subprocess.run(
            ["docker", "exec", worker["name"], "pgrep", "-f", process_pattern],
            capture_output=True,
            check=False,
        )
        if remaining.returncode == 1:
            break
        time.sleep(0.2)
    else:
        raise RuntimeError(f"Previous backend did not stop: {worker['name']}")
    run(
        [
            "docker",
            "exec",
            "-d",
            "-w",
            "/app/service",
            "-e",
            "LD_PRELOAD=/usr/local/lib/libtimeshift.so",
            "-e",
            "TIMESHIFT_OFFSET_FILE=/run/timeshift_offset",
            "-e",
            "SEALED_USER_RELAY_URL=" + relay_url,
            worker["name"],
            "sh",
            "-c",
            "exec /app/service/.venv/bin/mobile-world server --port 6800 >> /var/log/server.log 2>&1",
        ]
    )
    wait_ready(worker, 60)
    verify = """
from pathlib import Path
import sys

matches = []
for process in Path('/proc').iterdir():
    if not process.name.isdigit():
        continue
    try:
        command = (process / 'cmdline').read_bytes().split(b'\\0')
        if len(command) < 5 or not command[1].endswith(b'/mobile-world'):
            continue
        if command[2:5] != [b'server', b'--port', b'6800']:
            continue
        environment = (process / 'environ').read_bytes().split(b'\\0')
        matches.append(('SEALED_USER_RELAY_URL=' + sys.argv[1]).encode() in environment)
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
assert matches == [True], 'The running backend has not loaded the requested user transport'
"""
    run(["docker", "exec", worker["name"], ".venv/bin/python", "-c", verify, relay_url])
    worker["user_relay_url"] = relay_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--image", default=IMAGE)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--user-transport", choices=("relay", "direct"), default="relay")
    args = parser.parse_args()
    env_file = args.env_file.expanduser().resolve(strict=True)
    capacity = json.loads(
        run(["docker", "info", "--format", '{"cpus":{{.NCPU}},"memory":{{.MemTotal}}}'])
    )
    if capacity["cpus"] < 6 or capacity["memory"] < 10 * 1024**3:
        raise SystemExit("Resize Colima to 8 CPUs / 12 GiB before preparing three workers")
    if sys.platform == "darwin" and not _ensure_macos_redroid_binderfs():
        raise SystemExit("Unable to prepare host binderfs")
    workers = [ensure_worker(index, env_file, args.image) for index in range(3)]
    relay_url = ensure_user_relay(env_file) if args.user_transport == "relay" else ""
    for worker in workers:
        print(f"Waiting for {worker['name']} to boot...", flush=True)
        wait_ready(worker, args.timeout)
        configure_user_transport(worker, relay_url)
        print(f"Ready: {worker['name']}", flush=True)
    output = ROOT / "artifacts/sealed_native/workers.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(workers, indent=2) + "\n", encoding="utf-8")
    print("Backends: " + ",".join(worker["backend"] for worker in workers), flush=True)


if __name__ == "__main__":
    main()
