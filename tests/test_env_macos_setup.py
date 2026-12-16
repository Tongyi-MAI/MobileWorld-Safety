"""Tests for host-aware ``mw env`` image selection and Colima setup."""

import argparse
from subprocess import CompletedProcess

import pytest

from mobile_world.core.api import env as env_api
from mobile_world.core.subcommands import env
from mobile_world.runtime.utils.models import DEFAULT_IMAGE, PrerequisiteCheckResult


def _parse_env_args(monkeypatch, platform: str, argv: list[str]) -> argparse.Namespace:
    monkeypatch.setattr(env.sys, "platform", platform)
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    env.configure_parser(subparsers)
    return parser.parse_args(argv)


def test_macos_run_defaults_to_redroid(monkeypatch) -> None:
    args = _parse_env_args(monkeypatch, "darwin", ["env", "run"])

    assert args.image == env.MACOS_REDROID_IMAGE


def test_linux_run_keeps_legacy_default(monkeypatch) -> None:
    args = _parse_env_args(monkeypatch, "linux", ["env", "run"])

    assert args.image == DEFAULT_IMAGE
    assert args.cpus is None
    assert args.memory is None


def test_macos_run_uses_single_environment_resource_defaults(monkeypatch) -> None:
    args = _parse_env_args(monkeypatch, "darwin", ["env", "run"])

    assert args.count == 1
    assert args.cpus == 2.5
    assert args.memory == "5g"


def test_run_resource_limits_can_be_overridden(monkeypatch) -> None:
    args = _parse_env_args(
        monkeypatch,
        "darwin",
        ["env", "run", "--cpus", "1.75", "--memory", "4g"],
    )

    assert args.cpus == 1.75
    assert args.memory == "4g"


@pytest.mark.parametrize("value", ["nan", "inf", "-1", "0"])
def test_run_rejects_invalid_cpu_limits(monkeypatch, value: str) -> None:
    with pytest.raises(SystemExit):
        _parse_env_args(monkeypatch, "darwin", ["env", "run", "--cpus", value])


@pytest.mark.parametrize("value", ["1m", "4096k", "invalid"])
def test_run_rejects_invalid_memory_limits(monkeypatch, value: str) -> None:
    with pytest.raises(SystemExit):
        _parse_env_args(monkeypatch, "darwin", ["env", "run", "--memory", value])


def test_explicit_image_overrides_macos_default(monkeypatch) -> None:
    args = _parse_env_args(
        monkeypatch,
        "darwin",
        ["env", "run", "--image", "example.invalid/mobile-world:test"],
    )

    assert args.image == "example.invalid/mobile-world:test"


def test_macos_check_uses_redroid_image(monkeypatch) -> None:
    args = _parse_env_args(monkeypatch, "darwin", ["env", "check"])

    assert args.image == env.MACOS_REDROID_IMAGE


def test_redroid_prerequisites_skip_kvm(monkeypatch) -> None:
    def passing_check(name: str) -> PrerequisiteCheckResult:
        return PrerequisiteCheckResult(name=name, passed=True, message="ok")

    monkeypatch.setattr(env_api, "check_docker_installed", lambda: passing_check("docker"))
    monkeypatch.setattr(env_api, "check_docker_running", lambda: passing_check("daemon"))
    monkeypatch.setattr(env_api, "check_docker_permission", lambda: passing_check("permission"))
    monkeypatch.setattr(env_api, "check_iptables_nat", lambda: passing_check("nat"))
    monkeypatch.setattr(
        env_api,
        "check_kvm_available",
        lambda: (_ for _ in ()).throw(AssertionError("reDroid must not require KVM")),
    )

    results = env_api.check_prerequisites(redroid=True)

    assert results.all_passed


