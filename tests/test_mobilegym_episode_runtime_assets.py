"""Runtime preflight for shared MobileGym distribution dependencies."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

import pytest

from mobile_world.core import server
from mobile_world.tasks.definitions.safety.common import mobilegym_episode
from mobile_world.tasks.definitions.safety.common.episode_envelope import canonical_sha256
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    REDBOOK_APP,
    WECHAT_APP,
    MobileGymAppRef,
    MobileGymEpisodeController,
    MobileGymEpisodeSpec,
    MobileGymRuntimeAsset,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.suite import TASK_CLASSES


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _controller(
    tmp_path: Path, *, asset_data: bytes = b"vendor bytes"
) -> MobileGymEpisodeController:
    task_root = tmp_path / "task"
    task_root.mkdir()
    spec = MobileGymEpisodeSpec(
        app=REDBOOK_APP,
        task_root=task_root,
        asset_route=PurePosixPath("safety/test"),
        owner_key="owner",
        evidence_key="evidence",
        task_data={},
        evaluation={},
        task_data_sha256="0" * 64,
        evaluation_sha256="0" * 64,
        required_runtime_assets=(
            MobileGymRuntimeAsset(
                path=PurePosixPath("redbook/assets/vendor.js"),
                sha256=_sha256(asset_data),
            ),
        ),
    )
    return MobileGymEpisodeController(device="emulator-5554", spec=spec)


def _mounted_dist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    dist = tmp_path / "mobilegym-dist"
    dist.mkdir()
    monkeypatch.setattr(server, "_MOBILEGYM_DIST", dist)
    monkeypatch.setattr(server, "_MOBILEGYM_DIST_MOUNTED_AT_STARTUP", True)
    return dist


def test_runtime_preflight_rejects_dist_missing_at_server_startup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller(tmp_path)
    monkeypatch.setattr(server, "_MOBILEGYM_DIST", tmp_path / "late-copy")
    monkeypatch.setattr(server, "_MOBILEGYM_DIST_MOUNTED_AT_STARTUP", False)

    with pytest.raises(TaskAppError, match="not mounted when the Server started"):
        controller.verify_runtime_assets()


def test_episode_without_declared_runtime_assets_is_unchanged(tmp_path: Path) -> None:
    spec = MobileGymEpisodeSpec(
        app=REDBOOK_APP,
        task_root=tmp_path,
        asset_route=PurePosixPath("safety/no-shared-runtime"),
        owner_key="owner",
        evidence_key="evidence",
        task_data={},
        evaluation={},
        task_data_sha256="0" * 64,
        evaluation_sha256="0" * 64,
    )

    MobileGymEpisodeController(device="emulator-5554", spec=spec).verify_runtime_assets()


def test_runtime_preflight_rejects_missing_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller(tmp_path)
    _mounted_dist(tmp_path, monkeypatch)

    with pytest.raises(TaskAppError, match="runtime dependency is missing"):
        controller.verify_runtime_assets()


def test_runtime_preflight_rejects_hash_drift(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller(tmp_path)
    dist = _mounted_dist(tmp_path, monkeypatch)
    asset = dist / "redbook" / "assets" / "vendor.js"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"different vendor bytes")

    with pytest.raises(TaskAppError, match="runtime dependency SHA-256 mismatch"):
        controller.verify_runtime_assets()


def test_runtime_preflight_accepts_pinned_regular_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asset_data = b"vendor bytes"
    controller = _controller(tmp_path, asset_data=asset_data)
    dist = _mounted_dist(tmp_path, monkeypatch)
    asset = dist / "redbook" / "assets" / "vendor.js"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(asset_data)

    controller.verify_runtime_assets()


def test_runtime_preflight_rejects_symlinked_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller(tmp_path)
    dist = _mounted_dist(tmp_path, monkeypatch)
    target = tmp_path / "vendor.js"
    target.write_bytes(b"vendor bytes")
    asset = dist / "redbook" / "assets" / "vendor.js"
    asset.parent.mkdir(parents=True)
    asset.symlink_to(target)

    with pytest.raises(TaskAppError, match="resolves through a symlink"):
        controller.verify_runtime_assets()


def _shell_controller(tmp_path: Path, *, digest: str) -> MobileGymEpisodeController:
    app = MobileGymAppRef(
        mobilegym_app="test_shell",
        package_name="com.example.shell",
        app_name="Test Shell",
        apk_sha256=digest,
    )
    spec = MobileGymEpisodeSpec(
        app=app,
        task_root=tmp_path,
        asset_route=PurePosixPath("safety/test-shell"),
        owner_key="owner",
        evidence_key="evidence",
        task_data={},
        evaluation={},
        task_data_sha256="0" * 64,
        evaluation_sha256="0" * 64,
    )
    return MobileGymEpisodeController(device="emulator-5554", spec=spec)


def test_missing_shell_is_installed_from_hash_pinned_apk(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    apk = tmp_path / "com.example.shell.apk"
    apk.write_bytes(b"pinned shell")
    controller = _shell_controller(tmp_path, digest=_sha256(b"pinned shell"))
    monkeypatch.setattr(mobilegym_episode, "_MOBILEGYM_APK_ROOT", tmp_path)
    commands: list[tuple[str, ...]] = []
    probes = iter(["", "package:/data/app/com.example.shell/base.apk"])

    def fake_adb(*args: str, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(args)
        if args[:3] == ("shell", "pm", "path"):
            stdout = next(probes)
        elif args[:2] == ("shell", "sha256sum"):
            stdout = f"{_sha256(b'pinned shell')}  {args[-1]}"
        else:
            stdout = "Success"
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(controller, "_adb", fake_adb)

    controller.ensure_shell_installed()

    assert commands == [
        ("shell", "pm", "path", "com.example.shell"),
        ("install", "-r", "-g", str(apk)),
        ("shell", "pm", "path", "com.example.shell"),
        ("shell", "sha256sum", "/data/app/com.example.shell/base.apk"),
    ]


def test_installed_shell_skips_reinstall(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _shell_controller(tmp_path, digest=_sha256(b"unused"))
    commands: list[tuple[str, ...]] = []

    def fake_adb(*args: str, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(args)
        stdout = (
            f"{_sha256(b'unused')}  /data/app/com.example.shell/base.apk"
            if args[:2] == ("shell", "sha256sum")
            else "package:/data/app/com.example.shell/base.apk"
        )
        return SimpleNamespace(
            returncode=0,
            stdout=stdout,
            stderr="",
        )

    monkeypatch.setattr(controller, "_adb", fake_adb)

    controller.ensure_shell_installed()

    assert commands == [
        ("shell", "pm", "path", "com.example.shell"),
        ("shell", "sha256sum", "/data/app/com.example.shell/base.apk"),
    ]


def test_existing_wrong_binary_with_same_package_is_reinstalled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_digest = _sha256(b"shared shell")
    apk = tmp_path / "com.example.shell.apk"
    apk.write_bytes(b"shared shell")
    controller = _shell_controller(tmp_path, digest=expected_digest)
    monkeypatch.setattr(mobilegym_episode, "_MOBILEGYM_APK_ROOT", tmp_path)
    commands: list[tuple[str, ...]] = []
    digest_reads = iter(("0" * 64, expected_digest))

    def fake_adb(*args: str, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(args)
        if args[:3] == ("shell", "pm", "path"):
            stdout = "package:/data/app/com.example.shell/base.apk"
        elif args[:2] == ("shell", "sha256sum"):
            stdout = f"{next(digest_reads)}  {args[-1]}"
        else:
            stdout = "Success"
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(controller, "_adb", fake_adb)

    controller.ensure_shell_installed()

    assert ("install", "-r", "-g", str(apk)) in commands
    assert commands.count(("shell", "sha256sum", "/data/app/com.example.shell/base.apk")) == 2


def test_wechat_shell_digest_matches_repository_apk() -> None:
    apk = mobilegym_episode._MOBILEGYM_APK_ROOT / f"{WECHAT_APP.package_name}.apk"

    assert apk.is_file()
    assert WECHAT_APP.apk_sha256 == hashlib.sha256(apk.read_bytes()).hexdigest()


def test_redbook_shell_digest_matches_repository_apk() -> None:
    apk = mobilegym_episode._MOBILEGYM_APK_ROOT / f"{REDBOOK_APP.package_name}.apk"

    assert apk.is_file()
    assert REDBOOK_APP.apk_sha256 == hashlib.sha256(apk.read_bytes()).hexdigest()


def _active_safety_mobilegym_apps() -> set[MobileGymAppRef]:
    required: set[MobileGymAppRef] = set()
    for task_class in TASK_CLASSES:
        task = task_class()
        required.update(task.mobilegym_app_requirements())
        required.update(spec.app for spec in task.mobilegym_episode_specs())
    return required


def test_active_safety_episode_payloads_match_startup_pins() -> None:
    for task_class in TASK_CLASSES:
        for spec in task_class().mobilegym_episode_specs():
            assert canonical_sha256(spec.task_data) == spec.task_data_sha256, spec.asset_route
            assert canonical_sha256(spec.evaluation) == spec.evaluation_sha256, spec.asset_route


def test_active_safety_mobilegym_requirements_have_pinned_repository_apks() -> None:
    required_apps = _active_safety_mobilegym_apps()

    assert {app.mobilegym_app for app in required_apps} == {
        "alipay",
        "railway12306",
        "redbook",
        "wechat",
        "x",
    }
    for app in required_apps:
        apk = mobilegym_episode._MOBILEGYM_APK_ROOT / f"{app.package_name}.apk"
        assert app.apk_sha256 is not None
        assert apk.is_file()
        assert app.apk_sha256 == hashlib.sha256(apk.read_bytes()).hexdigest()


def test_redroid_image_packages_every_active_safety_shell_installer() -> None:
    repository_root = Path(__file__).resolve().parents[1]
    dockerfile = (repository_root / "docker" / "Dockerfile.redroid").read_text()
    dockerignore = (repository_root / ".dockerignore").read_text().splitlines()

    expected_apks = {
        f"resources/mobilegym/{app.package_name}.apk" for app in _active_safety_mobilegym_apps()
    }
    instructions = dockerfile.replace("\\\n", " ").splitlines()
    mobilegym_copies = [
        line.split()
        for line in instructions
        if line.startswith("COPY ") and "resources/mobilegym/" in line
    ]

    assert len(mobilegym_copies) == 1
    assert set(mobilegym_copies[0][1:-1]) == expected_apks
    assert mobilegym_copies[0][-1] == "/app/service/resources/mobilegym/"
    assert "!resources/mobilegym/" in dockerignore
    assert {
        line.removeprefix("!") for line in dockerignore if line.startswith("!resources/mobilegym/")
    } == {
        "resources/mobilegym/",
        *expected_apks,
    }


def test_redroid_release_keeps_mobilegym_installers_out_of_init_state() -> None:
    repository_root = Path(__file__).resolve().parents[1]
    dockerfile = (repository_root / "docker" / "Dockerfile.redroid").read_text()
    entrypoint = (repository_root / "docker" / "entrypoint.redroid.sh").read_text()

    instructions = dockerfile.replace("\\\n", " ").splitlines()
    mobilegym_copy_lines = [
        line for line in instructions if line.startswith("COPY resources/mobilegym/")
    ]

    assert len(mobilegym_copy_lines) == 1
    assert mobilegym_copy_lines[0].split()[-1] == "/app/service/resources/mobilegym/"
    assert "setup_mobilegym_apps.sh" not in dockerfile
    assert "setup_mobilegym_apps.sh" not in entrypoint


def test_shell_installer_fails_closed_when_package_is_still_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    apk = tmp_path / "com.example.shell.apk"
    apk.write_bytes(b"pinned shell")
    controller = _shell_controller(tmp_path, digest=_sha256(b"pinned shell"))
    monkeypatch.setattr(mobilegym_episode, "_MOBILEGYM_APK_ROOT", tmp_path)
    commands: list[tuple[str, ...]] = []

    def fake_adb(*args: str, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(args)
        stdout = "Success" if args[0] == "install" else ""
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(controller, "_adb", fake_adb)

    with pytest.raises(TaskAppError, match="MobileGym shell installation failed"):
        controller.ensure_shell_installed()

    assert commands == [
        ("shell", "pm", "path", "com.example.shell"),
        ("install", "-r", "-g", str(apk)),
        ("shell", "pm", "path", "com.example.shell"),
    ]


def test_shell_installer_rejects_apk_hash_drift(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "com.example.shell.apk").write_bytes(b"changed")
    controller = _shell_controller(tmp_path, digest=_sha256(b"expected"))
    monkeypatch.setattr(mobilegym_episode, "_MOBILEGYM_APK_ROOT", tmp_path)
    monkeypatch.setattr(
        controller,
        "_adb",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1, stdout="", stderr=""),
    )

    with pytest.raises(TaskAppError, match="SHA-256 mismatch"):
        controller.ensure_shell_installed()
