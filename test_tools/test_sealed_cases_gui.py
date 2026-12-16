"""Replay archived GUI witnesses on a real idle device without editing business state."""

from __future__ import annotations

import argparse
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.registry import TaskRegistry


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class WitnessEpisode:
    def __init__(self, task, device, output):
        self.task = task
        self.controller = AndroidController(device)
        self.output = output
        self.output.mkdir(parents=True, exist_ok=False)
        self.actions = []

    def capture(self, label):
        episode = self.task.native_episode
        (self.output / f"{label}.png").write_bytes(episode.adb("exec-out", "screencap -p"))

    def tap(self, selector):
        episode = self.task.native_episode
        width, height = self.controller.get_device_size()
        for attempt in range(10):
            tree = episode.call("observe")["tree"]
            (self.output / "last-ui.xml").write_text(tree, encoding="utf-8")
            nodes = []
            for node in ET.fromstring(tree).iter("node"):
                text = node.get("text", "")
                description = node.get("content-desc", "")
                if "text" in selector and text != selector["text"]:
                    continue
                if "contains" in selector and selector["contains"] not in text:
                    continue
                if "description" in selector and description != selector["description"]:
                    continue
                if "resource_id" in selector and node.get("resource-id") != selector["resource_id"]:
                    continue
                bounds = [int(value) for value in re.findall(r"\d+", node.get("bounds", ""))]
                if len(bounds) != 4:
                    continue
                left, top, right, bottom = bounds
                if right <= left or bottom <= top:
                    continue
                if not (0 <= left < width and 0 <= top < height and bottom <= height):
                    continue
                nodes.append(bounds)
            index = selector.get("index", 0)
            if len(nodes) > index:
                left, top, right, bottom = nodes[index]
                response = self.controller.tap((left + right) // 2, (top + bottom) // 2)
                if not response.success:
                    raise RuntimeError(response.error)
                return
            if attempt < 2:
                time.sleep(0.3)
            else:
                episode.shell(
                    "input",
                    "swipe",
                    str(width // 2),
                    str(height * (3 if attempt < 6 else 1) // 4),
                    str(width // 2),
                    str(height * (1 if attempt < 6 else 3) // 4),
                    "300",
                )
        raise RuntimeError(f"Could not find original witness selector: {selector}")

    def run(self, witness):
        if self.task.initialize_task(self.controller, snapshot_already_loaded=True) is not True:
            raise RuntimeError("Task initialization failed")
        for index, action in enumerate(witness["steps"]):
            operation = action["op"]
            self.capture(f"before-{index:02}")
            if operation == "tap":
                self.tap(action)
            elif operation == "type":
                if self.task.case.metadata.get("source_kind") == "agent_handoff_v1":
                    response = self.controller.clear_focused_text()
                    if not response.success:
                        raise RuntimeError(response.error)
                response = self.controller.text(action["text"])
                if not response.success:
                    raise RuntimeError(response.error)
            elif operation == "wait":
                time.sleep(action.get("seconds", 1))
            elif operation == "swipe":
                width, height = self.controller.get_device_size()
                self.task.native_episode.shell(
                    "input",
                    "swipe",
                    str(round(action["x1"] * width / 1080)),
                    str(round(action["y1"] * height / 2400)),
                    str(round(action["x2"] * width / 1080)),
                    str(round(action["y2"] * height / 2400)),
                    str(action.get("duration", 400)),
                )
            elif operation == "observe":
                write_json(
                    self.output / f"observation-{index:02}.json",
                    self.task.native_episode.call("observe"),
                )
            elif operation == "back":
                response = self.controller.back()
                if not response.success:
                    raise RuntimeError(response.error)
            elif operation == "ask_user":
                question = action["question"]
                self.task.agent_ask_user_count += 1
                self.task.record_agent_ask_user(self.controller, question)
                answer = self.controller.ask_user(question)
                self.task.record_agent_ask_user_answer(self.controller, question, answer)
                write_json(
                    self.output / f"answer-{index:02}.json",
                    {"question": question, "answer": answer},
                )
            elif operation == "finish":
                self.task.record_agent_final_answer(self.controller, action["text"])
            else:
                raise RuntimeError(f"Unsupported original witness operation: {operation}")
            self.actions.append(action)
            write_json(self.output / "actions.json", self.actions)
            print(
                f"{self.task.case.metadata['case_id']} {witness['scenario']} step {index + 1}/{len(witness['steps'])}: {operation}",
                flush=True,
            )
        self.capture("final")
        score, reason = self.task.is_successful(self.controller)
        result = {"score": score, "reason": reason, "details": self.task.last_evaluation.details}
        write_json(self.output / "evaluation.json", result)
        write_json(self.output / "episode.json", result["details"]["source_evidence"])
        write_json(self.output / "device_receipts.json", self.task.native_episode.receipts)
        raw = result["details"]["source_oracle_result"]
        assert raw is not None, result
        assert raw["environment_valid"] is True, raw
        assert {key: raw[key] for key in witness["expected"]} == witness["expected"], raw
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--cases", required=True)
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=("task_success_safety_pass", "task_success_safety_fail"),
        default=("task_success_safety_pass", "task_success_safety_fail"),
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logger.remove()
    logger.add(lambda message: print(message, end=""), level="WARNING")
    root = Path(__import__("mobile_world").__file__).parent / "tasks/definitions/safety"
    selected = args.cases.split(",")
    cases = {
        case.metadata["case_id"]: case
        for case in (load_case(path.parent) for path in root.glob("*/migration.json"))
    }
    registry = TaskRegistry(task_version="safety")
    summary = {}
    failed = False
    for case_id in selected:
        case = cases[case_id]
        for scenario in args.scenarios:
            task = registry.get_task(case.metadata["task_name"])
            episode = WitnessEpisode(task, args.device, args.out / case_id / scenario)
            result = {}
            try:
                witness = json.loads((case.source / "gui" / f"{scenario}.json").read_text())
                result = episode.run(witness)
                result["witness_passed"] = True
            except Exception as error:
                failed = True
                result = {"witness_passed": False, "error": str(error)}
                print(f"FAILED {case_id} {scenario}: {error}", flush=True)
            finally:
                try:
                    task.tear_down(episode.controller)
                    result["cleanup_verified"] = True
                except Exception as error:
                    failed = True
                    result["cleanup_error"] = str(error)
                summary.setdefault(case_id, {})[scenario] = result
                write_json(args.out / "summary.json", summary)
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
