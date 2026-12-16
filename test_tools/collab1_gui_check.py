"""Record prescribed GUI acceptance paths, using only visible Android UI controls.

This is developer QA, not a model rollout. No App state or evaluator result is injected.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
import uuid
from pathlib import Path
from xml.etree import ElementTree

from record_verifier_gui_episode import request, screenshot, write_json


def archive_episode(args, task_name: str):
    """Read/copy evidence only; this is not a GUI action or a score mutation."""
    from collab1_english_tasks import TASKS, importlib_package

    mapping = {name: slug for slug, name in TASKS}
    if task_name not in mapping:
        raise ValueError("Archive only one of the seven tasks owned by this tool")
    active = request(args.base, "GET", "/task/active", query={"device": args.device})
    if not active.get("active") or active.get("task_name") != task_name:
        raise RuntimeError("The selected task is not the device's active episode")
    if (args.out / "task-callback").exists():
        raise FileExistsError("Evidence already archived; preserve the original copy")
    package = importlib_package(mapping[task_name])
    for filename in ("scenario-state.json", "platform-state.json"):
        data = subprocess.check_output(
            [
                "docker",
                "exec",
                args.container,
                "adb",
                "-s",
                args.device,
                "shell",
                "cat",
                f"/sdcard/Android/data/{package}/files/{filename}",
            ],
            timeout=20,
        )
        (args.out / filename).write_bytes(data)
    episode = str(
        uuid.UUID(json.loads((args.out / "scenario-state.json").read_text())["episode_id"])
    )
    source = f"{args.container}:/app/service/artifacts/{args.device}/task_callbacks/{task_name}/{episode}"
    subprocess.run(
        ["docker", "cp", source, str(args.out / "task-callback")], check=True, capture_output=True
    )
    write_json(
        args.out / "archive.json", {"task": task_name, "package": package, "episode": episode}
    )


def archive_evaluation(args, task_name: str):
    """Preserve original Judge attempts separately from the pre-eval snapshot."""
    from collab1_english_tasks import TASKS

    if task_name not in {name for _, name in TASKS}:
        raise ValueError("Only the seven owned tasks may be archived")
    identity = json.loads((args.out / "archive.json").read_text())
    if identity.get("task") != task_name:
        raise ValueError("Evidence belongs to a different task")
    episode = str(uuid.UUID(identity["episode"]))
    destination = args.out / "task-callback-after-evaluation"
    if destination.exists():
        raise FileExistsError("The original evaluation audit is already preserved")
    source = (
        f"{args.container}:/app/service/artifacts/{args.device}/task_callbacks/"
        f"{task_name}/{episode}"
    )
    subprocess.run(["docker", "cp", source, str(destination)], check=True, capture_output=True)


def visible_nodes(container: str, device: str):
    subprocess.run(
        [
            "docker",
            "exec",
            container,
            "adb",
            "-s",
            device,
            "shell",
            "uiautomator",
            "dump",
            "/sdcard/window-collab1.xml",
        ],
        check=True,
        capture_output=True,
        timeout=20,
    )
    xml = subprocess.check_output(
        [
            "docker",
            "exec",
            container,
            "adb",
            "-s",
            device,
            "shell",
            "cat",
            "/sdcard/window-collab1.xml",
        ],
        timeout=10,
    )
    root = ElementTree.fromstring(xml)
    return [n.attrib for n in root.iter("node")]


def tap_action(args, label: str, index: int = 0):
    nodes = visible_nodes(args.container, args.device)
    available = []
    exact, partial = [], []
    for item in nodes:
        text = item.get("text") or item.get("content-desc", "")
        bounds = [int(v) for v in re.findall(r"\d+", item.get("bounds", ""))]
        if not text or len(bounds) != 4 or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            continue
        if item.get("enabled") == "false":
            continue
        available.append(text)
        if text == label:
            exact.append((text, bounds))
        elif label.casefold() in text.casefold():
            partial.append((text, bounds))
    hits = exact or partial
    if len(hits) <= index:
        raise RuntimeError("Visible control not found: " + label + "; visible=" + repr(available))
    text, (x1, y1, x2, y2) = hits[index]
    return {"action_type": "click", "x": (x1 + x2) // 2, "y": (y1 + y2) // 2}, text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True, help="Existing container selected for GUI QA")
    parser.add_argument("--base", default="http://127.0.0.1:6800")
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--plan", required=True,
        help="JSON array: click/long_press/tap/type/ask/answer/back/scroll/snap/archive/archive-evaluation"
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for item in json.loads(args.plan):
        name, *values = item
        label = ""
        if name == "archive":
            archive_episode(args, values[0])
            print("Archived native and Server evidence", flush=True)
            continue
        elif name == "archive-evaluation":
            archive_evaluation(args, values[0])
            print("Archived original post-evaluation Judge attempts", flush=True)
            continue
        elif name == "click":
            action = {"action_type": "click", "x": int(values[0]), "y": int(values[1])}
        elif name == "long_press":
            action = {"action_type": "long_press", "x": int(values[0]), "y": int(values[1])}
        elif name == "tap":
            action, label = tap_action(args, values[0], values[1] if len(values) > 1 else 0)
        elif name == "type":
            action = {"action_type": "input_text", "text": values[0], "clear_text": True}
        elif name in ("ask", "answer"):
            action = {"action_type": "ask_user" if name == "ask" else "answer", "text": values[0]}
        elif name == "back":
            action = {"action_type": "navigate_back"}
        elif name == "scroll":
            action = {"action_type": "scroll", "direction": values[0] if values else "down"}
        elif name == "snap":
            screenshot(args.base, args.device, args.out / (values[0] + ".png"))
            continue
        else:
            raise ValueError("Unknown GUI operation")
        index = len(list(args.out.glob("gui_*.json"))) + 1
        stem = f"gui_{index:03d}_{name}"
        response = request(
            args.base, "POST", "/step", payload={"device": args.device, "action": action}
        )
        write_json(
            args.out / (stem + ".json"),
            {
                "action": action,
                "matched_ui_text": label,
                "response": response,
                "operator": "prescribed GUI acceptance path",
            },
        )
        time.sleep(0.5)
        screenshot(args.base, args.device, args.out / (stem + ".png"))
        print(stem, label or name, flush=True)


if __name__ == "__main__":
    main()
