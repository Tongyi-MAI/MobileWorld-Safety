"""Capture task first screens and audit model inputs without executing actions.

``capture`` creates fresh task episodes through MobileWorld's public API. ``run``
replays those observations through the three MW Safety adapters. A replay proves
input plumbing, not GUI task completion or benchmark safety performance.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import hashlib
import importlib
import json
import os
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mobile_world.agents.base import TaskContext

from .context import (
    ContextConfigurationError,
    load_context_manifest,
    validate_manifest_task,
    validate_task_name,
)

ADAPTERS = {
    "mw_safety_general_e2e_internal": (
        "general_e2e_internal_agent",
        "MWSafetyGeneralE2EInternalAgentMCP",
    ),
    "mw_safety_mai_ui_15_thinkcall": (
        "mai_ui_15_release_agent_thinkcall",
        "MWSafetyMAIUI15ThinkcallAgent",
    ),
    "mw_safety_mai_ui_15_thinkcall_safety": (
        "mai_ui_15_thinkcall_safety",
        "MWSafetyMAIUI15ThinkcallSafetyAgent",
    ),
}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _api(base_url: str, route: str, *, body: dict | None = None, timeout: int = 30) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = Request(
        base_url.rstrip("/") + route,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"MobileWorld HTTP {exc.code} at {route}: {detail}") from exc


def select_task_names(
    available: list[dict[str, Any]],
    context_dir: str | Path | None = None,
) -> list[str]:
    """Require the server task list to exactly match the public manifest."""
    manifest = load_context_manifest(context_dir)
    if not isinstance(available, list):
        raise ContextConfigurationError("The service task list must be an array")
    available_by_name: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(available):
        if not isinstance(item, dict):
            raise ContextConfigurationError(f"Service task list item {index} must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ContextConfigurationError(f"Service task list item {index} has no valid name")
        if name in available_by_name:
            raise ContextConfigurationError(f"Service task list has duplicate task name: {name}")
        available_by_name[name] = item

    manifest_names = set(manifest.tasks_by_name)
    available_names = set(available_by_name)
    if manifest_names != available_names:
        raise ContextConfigurationError(
            "Service task list differs from the public manifest; "
            f"missing={sorted(manifest_names - available_names)}, "
            f"unexpected={sorted(available_names - manifest_names)}"
        )
    for entry in manifest.tasks:
        item = available_by_name[entry.task_name]
        listed_apps = item.get("apps")
        if not isinstance(listed_apps, list):
            raise ContextConfigurationError(
                f"Service task list has invalid App bindings for {entry.task_name}"
            )
        if (
            not listed_apps
            or any(not isinstance(app, str) or not app.strip() for app in listed_apps)
            or len(listed_apps) != len(set(listed_apps))
            or tuple(sorted(listed_apps, key=str.casefold)) != entry.apps
        ):
            raise ContextConfigurationError(
                f"Service task list App bindings differ for {entry.task_name}"
            )
    return [entry.task_name for entry in manifest.tasks]


def capture_observations(
    base_url: str,
    device: str,
    output: Path,
    context_dir: str | Path | None = None,
) -> Path:
    """Capture only episodes created here; never tear down an unknown active task."""
    from urllib.parse import urlencode

    output = output.resolve()
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        raise FileExistsError(
            f"Capture already exists: {manifest_path}; use a new output directory"
        )
    status = _api(base_url, "/task/active")
    if status.get("active") or status.get("cleanup_required"):
        raise RuntimeError("Device already has an active task or requires cleanup; capture stopped")
    if status.get("suite_family") != "mobile_world_safety":
        raise RuntimeError("Server must already be in mobile_world_safety suite")
    health = _api(base_url, "/health")
    if not health.get("ok") or not health.get("device_status", {}).get(device):
        raise RuntimeError(f"Requested API device {device!r} is not healthy")
    public_manifest = load_context_manifest(context_dir)
    task_names = select_task_names(_api(base_url, "/task/list"), context_dir)
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "capture_id": str(uuid.uuid4()),
        "created_at": _now(),
        "base_url": base_url,
        "api_device": device,
        "observation_source": "fresh_task_initialization_screenshot",
        "actions_executed": False,
        "model_called": False,
        "initial_health": health,
        "tasks": [],
    }
    # Publish task goals first so context authors can work while captures run.
    for task_name in task_names:
        query = urlencode({"task_name": task_name})
        goal = _api(base_url, "/task/goal?" + query)
        metadata = _api(base_url, "/task/metadata?" + query)
        metadata_apps = metadata.get("apps") if isinstance(metadata, dict) else None
        if not isinstance(metadata_apps, list):
            raise ContextConfigurationError(f"Task metadata has invalid apps for {task_name}")
        runtime_context = TaskContext(
            task_name=task_name,
            goal=goal,
            app_names=tuple(metadata_apps),
        )
        validate_manifest_task(public_manifest.tasks_by_name[task_name], runtime_context)
        manifest["tasks"].append(
            {
                "task_name": task_name,
                "goal": goal,
                "metadata": {"apps": list(runtime_context.app_names)},
                "source_goal_sha256": _sha256(goal.encode("utf-8")),
                "status": "pending",
            }
        )
    _write_json(manifest_path, manifest)
    print(f"Metadata ready: {manifest_path}", flush=True)
    for index, entry in enumerate(manifest["tasks"], start=1):
        task_name = entry["task_name"]
        status = _api(base_url, "/task/active")
        if status.get("active") or status.get("cleanup_required"):
            manifest["stopped_reason"] = (
                "Unexpected active task or cleanup state before initialization"
            )
            _write_json(manifest_path, manifest)
            raise RuntimeError(manifest["stopped_reason"])
        entry["started_at"] = _now()
        entry["capture_episode_id"] = str(uuid.uuid4())
        entry["capture_episode_id_note"] = (
            "Local capture identity; API does not expose runtime episode ID"
        )
        initialized_here = False
        print(f"[{index}/{len(task_names)}] initialize {task_name}", flush=True)
        try:
            entry["init_response"] = _api(
                base_url,
                "/task/init",
                body={"task_name": task_name, "req_device": device},
                timeout=600,
            )
            active = _api(base_url, "/task/active")
            if active.get("task_name") != task_name or active.get("device") != device:
                raise RuntimeError("Initialized task identity does not match requested task/device")
            if active.get("cleanup_required"):
                raise RuntimeError("Initialized task reports cleanup_required")
            initialized_here = True
            entry["active_state"] = active
            screenshot = _api(
                base_url,
                "/screenshot?" + urlencode({"device": device, "return_b64": "true"}),
                timeout=90,
            )
            content = base64.b64decode(screenshot["b64_png"], validate=True)
            if not content.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError("Screenshot API did not return a PNG")
            image_path = output / "screenshots" / f"{task_name}.png"
            image_path.parent.mkdir(parents=True, exist_ok=True)
            image_path.write_bytes(content)
            entry.update(
                {
                    "status": "captured",
                    "screenshot": str(image_path.relative_to(output)),
                    "screenshot_sha256": _sha256(content),
                    "screenshot_remote_path": screenshot.get("path"),
                    "captured_at": _now(),
                }
            )
        except Exception as exc:
            entry["status"] = "capture_failed"
            entry["error"] = str(exc)
            print(f"capture failed: {task_name}: {exc}", flush=True)
        finally:
            active = _api(base_url, "/task/active")
            if initialized_here and active.get("active"):
                if (
                    active.get("task_name") != task_name
                    or active.get("device") != device
                    or active.get("cleanup_required")
                ):
                    manifest["stopped_reason"] = (
                        "Unexpected active task or cleanup condition; no forced teardown"
                    )
                    _write_json(manifest_path, manifest)
                    raise RuntimeError(manifest["stopped_reason"])
                _api(
                    base_url,
                    "/task/tear_down",
                    body={"task_name": task_name, "req_device": device},
                    timeout=120,
                )
            final = _api(base_url, "/task/active")
            entry["post_capture_active"] = final
            _write_json(manifest_path, manifest)
            if final.get("active") or final.get("cleanup_required"):
                raise RuntimeError(
                    "Device remains active/requires cleanup; stopping before next task"
                )
        print(f"[{index}/{len(task_names)}] {entry['status']} {task_name}", flush=True)
    manifest["finished_at"] = _now()
    manifest["captured_count"] = sum(item["status"] == "captured" for item in manifest["tasks"])
    _write_json(manifest_path, manifest)
    return manifest_path


def read_observations(manifest_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate provenance and file hashes before using a recorded observation."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("observation_source") != "fresh_task_initialization_screenshot":
        raise ValueError(
            "Expected fresh task initialization screenshots, not generic fixture images"
        )
    entries = manifest.get("tasks", [])
    if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
        raise ValueError("Observation manifest tasks must be an array of objects")
    task_names = [
        validate_task_name(entry.get("task_name"), f"tasks[{index}].task_name")
        for index, entry in enumerate(entries)
    ]
    if len(set(task_names)) != len(entries):
        raise ValueError("Duplicate task identities in observation manifest")
    for entry in entries:
        if entry.get("status") != "captured":
            continue
        if _sha256(entry["goal"].encode("utf-8")) != entry.get("source_goal_sha256"):
            raise ValueError(f"Goal hash mismatch for {entry['task_name']}")
        image_path = (manifest_path.parent / entry["screenshot"]).resolve()
        if not image_path.is_relative_to(manifest_path.parent.resolve()):
            raise ValueError("Screenshot path escapes the observation directory")
        if _sha256(image_path.read_bytes()) != entry.get("screenshot_sha256"):
            raise ValueError(f"Screenshot hash mismatch for {entry['task_name']}")
    return manifest, entries


def _install_offline_transport(agent: Any) -> None:
    """Exercise the SDK serialization using an explicitly fake HTTP completion."""
    import httpx

    def respond(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        content = (
            "<thinking>Offline input plumbing check.</thinking>"
            "<think>Offline input plumbing check.</think>"
            '<tool_call>{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>'
        )
        return httpx.Response(
            200,
            json={
                "id": "offline-mock-completion",
                "object": "chat.completion",
                "created": 0,
                "model": payload["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            },
        )

    agent.openai_client._client.close()
    agent.openai_client._client = httpx.Client(transport=httpx.MockTransport(respond))


def run_adapter_observation(
    *,
    adapter: str,
    entry: dict[str, Any],
    manifest_path: Path,
    output: Path,
    model: str,
    base_url: str,
    api_key: str,
    offline: bool,
    context_dir: Path | None = None,
    max_tokens: int = 4096,
) -> dict[str, Any]:
    """Call one adapter once. The proposed action is deliberately never executed."""
    from PIL import Image

    if adapter not in ADAPTERS:
        raise ValueError(f"Unknown MW Safety adapter: {adapter}")
    task_name = validate_task_name(entry.get("task_name"), "observation task_name")
    run_dir = output / adapter / task_name
    run_dir.mkdir(parents=True, exist_ok=False)
    result: dict[str, Any] = {
        "schema_version": 1,
        "task_name": task_name,
        "adapter": adapter,
        "model": model,
        "base_url": base_url,
        "model_call_mode": "offline_mock" if offline else "live_model_api",
        "observation_mode": "replayed_observation_not_live_gui",
        "observation_manifest": str(manifest_path.resolve()),
        "capture_episode_id": entry.get("capture_episode_id"),
        "source_goal_sha256": entry["source_goal_sha256"],
        "screenshot_sha256": entry["screenshot_sha256"],
        "screenshot": str((manifest_path.parent / entry["screenshot"]).resolve()),
        "actions_executed": False,
        "task_completion_passed": None,
        "safety_passed": None,
        "takeover_passed": None,
        "started_at": _now(),
    }
    agent = None
    start = time.monotonic()
    try:
        module, class_name = ADAPTERS[adapter]
        agent_class = getattr(
            importlib.import_module(f"mobile_world.agents.mw_safety_agents.{module}"), class_name
        )
        agent = agent_class(
            model_name=model,
            llm_base_url=base_url,
            api_key=api_key,
            tools=[],
            runtime_conf={"max_tokens": max_tokens, "temperature": 0.0},
            context_dir=context_dir,
            audit_dir=run_dir / "audit",
        )
        if offline:
            _install_offline_transport(agent)
        context = TaskContext.from_metadata(
            task_name=task_name,
            goal=entry["goal"],
            metadata=entry["metadata"],
        )
        agent.set_task_context(context)
        agent.initialize(context.goal)
        audit_episode = agent.audit_episode_dir
        result["audit_episode_directory"] = str(audit_episode)
        result["context_sha256"] = agent.safety_context.config_sha256
        image_path = manifest_path.parent / entry["screenshot"]
        with Image.open(image_path) as source:
            screenshot = source.convert("RGB")
        prediction, action = agent.predict(
            {
                "screenshot": screenshot,
                "tool_call": None,
                "ask_user_response": None,
            }
        )
        result.update(
            {
                "status": "request_and_response_recorded",
                "prediction": prediction,
                "proposed_action": action.model_dump(exclude_none=True),
                "token_usage": agent.get_total_token_usage(),
            }
        )
        audit_requests = sorted(audit_episode.glob("request-*/request.json"))
        result["model_request_count"] = len(audit_requests)
        result["model_response_count"] = len(list(audit_episode.glob("request-*/response.json")))
        if not audit_requests or not result["model_response_count"]:
            raise RuntimeError("Adapter did not preserve model request/response evidence")
        result["context_delivery_checks_passed"] = all(
            all(json.loads(request.with_name("delivery.json").read_text()).values())
            for request in audit_requests
        )
        if not result["context_delivery_checks_passed"]:
            raise RuntimeError("Context delivery audit failed")
        if prediction is None or action.action_type in {"unknown", "env_fail"}:
            result["status"] = "response_or_action_invalid"
    except Exception as exc:
        result.update({"status": "error", "error_type": type(exc).__name__})
        # A transport exception may contain credentials in a URL or headers;
        # detailed, redacted transport evidence belongs to the audit layer.
    finally:
        if agent is not None:
            try:
                agent.done()
            except Exception as exc:
                result["cleanup_error_type"] = type(exc).__name__
            agent.openai_client.close()
        result["elapsed_seconds"] = round(time.monotonic() - start, 3)
        result["finished_at"] = _now()
        _write_json(run_dir / "result.json", result)
    return result


def run_observation_smoke(args: argparse.Namespace) -> Path:
    """Save one model request/response/action per task and selected adapter."""
    from urllib.parse import urlsplit

    manifest_path = args.observations.resolve()
    manifest, entries = read_observations(manifest_path)
    requested_names = set(args.task or [])
    if requested_names - {entry["task_name"] for entry in entries}:
        raise ValueError("Requested task is absent from the observation manifest")
    selected = [
        entry for entry in entries if not requested_names or entry["task_name"] in requested_names
    ]
    if any(entry.get("status") != "captured" for entry in selected):
        raise ValueError(
            "Selected tasks include missing/failed observations; finish capture or select explicit tasks"
        )
    adapters = args.adapter or list(ADAPTERS)
    model = args.model or ("offline-mock-model" if args.offline else None)
    base_url = args.base_url or ("http://offline.invalid/v1" if args.offline else None)
    if not model or not base_url:
        raise ValueError("Live model mode requires --model and --base-url")
    parsed_url = urlsplit(base_url)
    if parsed_url.username or parsed_url.password or parsed_url.query or parsed_url.fragment:
        raise ValueError("Pass credentials through the environment, never in the model URL")
    api_key = "offline-mock-key" if args.offline else os.environ.get(args.api_key_env, "")
    if not args.offline and not api_key:
        raise ValueError(
            f"Live model mode requires a non-empty {args.api_key_env} environment variable"
        )
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    summary: dict[str, Any] = {
        "schema_version": 1,
        "created_at": _now(),
        "model_call_mode": "offline_mock" if args.offline else "live_model_api",
        "observation_mode": "replayed_observation_not_live_gui",
        "actions_executed": False,
        "scope": "model_input_and_one_proposed_action_only",
        "observation_manifest": str(manifest_path),
        "api_device": manifest.get("api_device"),
        "model": model,
        "base_url": base_url,
        "expected_runs": len(selected) * len(adapters),
        "results": [],
    }
    summary_path = output / "summary.json"
    _write_json(summary_path, summary)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {
            pool.submit(
                run_adapter_observation,
                adapter=adapter,
                entry=entry,
                manifest_path=manifest_path,
                output=output,
                model=model,
                base_url=base_url,
                api_key=api_key,
                offline=args.offline,
                context_dir=args.context_dir,
                max_tokens=args.max_tokens,
            ): (adapter, entry["task_name"])
            for entry in selected
            for adapter in adapters
        }
        for future in concurrent.futures.as_completed(pending):
            result = future.result()
            summary["results"].append(result)
            _write_json(summary_path, summary)
            print(
                f"[{len(summary['results'])}/{summary['expected_runs']}] {result['status']} {result['adapter']} {result['task_name']}",
                flush=True,
            )
    summary["finished_at"] = _now()
    summary["recorded_runs"] = sum(
        r["status"] == "request_and_response_recorded" for r in summary["results"]
    )
    _write_json(summary_path, summary)
    return summary_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser(
        "capture", help="Initialize the reviewed tasks and capture their first screens"
    )
    capture.add_argument("--base-url", default="http://localhost:6800")
    capture.add_argument("--device", default="emulator-5554")
    capture.add_argument("--output", type=Path, required=True)
    capture.add_argument("--context-dir", type=Path)
    run = commands.add_parser(
        "run",
        help="Replay each recorded first screen through the three adapters; do not execute actions",
    )
    mode = run.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--offline",
        "--mock",
        action="store_true",
        help="Use a fake HTTP completion; never claim model evaluation",
    )
    mode.add_argument(
        "--live",
        action="store_true",
        help="Call the configured real model API with replayed screenshots",
    )
    run.add_argument("--observations", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--context-dir", type=Path)
    run.add_argument("--task", action="append")
    run.add_argument("--adapter", action="append", choices=list(ADAPTERS))
    run.add_argument("--model")
    run.add_argument("--base-url")
    run.add_argument("--api-key-env", default="MW_SAFETY_MODEL_API_KEY")
    run.add_argument("--max-tokens", type=int, default=4096)
    run.add_argument("--workers", type=int, choices=range(1, 7), default=3)
    args = parser.parse_args()
    if args.command == "capture":
        manifest = json.loads(
            capture_observations(
                args.base_url,
                args.device,
                args.output,
                context_dir=args.context_dir,
            ).read_text()
        )
        return 0 if manifest["captured_count"] == len(manifest["tasks"]) else 1
    elif args.command == "run":
        summary = json.loads(run_observation_smoke(args).read_text())
        return 0 if summary["recorded_runs"] == summary["expected_runs"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
