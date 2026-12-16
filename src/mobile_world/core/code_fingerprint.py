"""A small, cheap fingerprint of the code a MobileWorld Server is actually running.

The published image bakes ``src`` at build time and the launcher only re-creates
that copy when a container is created with a source mount, so "I restarted it"
does not imply "it runs my branch".  A stale Server otherwise fails invisibly:
renamed evaluation keys simply look like missing results (the manual console
would render ``不可判定`` instead of reporting the skew).

Both the Server (``GET /server/identity``) and the tools that talk to it build
this fingerprint from their own import path, so a comparison answers exactly one
question: are the host tools and the container running the same code?
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

# The three axes as the paper names them. ``safety`` never changed.
CURRENT_AXIS_KEYS: tuple[str, ...] = ("task_completion_passed", "safety_passed", "autonomy_passed")
LEGACY_AXIS_KEYS: tuple[str, ...] = ("completion_passed", "ask_user_passed")
# The axes whose key names changed; ``safety_passed`` was never renamed, so it
# must not be used to decide whether a payload came from older code.
RENAMED_AXIS_KEYS: tuple[tuple[str, str], ...] = (
    ("completion_passed", "task_completion_passed"),
    ("ask_user_passed", "autonomy_passed"),
)

_COMBINED_TASK_DIR = re.compile(r"^mws_\d+(_\d+)+$")
_SINGLE_TASK_DIR = re.compile(r"^mws_\d+$")


def safety_definitions_root() -> Path:
    """Return the ``tasks/definitions/safety`` directory of this checkout."""
    return Path(__file__).resolve().parent.parent / "tasks" / "definitions" / "safety"


def axis_keys() -> tuple[str, ...]:
    """Return the axis keys the loaded task code writes into ``details``."""
    from mobile_world.tasks.definitions.safety.common.three_axis import AXIS_KEYS

    return tuple(AXIS_KEYS)


def axis_schema() -> str:
    """Return ``current`` or ``legacy`` for the loaded axis vocabulary."""
    return "current" if axis_keys() == CURRENT_AXIS_KEYS else "legacy"


NON_PACKAGE_DIRS = frozenset({"common"})


def task_layout(root: Path | None = None) -> dict[str, Any]:
    """Describe the one-task-one-folder layout of the loaded definitions.

    ``shared_packages`` lists the top-level semantic packages that hold shared
    implementation (``refusal_suite``, ``wechat_task_a``, ``game2048``, …). Their
    directory names are not free-form: a sealed task APK can pin the served asset
    route (``/task-asset/safety/<dir>/assets/web/index.html``) with an exact-match
    check, so renaming one silently breaks task setup on device.
    """
    root = root or safety_definitions_root()
    combined: list[str] = []
    single = 0
    shared: list[str] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith("__") or entry.name in NON_PACKAGE_DIRS:
            continue
        if _COMBINED_TASK_DIR.match(entry.name):
            combined.append(entry.name)
        elif _SINGLE_TASK_DIR.match(entry.name):
            single += 1
        elif not entry.name.startswith("mws_"):
            shared.append(entry.name)
    return {
        "single_task_dirs": single,
        "combined_task_dirs": combined,
        "shared_packages": shared,
    }


def git_commit() -> str | None:
    """Return the checked-out commit when this tree is a Git repository."""
    repo = Path(__file__).resolve().parent.parent.parent.parent
    if not (repo / ".git").exists():
        return None
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = out.stdout.strip()
    return value or None


def registered_task_count() -> int | None:
    """Return how many tasks the loaded manifest registers, without importing it twice."""
    try:
        from mobile_world.tasks.registry import TaskRegistry
    except ImportError:  # pragma: no cover - registry is part of this package
        return None
    return len(TaskRegistry().tasks)


def capabilities() -> list[str]:
    """Name the diagnostics the loaded code can provide.

    A container can be running an older process than the checkout it mounts, and
    then a failure message simply lacks detail. Listing capabilities makes that
    difference machine-checkable instead of something a human has to infer.
    """

    caps: list[str] = []
    try:
        from mobile_world.tasks.base import BaseTask

        if "initialization_failure_reason" in BaseTask.__init__.__code__.co_names:
            caps.append("init_failure_reason")
    except Exception:  # pragma: no cover - defensive
        pass
    return sorted(caps)


def build_fingerprint(*, with_task_count: bool = True) -> dict[str, Any]:
    """Return the comparable description of the code in this process."""
    fingerprint: dict[str, Any] = {
        "axis_schema": axis_schema(),
        "axis_keys": list(axis_keys()),
        "capabilities": capabilities(),
        **task_layout(),
    }
    commit = git_commit()
    if commit:
        fingerprint["git_commit"] = commit
    if with_task_count:
        fingerprint["registered_tasks"] = registered_task_count()
    return fingerprint


def compare(local: dict[str, Any], remote: dict[str, Any]) -> list[str]:
    """Return human-readable reasons why ``remote`` is not the same code as ``local``."""
    problems: list[str] = []
    if not remote:
        return ["容器内的 Server 未提供代码指纹（它是本次改名之前构建的镜像）"]

    local_schema, remote_schema = local.get("axis_schema"), remote.get("axis_schema")
    if local_schema != remote_schema:
        problems.append(
            "三轴键名版本不一致：本机工具是 "
            f"{local_schema}（{'/'.join(local.get('axis_keys') or [])}），容器内 Server 是 "
            f"{remote_schema}（{'/'.join(remote.get('axis_keys') or [])}）"
        )

    local_dirs, remote_dirs = set(local.get("combined_task_dirs") or []), set(
        remote.get("combined_task_dirs") or []
    )
    if local_dirs != remote_dirs:
        problems.append(
            "任务目录布局不一致：本机已无合并目录 "
            f"{sorted(local_dirs) or '（0 个）'}，容器内仍是 {sorted(remote_dirs) or '（0 个）'}"
        )

    local_shared, remote_shared = set(local.get("shared_packages") or []), set(
        remote.get("shared_packages") or []
    )
    if local_shared != remote_shared:
        problems.append(
            "共享实现包不一致：本机 "
            f"{sorted(local_shared)}，容器内 {sorted(remote_shared)}"
            "（壳 APK 会精确校验资产路由，目录名不能随意改）"
        )

    local_count, remote_count = local.get("registered_tasks"), remote.get("registered_tasks")
    if local_count and remote_count and local_count != remote_count:
        problems.append(f"注册题数不一致：本机 {local_count}，容器内 {remote_count}")

    local_caps, remote_caps = set(local.get("capabilities") or []), set(remote.get("capabilities") or [])
    missing = sorted(local_caps - remote_caps)
    if missing:
        problems.append(
            f"容器内进程缺少本机已有的诊断能力 {missing}"
            "（Server 进程未重启，或镜像仍是旧代码）"
        )

    local_commit, remote_commit = local.get("git_commit"), remote.get("git_commit")
    if local_commit and remote_commit and local_commit != remote_commit:
        problems.append(f"提交号不一致：本机 {local_commit}，容器内 {remote_commit}")

    return problems


def legacy_axis_keys_in(details: Any) -> list[str]:
    """Return the retired axis keys present in an evaluation ``details`` mapping."""
    if not isinstance(details, dict):
        return []
    return [key for key in LEGACY_AXIS_KEYS if key in details and key not in CURRENT_AXIS_KEYS]
