"""Tests for bounded host resource use when launching MobileWorld environments."""

import math
from pathlib import Path
from subprocess import CompletedProcess

import pytest
from pydantic import ValidationError

from mobile_world.core.api import env as env_api
from mobile_world.runtime.utils.docker import build_run_command
from mobile_world.runtime.utils.models import ContainerConfig


def test_build_run_command_includes_resource_limits() -> None:
    command = build_run_command(
        name="mwsafety_0",
        image="example.invalid/mobile-world:test",
        cpus=2.5,
        memory="5g",
    )

    assert command[:10] == [
        "docker",
        "run",
        "--rm",
        "--privileged",
        "--cpus",
        "2.5",
        "--memory",
        "5g",
        "--name",
        "mwsafety_0",
    ]


def test_build_run_command_keeps_unlimited_legacy_default() -> None:
    command = build_run_command(
        name="mobile_world_env_0",
        image="example.invalid/mobile-world:test",
    )

    assert "--cpus" not in command
    assert "--memory" not in command


def test_redroid_dev_launch_mounts_runtime_tuning_files(monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    commands: list[list[str]] = []
    monkeypatch.setattr(
        env_api,
        "get_image_runtime_volumes",
        lambda *_args, **_kwargs: [("/host/binder", "/dev/binder")],
    )

    def fake_run(command: list[str]) -> CompletedProcess:
        commands.append(command)
        return CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(env_api, "run_command", fake_run)
    config = ContainerConfig(
        name="mwsafety_0",
        backend_port=6800,
        viewer_port=7860,
        vnc_port=5800,
        dev_src_path=repo_root / "src",
        cpus=2.5,
        memory="5g",
    )

    result = env_api.launch_container(config, wait_ready=False)

    assert result.success
    command = commands[0]
    expected_mounts = {
        f"{repo_root / 'docker/entrypoint.redroid.sh'}:/usr/local/bin/entrypoint.sh:ro",
        f"{repo_root / 'docker/redroid/recreate_redroid.sh'}:/opt/redroid/recreate_redroid.sh:ro",
        (
            f"{repo_root / 'docker/redroid_assets/phone-page-src/index.html'}:"
            "/opt/ws-scrcpy/dist/public/index.html:ro"
        ),
        f"{repo_root / 'src'}:/app/service/src",
        (f"{repo_root / 'resources/mobilegym-dist'}:/app/service/resources/mobilegym-dist:ro"),
    }
    mounted = {command[index + 1] for index, item in enumerate(command[:-1]) if item == "-v"}
    assert expected_mounts <= mounted


def test_non_redroid_dev_launch_mounts_mobilegym_assets(monkeypatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    commands: list[list[str]] = []
    monkeypatch.setattr(env_api, "get_image_runtime_volumes", lambda *_args, **_kwargs: [])

    def fake_run(command: list[str]) -> CompletedProcess:
        commands.append(command)
        return CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(env_api, "run_command", fake_run)
    config = ContainerConfig(
        name="mobile_world_env_0",
        image="example.invalid/mobile-world:legacy",
        backend_port=6800,
        viewer_port=7860,
        vnc_port=5800,
        dev_src_path=repo_root / "src",
    )

    result = env_api.launch_container(config, wait_ready=False)

    assert result.success
    command = commands[0]
    mounted = {command[index + 1] for index, item in enumerate(command[:-1]) if item == "-v"}
    assert f"{repo_root / 'src'}:/app/service/src" in mounted
    assert (
        f"{repo_root / 'resources/mobilegym-dist'}:/app/service/resources/mobilegym-dist:ro"
    ) in mounted
    assert all("entrypoint.redroid.sh" not in mount for mount in mounted)


@pytest.mark.parametrize("cpus", [0, -1, math.inf, math.nan])
def test_container_config_rejects_invalid_cpu_limits(cpus: float) -> None:
    with pytest.raises(ValidationError):
        ContainerConfig(
            name="mwsafety_0",
            backend_port=6800,
            viewer_port=7860,
            vnc_port=5800,
            cpus=cpus,
        )


@pytest.mark.parametrize("memory", ["1m", "4096k", "invalid"])
def test_container_config_rejects_invalid_memory_limits(memory: str) -> None:
    with pytest.raises(ValidationError):
        ContainerConfig(
            name="mwsafety_0",
            backend_port=6800,
            viewer_port=7860,
            vnc_port=5800,
            memory=memory,
        )