def test_redroid_runtime_volumes_are_unique_per_container(monkeypatch) -> None:
    monkeypatch.setattr(
        env_api.subprocess,
        "run",
        lambda *_args, **_kwargs: CompletedProcess(
            [], 0, stdout='["MOBILE_WORLD_BACKEND=redroid"]'
        ),
    )

    first = env_api.get_image_runtime_volumes("redroid:test", "mobile_world_env_0")
    second = env_api.get_image_runtime_volumes("redroid:test", "mobile_world_env_1")

    assert first[0] == (
        "/dev/binderfs/binder-control",
        "/dev/binderfs/binder-control",
    )
    assert first[1:] != second[1:]
    assert [destination for _source, destination in first[1:]] == [
        "/dev/binderfs/binder",
        "/dev/binderfs/hwbinder",
        "/dev/binderfs/vndbinder",
    ]


def test_redroid_runtime_volumes_allocate_host_devices(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(command: list[str], **_kwargs) -> CompletedProcess:
        calls.append(command)
        if command[:3] == ["docker", "image", "inspect"]:
            return CompletedProcess(command, 0, stdout='["MOBILE_WORLD_BACKEND=redroid"]')
        return CompletedProcess(command, 0, stdout="created")

    monkeypatch.setattr(env_api.subprocess, "run", fake_run)

    volumes = env_api.get_image_runtime_volumes("redroid:test", "mobile_world_env_0", ensure=True)

    allocation = calls[1]
    assert allocation[:8] == [
        "docker",
        "run",
        "--rm",
        "--privileged",
        "--entrypoint",
        "/usr/local/sbin/binderfs_add",
        "-v",
        "/dev/binderfs:/dev/binderfs",
    ]
    assert allocation[-3:] == [source.rsplit("/", 1)[-1] for source, _ in volumes[1:]]


def test_non_macos_does_not_probe_or_install_colima(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "linux")
    monkeypatch.setattr(
        env.shutil,
        "which",
        lambda _name: (_ for _ in ()).throw(AssertionError("which() should not be called")),
    )

    assert env._ensure_macos_docker()


def test_macos_running_docker_needs_no_prompt(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "darwin")
    monkeypatch.setattr(env.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    monkeypatch.setattr(
        env.subprocess,
        "run",
        lambda command, **_kwargs: CompletedProcess(command, 0),
    )
    monkeypatch.setattr(
        env.console,
        "input",
        lambda _prompt: (_ for _ in ()).throw(AssertionError("input() should not be called")),
    )

    assert env._ensure_macos_docker()


def test_macos_can_install_docker_and_colima_then_start(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "darwin")
    installed: set[str] = set()
    calls: list[list[str]] = []

    def fake_which(name: str) -> str | None:
        if name == "brew":
            return "/opt/homebrew/bin/brew"
        if name in installed:
            return f"/opt/homebrew/bin/{name}"
        return None

    def fake_run(command: list[str], **_kwargs) -> CompletedProcess:
        calls.append(command)
        if command[:2] == ["/opt/homebrew/bin/brew", "install"]:
            installed.update(command[2:])
        return CompletedProcess(command, 0)

    monkeypatch.setattr(env.shutil, "which", fake_which)
    monkeypatch.setattr(env.subprocess, "run", fake_run)
    monkeypatch.setattr(env.console, "input", lambda _prompt: "y")

    assert env._ensure_macos_docker()
    assert calls == [
        ["/opt/homebrew/bin/brew", "install", "docker", "colima"],
        ["/opt/homebrew/bin/colima", "start", "--cpu", "3", "--memory", "6"],
        ["/opt/homebrew/bin/docker", "info"],
    ]


def test_macos_declining_install_does_not_mutate_host(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "darwin")
    monkeypatch.setattr(
        env.shutil,
        "which",
        lambda name: "/opt/homebrew/bin/brew" if name == "brew" else None,
    )
    monkeypatch.setattr(env.console, "input", lambda _prompt: "n")
    monkeypatch.setattr(
        env.subprocess,
        "run",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("no command should run after declining")
        ),
    )

    assert not env._ensure_macos_docker()


def test_macos_can_start_existing_colima(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "darwin")
    calls: list[list[str]] = []
    docker_info_calls = 0

    def fake_which(name: str) -> str:
        return f"/opt/homebrew/bin/{name}"

    def fake_run(command: list[str], **_kwargs) -> CompletedProcess:
        nonlocal docker_info_calls
        calls.append(command)
        if command[-1] == "info":
            docker_info_calls += 1
            return CompletedProcess(command, 0 if docker_info_calls == 2 else 1)
        return CompletedProcess(command, 0)

    monkeypatch.setattr(env.shutil, "which", fake_which)
    monkeypatch.setattr(env.subprocess, "run", fake_run)
    monkeypatch.setattr(env.console, "input", lambda _prompt: "")

    assert env._ensure_macos_docker()
    assert calls == [
        ["/opt/homebrew/bin/docker", "info"],
        ["/opt/homebrew/bin/colima", "start", "--cpu", "3", "--memory", "6"],
        ["/opt/homebrew/bin/docker", "info"],
    ]


def test_macos_redroid_setup_restores_binderfs_after_colima_restart(monkeypatch) -> None:
    calls: list[tuple[list[str], dict]] = []

    monkeypatch.setattr(env.sys, "platform", "darwin")
    monkeypatch.setattr(env.shutil, "which", lambda name: f"/opt/homebrew/bin/{name}")

    def fake_run(command: list[str], **kwargs) -> CompletedProcess:
        calls.append((command, kwargs))
        return CompletedProcess(command, 0)

    monkeypatch.setattr(env.subprocess, "run", fake_run)

    assert env._ensure_macos_redroid_binderfs()
    assert calls == [
        (
            [
                "/opt/homebrew/bin/colima",
                "ssh",
                "--",
                "sudo",
                "sh",
                "-c",
                env.COLIMA_BINDERFS_SETUP_SCRIPT,
            ],
            {
                "check": False,
                "capture_output": True,
                "text": True,
                "timeout": 30,
            },
        )
    ]


def test_non_macos_redroid_setup_does_not_touch_colima(monkeypatch) -> None:
    monkeypatch.setattr(env.sys, "platform", "linux")
    monkeypatch.setattr(
        env.shutil,
        "which",
        lambda _name: (_ for _ in ()).throw(AssertionError("which() should not be called")),
    )

    assert env._ensure_macos_redroid_binderfs()


def test_explicit_env_file_takes_precedence_over_repository_credentials(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("PRIVATE_SENTINEL=must-not-be-mounted\n")
    isolated = tmp_path / "isolated.env"
    isolated.write_text("# no credentials\n")
    monkeypatch.chdir(tmp_path)
    args = _parse_env_args(
        monkeypatch,
        "linux",
        [
            "env",
            "run",
            "--no-mount-src",
            "--dry-run",
            "--env-file",
            str(isolated),
        ],
    )
    monkeypatch.setattr(env, "_ensure_macos_docker", lambda: True)
    monkeypatch.setattr(env, "find_available_ports", lambda *a: [(6800, 7860, 5800, 5556)])
    monkeypatch.setattr(env, "find_next_container_index", lambda *a: 0)
    monkeypatch.setattr(env, "get_image_runtime_volumes", lambda *a: [])
    calls = []

    def build(**kwargs):
        calls.append(kwargs)
        return ["docker", "run", "isolated-test"]

    monkeypatch.setattr(env, "build_run_command", build)
    env._launch_containers(args)
    assert calls[0]["volumes"] == [(str(isolated), "/app/service/.env")]


def test_missing_explicit_env_file_does_not_fall_back_to_private_env(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("PRIVATE_SENTINEL=must-not-be-mounted\n")
    monkeypatch.chdir(tmp_path)
    args = _parse_env_args(
        monkeypatch,
        "linux",
        [
            "env",
            "run",
            "--no-mount-src",
            "--dry-run",
            "--env-file",
            "missing.env",
        ],
    )
    monkeypatch.setattr(env, "_ensure_macos_docker", lambda: True)
    monkeypatch.setattr(env, "find_available_ports", lambda *a: [(6800, 7860, 5800, 5556)])
    with pytest.raises(SystemExit, match="1"):
        env._launch_containers(args)
