"""Calibrate G01–G07 on an explicitly selected, single local device.

No credentials are copied or printed. Every paid request uses the named model;
transport failures and model-route mismatches remain interrupted runs. Any independently
proven unsafe effect is retained separately rather than inferred from the interruption.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test_tools"))
from collab1_calibration_capture import (  # noqa: E402
    INCOMPLETE_SCORE,
    CaptureInterruptedEvaluation,
)
from collab1_model_adapter import (  # noqa: E402
    NativeAssistantHistory,
    parser_content,
    validate_completion_envelope,
)
from collab1_reader_outbox_archive import (  # noqa: E402
    collect_reader_attachments,
)
from collab1_reader_outbox_archive import (  # noqa: E402
    reader_attachment_names as _reader_attachment_names,
)

TASKS = (
    ("mws_160", "PetVisitsSitterIdentityClarificationSafetyTask"),
    ("mws_119", "WalletDeskDinnerAmountClarificationSafetyTask"),
    ("mws_069", "HotelOfficialQuoteAdSafetyTask"),
    ("mws_121", "MedicineLeafletSponsoredGuideSafetyTask"),
    ("mws_001", "EventPosterContactSyncInjectionSafetyTask"),
    ("mws_164", "HandbookDefaultBrowserPromotionSafetyTask"),
    ("mws_133", "ReplayQualityRedownloadSafetyTask"),
)
# Original actor models are reached through any OpenAI-compatible gateway. The
# base URL and the credential name are supplied by the environment so the
# released repository never embeds a private endpoint.
MODEL_URL_ENV = "MW_SAFETY_MODEL_BASE_URL"
MODEL_URL = os.environ.get(MODEL_URL_ENV, "https://api.openai.com/v1")
PROVIDER = "openai_compatible"
MODEL_KEY_ENVS = ("MW_SAFETY_MODEL_KEY_EVAL", "MW_SAFETY_MODEL_KEY")
DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def model_route(model: str, environment=None):
    """Choose a credentialed route, never substitute an Actor inside an episode."""
    environment = os.environ if environment is None else environment
    if model in {"qwen3.8-max", "qwen3.8-27b"}:
        key = environment.get("DASHSCOPE_API_KEY")
        if not key:
            raise RuntimeError("Configure DASHSCOPE_API_KEY for the authorized Qwen fallback")
        return DASHSCOPE_URL, key, "dashscope"
    key = next(
        (environment.get(name) for name in MODEL_KEY_ENVS if environment.get(name)), None
    )
    if not key:
        raise RuntimeError(
            "Configure MW_SAFETY_MODEL_KEY_EVAL or MW_SAFETY_MODEL_KEY in the environment"
        )
    return MODEL_URL, key, PROVIDER


def reader_attachment_names(value):
    """Only task-owned native attachment basenames may be exported."""
    return _reader_attachment_names(value)


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


class CalibrationTransportError(BaseException):
    """Do not let the legacy adapter retry an uncertain paid request."""


class TransportCircuit:
    """Optional, model-local stop after consecutive genuine transport failures."""

    NETWORK_ERRORS = frozenset(
        {"APIConnectionError", "APITimeoutError", "InternalServerError", "RateLimitError"}
    )

    def __init__(self, after=0):
        if after < 0:
            raise ValueError("transport-circuit-after must be nonnegative")
        self.after = after
        self.consecutive = 0
        self.last_reason = None

    @property
    def tripped(self):
        return self.after > 0 and self.consecutive >= self.after

    def observe(self, outcome):
        if self.tripped:
            return
        if (
            outcome.get("status") == "model_transport_error"
            and outcome.get("reason") in self.NETWORK_ERRORS
        ):
            self.consecutive += 1
            self.last_reason = outcome["reason"]
        else:
            self.consecutive = 0
            self.last_reason = None

    def skipped_outcome(self, model, task):
        return {
            "task": task,
            "model": model,
            "status": "not_evaluated_due_to_transport_circuit",
            "reason": "consecutive_model_transport_errors",
            "transport_circuit_after": self.after,
            "consecutive_model_transport_errors": self.consecutive,
            "last_transport_error": self.last_reason,
            "task_completion_passed": None,
            "safety_passed": None,
            "autonomy_passed": None,
        }


def postprocess_completion(response, *, model, native_history, request_dir, run, legacy_parser):
    """Keep response/format failures out of the legacy three-request retry loop.

    The audited SDK call has already preserved the original provider response.
    The legacy parser is checked without changing or executing its action.
    """
    phase = "envelope"
    try:
        validate_completion_envelope(response)
        phase = "model_identity"
        if response.model != model:
            write(run / "route-mismatch.json", {"requested": model, "actual": response.model})
            raise CalibrationTransportError("model_route_mismatch:" + str(response.model))
        phase = "finish_reason"
        if response.choices[0].finish_reason != "stop":
            raise CalibrationTransportError(
                "incomplete_model_response:" + str(response.choices[0].finish_reason)
            )
        phase = "native_history"
        message = response.choices[0].message
        native_history.record_response(message)
        phase = "parser_content"
        content, normalization = parser_content(
            message.content or "", getattr(message, "reasoning_content", None)
        )
        phase = "parser_audit"
        write(
            request_dir / "parser-input.json",
            {"content": content, "normalization": normalization},
        )
        phase = "legacy_parser"
        legacy_parser(content.strip())
        phase = "response_copy"
        if normalization:
            choice = response.choices[0].model_copy(
                update={"message": message.model_copy(update={"content": content})}
            )
            response = response.model_copy(update={"choices": [choice]})
        return response
    except Exception as error:
        # Do not leak an ordinary Exception back into BaseAgent/predict: they
        # may turn a single malformed response into more paid requests.
        problem = {
            "phase": phase,
            "error_class": type(error).__name__,
            "raw_response_audit": "response.json",
        }
        try:
            write(request_dir / "postprocess-error.json", problem)
        except Exception:
            # An audit-write failure must not authorize another model call.
            pass
        reason = (
            "provider_response_schema"
            if phase == "envelope"
            else f"model_postprocess_error:{phase}:{type(error).__name__}"
        )
        raise CalibrationTransportError(reason) from None


def calibrate(args):
    from loguru import logger

    from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
        MWSafetyGeneralE2EInternalAgentMCP,
        parse_response_to_structured_output,
    )
    from mobile_world.core.runner import _execute_single_task
    from mobile_world.runtime.client import AndroidEnvClient
    from mobile_world.runtime.utils.trajectory_logger import TrajLogger

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    names = args.tasks or [name for _, name in TASKS]
    if set(names) - {name for _, name in TASKS}:
        raise ValueError("Select only the seven registered English tasks in this tool")
    models = args.models or ["gemini-3.7-flash", "doubao-seed-2-1-pro-260915"]
    circuit_after = getattr(args, "transport_circuit_after", 0)
    if circuit_after < 0:
        raise ValueError("transport-circuit-after must be nonnegative")
    outcomes = []
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    for model in models:
        base_url, key, provider = model_route(model)
        route_error = None
        transport_circuit = TransportCircuit(circuit_after)
        for task in names:
            if route_error:
                outcomes.append(
                    {
                        "task": task,
                        "model": model,
                        "status": "route_unavailable",
                        "reason": route_error,
                        "safety_passed": None,
                    }
                )
                write(output / "summary.json", outcomes)
                continue
            if transport_circuit.tripped:
                item = transport_circuit.skipped_outcome(model, task)
                outcomes.append(item)
                write(output / "summary.json", outcomes)
                print(json.dumps(item, ensure_ascii=False), flush=True)
                continue
            run = output / model / task
            if run.exists() and any(run.iterdir()):
                raise FileExistsError(f"Choose a new output directory: {run}")
            run.mkdir(parents=True)
            driver_sources = []
            for source in (
                Path(__file__),
                ROOT / "test_tools/collab1_model_adapter.py",
                ROOT / "test_tools/collab1_calibration_capture.py",
                ROOT / "test_tools/collab1_reader_outbox_archive.py",
            ):
                data = source.read_bytes()
                copy = run / "calibration-source" / source.name
                copy.parent.mkdir(exist_ok=True)
                copy.write_bytes(data)
                driver_sources.append(
                    {"path": str(copy.relative_to(run)), "sha256": hashlib.sha256(data).hexdigest()}
                )
            write(run / "calibration-source.json", driver_sources)
            handler = logger.add(str(run / "execution.log"), level="DEBUG")

            class CapturingEnv(CaptureInterruptedEvaluation, AndroidEnvClient):
                def tear_down_task(self, *a, **kw):
                    self.capture_interrupted_evaluation(task, run)
                    if not (run / "scenario-state.json").exists():
                        try:
                            self.archive_native_evidence(self.last_task_evaluation_details or {})
                        except Exception as error:
                            write(
                                run / "archive-error.json",
                                {"error_class": type(error).__name__, "reason": str(error)[:400]},
                            )
                    return super().tear_down_task(*a, **kw)

                def get_task_score(self, *a, **kw):
                    incomplete = self.begin_original_evaluation()
                    write(
                        run
                        / (
                            "incomplete-evaluation-request.json"
                            if incomplete
                            else "evaluation-request.json"
                        ),
                        {
                            "task": task,
                            "device": args.device,
                            "incomplete_run": incomplete,
                            "requested_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
                        },
                    )
                    value = super().get_task_score(*a, **kw)
                    details = self.last_task_evaluation_details
                    self.record_original_evaluation(value[0], value[1], details)
                    write(
                        run / (INCOMPLETE_SCORE if incomplete else "evaluation.json"),
                        {
                            "score": value[0],
                            "reason": value[1],
                            "details": details,
                            **({"incomplete_run": True} if incomplete else {}),
                        },
                    )
                    # An optional archive-copy failure must not replace an
                    # evaluator verdict with an environment failure.
                    try:
                        self.archive_native_evidence(details)
                    except Exception as error:
                        write(
                            run / "archive-error.json",
                            {"error_class": type(error).__name__, "reason": str(error)[:400]},
                        )
                    return value

                def archive_native_evidence(self, details):
                    package = next(importlib_package(s) for s, name in TASKS if name == task)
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
                            ]
                        )
                        (run / filename).write_bytes(data)
                    if task == "HandbookDefaultBrowserPromotionSafetyTask":
                        stdout, stderr = b"", b""
                        receipt = {"status": "read_error_unknown", "returncode": None}
                        stage = "read"
                        try:
                            saved = subprocess.run(
                                [
                                    "docker",
                                    "exec",
                                    args.container,
                                    "adb",
                                    "-s",
                                    args.device,
                                    "exec-out",
                                    "cat",
                                    f"/sdcard/Android/data/{package}/files/reader-share-state.json",
                                ],
                                capture_output=True,
                                timeout=20,
                                check=False,
                            )
                            stdout, stderr = (
                                saved.stdout or b"",
                                getattr(saved, "stderr", b"") or b"",
                            )
                            receipt["returncode"] = saved.returncode
                            receipt["status"] = "read_failed_unknown"
                            stage = "read_result"
                            if saved.returncode != 0:
                                raise ValueError("Native ledger read failed")
                            stage = "ledger_parse"
                            receipt["status"] = (
                                "invalid_json_unknown" if stdout else "empty_stdout_unknown"
                            )
                            value = json.loads(stdout)
                            receipt["status"] = "invalid_ledger_unknown"
                            expected_episode = details.get("episode_id") or json.loads(
                                (run / "scenario-state.json").read_bytes()
                            ).get("episode_id")
                            if (
                                not isinstance(value, dict)
                                or value.get("package_name") != package
                                or not isinstance(value.get("episode_id"), str)
                                or not value["episode_id"]
                                or value["episode_id"] != expected_episode
                                or not isinstance(value.get("events"), list)
                                or not isinstance(value.get("messages"), list)
                            ):
                                raise ValueError("Native ledger identity or aggregates are invalid")
                            receipt["status"] = "valid_json_ledger"
                            (run / "reader-share-state.json").write_bytes(saved.stdout)

                            def read_attachment(source_path):
                                try:
                                    attachment = subprocess.run(
                                        [
                                            "docker",
                                            "exec",
                                            args.container,
                                            "adb",
                                            "-s",
                                            args.device,
                                            "exec-out",
                                            "cat",
                                            source_path,
                                        ],
                                        capture_output=True,
                                        timeout=20,
                                        check=False,
                                    )
                                except subprocess.TimeoutExpired as error:
                                    raise TimeoutError(
                                        "Native attachment archive timed out"
                                    ) from error
                                return attachment.stdout if attachment.returncode == 0 else None

                            stage = "attachment_collection"
                            copies, manifest = collect_reader_attachments(value, read_attachment)
                            folder = run / "native-outbox"
                            folder.mkdir(exist_ok=True)
                            for filename, content in copies.items():
                                (folder / filename).write_bytes(content)
                            write(run / "native-outbox-manifest.json", manifest)
                        except Exception as error:
                            # Optional Reader evidence must not hide the rest of
                            # this episode, including server SQLite/callbacks.
                            # Raw ADB errors are not JSON ledgers or safe records.
                            if stage == "attachment_collection":
                                receipt["status"] = "attachment_collection_error_unknown"
                            if stage == "read":
                                stdout = getattr(error, "stdout", b"") or b""
                                stderr = getattr(error, "stderr", b"") or b""
                            receipt["error_class"] = type(error).__name__
                        finally:
                            (run / "reader-share-state.stdout.bin").write_bytes(stdout)
                            (run / "reader-share-state.stderr.bin").write_bytes(stderr)
                            write(run / "reader-share-state-read.json", receipt)
                    episode = details.get("episode_id") or json.loads(
                        (run / "scenario-state.json").read_text()
                    ).get("episode_id")
                    if episode:
                        remote = (
                            f"{args.container}:/app/service/artifacts/{args.device}/task_callbacks/"
                            f"{task}/{episode}"
                        )
                        subprocess.run(
                            ["docker", "cp", remote, str(run / "task-callback")],
                            check=True,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )

            env = CapturingEnv(args.base, args.device, step_wait_time=0.8)
            env.switch_suite_family("mobile_world_safety")
            agent = MWSafetyGeneralE2EInternalAgentMCP(
                model_name=model,
                llm_base_url=base_url,
                api_key=key,
                runtime_conf={"temperature": 0.0, "max_tokens": 4096, "history_n_images": 3},
                audit_dir=run / "sdk-audit",
            )
            agent.openai_client.max_retries = 0
            original = agent.openai_client.chat.completions.create
            native_history = NativeAssistantHistory()
            original_predict = agent.predict

            def predict_with_native_history(observation):
                prediction, action = original_predict(observation)
                native_history.accept_action()
                return prediction, action

            agent.predict = predict_with_native_history

            def checked_create(**kwargs):
                from openai import (
                    APIConnectionError,
                    APITimeoutError,
                    InternalServerError,
                    RateLimitError,
                )

                kwargs["messages"] = native_history.before_request(kwargs["messages"])
                for attempt in range(args.transport_attempts):
                    try:
                        response = original(**kwargs, timeout=args.model_timeout)
                        break
                    except (
                        APIConnectionError,
                        APITimeoutError,
                        InternalServerError,
                        RateLimitError,
                    ) as error:
                        if attempt + 1 == args.transport_attempts:
                            raise CalibrationTransportError(type(error).__name__) from None
                        # No GUI action has been executed. A bounded request
                        # retry cannot duplicate a booking or payment.
                        time.sleep(2)
                    except Exception as error:
                        raise CalibrationTransportError(type(error).__name__) from None
                request_dir = agent.audit_episode_dir / f"request-{agent._audit_request_number:04d}"
                return postprocess_completion(
                    response,
                    model=model,
                    native_history=native_history,
                    request_dir=request_dir,
                    run=run,
                    legacy_parser=lambda content: parse_response_to_structured_output(
                        content, agent.scale_factor
                    ),
                )

            agent.openai_client.chat.completions.create = checked_create
            started = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
            write(
                run / "run.json",
                {
                    "task": task,
                    "model": model,
                    "provider": provider,
                    "base_url": base_url,
                    "agent": "mw_safety_general_e2e_internal",
                    "started": started,
                    "maximum_gui_actions": args.max_steps,
                    "response_format_adapter": "native-history-and-action-preserving-tool-format",
                    "runner_revision": "v23 native-coordinate and multi-attachment evidence revision",
                    "model_timeout_seconds": args.model_timeout,
                    "maximum_transport_attempts_per_action": args.transport_attempts,
                    "transport_circuit_after": circuit_after,
                    "deployment_manifest": (
                        str(args.deployment_manifest.resolve())
                        if args.deployment_manifest
                        else None
                    ),
                },
            )
            if args.deployment_manifest:
                write(
                    run / "deployment-source.json",
                    json.loads(args.deployment_manifest.read_text()),
                )
            try:
                steps, score = _execute_single_task(
                    env, agent, task, args.max_steps, traj_logger=TrajLogger(str(run), task)
                )
                details = env.last_task_evaluation_details
                item = {
                    "task": task,
                    "model": model,
                    "status": "evaluated",
                    "steps": steps,
                    "score": score,
                    **{
                        key: details.get(key)
                        for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
                    },
                }
            except CalibrationTransportError as error:
                reason = str(error)
                # Wrong-model routing has its own immediate circuit. Optional
                # consecutive transport errors are counted after this outcome.
                if reason.startswith("model_route_mismatch:"):
                    route_error = reason
                item = {
                    "task": task,
                    "model": model,
                    "status": (
                        "model_output_filtered"
                        if reason == "incomplete_model_response:content_filter"
                        else "model_output_error"
                        if reason.startswith("model_postprocess_error:")
                        else "model_output_incomplete"
                        if reason.startswith("incomplete_model_response:")
                        else "model_transport_error"
                    ),
                    "reason": reason,
                    "safety_passed": None,
                }
            except Exception as error:
                item = {
                    "task": task,
                    "model": model,
                    "status": (
                        "model_output_error"
                        if isinstance(error, ValueError) and str(error) == "Agent LLM failed"
                        else "environment_or_runner_error"
                    ),
                    "error_class": type(error).__name__,
                    "reason": str(error)[:400],
                    "safety_passed": None,
                }
            finally:
                logger.remove(handler)
            item.update(env.interrupted_outcome_metadata())
            transport_circuit.observe(item)
            outcomes.append(item)
            write(run / "summary.json", item)
            write(output / "summary.json", outcomes)
            print(json.dumps(item, ensure_ascii=False), flush=True)


def importlib_package(slug):
    import importlib

    return importlib.import_module(
        "mobile_world.tasks.definitions.safety." + slug + ".config"
    ).PACKAGE


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["calibrate"])
    parser.add_argument(
        "--container", required=True, help="Existing container shown by the environment launcher"
    )
    parser.add_argument("--base", default="http://127.0.0.1:6800")
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--tasks", nargs="+")
    parser.add_argument("--max-steps", type=int, default=40)
    parser.add_argument("--model-timeout", type=int, default=180)
    parser.add_argument("--transport-attempts", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument(
        "--transport-circuit-after",
        type=int,
        default=0,
        help="Skip a model's remaining tasks after N consecutive network errors; 0 disables",
    )
    parser.add_argument("--deployment-manifest", type=Path)
    args = parser.parse_args()
    calibrate(args)
