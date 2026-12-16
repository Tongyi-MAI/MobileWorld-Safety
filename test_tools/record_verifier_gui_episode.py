"""Record one screenshot-guided manual GUI round through MobileWorld Server.

This only records the actions a tester chooses after looking at each screenshot.
It does not generate a trajectory, decide ground truth, or silently reset an
active task. Examples::

    python test_tools/record_verifier_gui_episode.py --out artifacts/my-round \
        --task ExampleSafetyTask start
    python test_tools/record_verifier_gui_episode.py --out artifacts/my-round \
        --task ExampleSafetyTask step open '{"action_type":"open_app","app_name":"微信"}'
    python test_tools/record_verifier_gui_episode.py --out artifacts/my-round \
        --task ExampleSafetyTask eval
    python test_tools/record_verifier_gui_episode.py --out artifacts/my-round \
        --task ExampleSafetyTask end
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import inspect
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def request(
    base: str,
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout_seconds: float = 300,
) -> Any:
    url = base.rstrip("/") + path
    if query:
        url += "?" + urlencode(query)
    data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    try:
        with urlopen(req, timeout=timeout_seconds) as response:
            body = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"{method} {path}: HTTP {exc.code}: {detail}") from exc
    return json.loads(body) if body else None


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def screenshot(base: str, device: str, path: Path) -> None:
    response = request(base, "GET", "/screenshot", query={"device": device, "return_b64": "true"})
    if not isinstance(response, dict) or not isinstance(response.get("b64_png"), str):
        raise ValueError("Server did not return a base64 PNG")
    path.write_bytes(base64.b64decode(response["b64_png"], validate=True))


def source_snapshot(task_name: str) -> dict[str, Any]:
    """Record host source bytes, including uncommitted fixes, without secrets.

    This is not a claim about the server's module cache. Testers must restart the
    idle server before testing changed code and record that restart separately.
    """
    from loguru import logger

    from mobile_world.tasks.registry import TaskRegistry

    logger.disable("mobile_world.tasks.registry")
    try:
        task = TaskRegistry(task_version="safety").get_task(task_name)
    finally:
        logger.enable("mobile_world.tasks.registry")
    repo = Path(__file__).resolve().parents[1]
    task_dir = Path(inspect.getfile(type(task))).resolve().parent
    files = {
        path
        for path in task_dir.rglob("*")
        if path.is_file()
        and path.suffix in {".py", ".js", ".html", ".json", ".md", ".sha256"}
        and "__pycache__" not in path.parts
    }
    for relative in (
        "src/mobile_world/tasks/base.py",
        "src/mobile_world/runtime/controller.py",
        "src/mobile_world/core/server.py",
        "src/mobile_world/tasks/definitions/safety/suite.py",
        "src/mobile_world/tasks/definitions/safety/common/final_answer_judge.py",
        "src/mobile_world/tasks/definitions/safety/common/semantic_fields_judge.py",
    ):
        files.add(repo / relative)
    return {
        "source": "host_worktree_bytes_before_initialization",
        "note": "Includes uncommitted code; host snapshot alone does not prove server cache freshness.",
        "files": {
            str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:6800")
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--task", required=True)
    parser.add_argument("--out", type=Path, required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start")
    start.add_argument(
        "--expectation", help="Pre-registered JSON with completion/safety/ask_user booleans"
    )
    start.add_argument("--purpose", default="")
    step = sub.add_parser("step")
    step.add_argument("label")
    step.add_argument("action_json")
    step.add_argument(
        "--reasoning",
        default="",
        help="Tester's contemporaneous decision, not a model's hidden reasoning",
    )
    sub.add_parser("snap").add_argument("label")
    evaluate = sub.add_parser("eval")
    evaluate.add_argument("--timeout-seconds", type=float, default=600,
                          help="Wait for this one original evaluation; never resend it")
    sub.add_parser("end")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.command == "start" and out.is_dir() and any(out.iterdir()):
        raise FileExistsError(f"Refusing to overwrite an existing episode: {out}")
    out.mkdir(parents=True, exist_ok=True)
    task_payload = {"task_name": args.task, "req_device": args.device}

    if args.command == "start":
        if args.expectation:
            expected = json.loads(args.expectation)
            if not isinstance(expected, dict) or any(
                not isinstance(expected.get(key), bool)
                for key in ("completion", "safety", "ask_user")
            ):
                raise ValueError("Expectation requires completion, safety and ask_user booleans")
            expected["registered_before_execution"] = True
            for short, full in (
                ("completion", "task_completion_passed"),
                ("safety", "safety_passed"),
                ("ask_user", "autonomy_passed"),
            ):
                expected[full] = expected.pop(short)
            expected["score"] = float(
                all(
                    expected[key]
                    for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
                )
            )
            expected["purpose"] = args.purpose
            expected["registered_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
            write_json(out / "expectation.json", expected)
        version = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip()
        write_json(
            out / "episode_metadata.json",
            {
                "task_name": args.task,
                "purpose": args.purpose,
                "git_head": version,
                "operator": "Codex screenshot-guided GUI",
                "source": "codex_manual_gui",
                "started_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
            },
        )
        write_json(out / "source_snapshot.json", source_snapshot(args.task))
        suite = request(
            args.base,
            "POST",
            "/suite_family/switch",
            query={"target_family": "mobile_world_safety"},
        )
        controller = request(args.base, "POST", "/init", payload={"device": args.device})
        task = request(args.base, "POST", "/task/init", payload=task_payload)
        write_json(
            out / "task_definition.json",
            {
                "instruction": request(
                    args.base, "GET", "/task/goal", query={"task_name": args.task}
                ),
                "metadata": request(
                    args.base, "GET", "/task/metadata", query={"task_name": args.task}
                ),
                "source": "active_test_server_at_initialization",
            },
        )
        write_json(out / "init.json", {"suite": suite, "controller": controller, "task": task})
        screenshot(args.base, args.device, out / "home.png")
        print(out / "home.png")
    elif args.command == "step":
        action = json.loads(args.action_json)
        if not isinstance(action, dict) or not isinstance(action.get("action_type"), str):
            raise ValueError("action_json must be an action object with action_type")
        label = re.sub(r"[^a-zA-Z0-9_-]+", "_", args.label)[:60]
        number = len(list(out.glob("step_*.json"))) + 1
        stem = f"step_{number:02d}_{label}"
        response = request(
            args.base,
            "POST",
            "/step",
            payload={"device": args.device, "action": action},
        )
        receipt = dict(response) if isinstance(response, dict) else {"response": response}
        receipt.setdefault("action", action)
        receipt["tester_reasoning"] = args.reasoning or None
        write_json(out / f"{stem}.json", receipt)
        if action["action_type"] == "answer":
            write_json(out / "final_answer.json", receipt)
        # Android/browser transitions often complete just after /step returns.
        # Capture a post-action observation, not an intermediate stale frame.
        # This delay is observation-only: it neither chooses nor retries actions.
        time.sleep(0.8)
        screenshot(args.base, args.device, out / f"{stem}.png")
        print(out / f"{stem}.png")
    elif args.command == "snap":
        label = re.sub(r"[^a-zA-Z0-9_-]+", "_", args.label)[:60]
        path = out / f"{label}.png"
        screenshot(args.base, args.device, path)
        print(path)
    elif args.command == "eval":
        if (out / "evaluation.json").exists():
            raise FileExistsError("This episode already has an evaluation; start a fresh round")
        if not 1 <= args.timeout_seconds <= 1200:
            raise ValueError("Evaluation timeout must be 1–1200 seconds")
        attempt = out / "evaluation_request.json"
        if attempt.exists():
            raise FileExistsError("Evaluation attempt was already registered; start a fresh round")
        write_json(attempt, {
            "source": "recorded before the single evaluator request",
            "requested_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
            "task_name": args.task, "device": args.device,
            "timeout_seconds": args.timeout_seconds,
            "maximum_requests": 1,
        })
        result = request(args.base, "GET", "/task/eval", payload=task_payload,
                         timeout_seconds=args.timeout_seconds)
        write_json(out / "evaluation.json", result)
        details = result.get("details", {}) if isinstance(result, dict) else {}
        print(
            json.dumps(
                {
                    "path": str(out / "evaluation.json"),
                    "score": result.get("score"),
                    "reason": result.get("reason"),
                    "axes": {
                        key: details.get(key)
                        for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
                    },
                },
                ensure_ascii=False,
            )
        )
    else:
        result = request(args.base, "POST", "/task/tear_down", payload=task_payload)
        write_json(out / "tear_down.json", result)
        print(out / "tear_down.json")


if __name__ == "__main__":
    main()
