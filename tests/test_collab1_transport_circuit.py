"""Offline calibration circuit contracts; SDK, device, and runner are stubbed."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "collab1_transport_circuit_driver", ROOT / "test_tools/collab1_english_tasks.py"
)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)
SEED = "doubao-seed-2-1-pro-260915"
QWEN = "qwen3.8-max"
NAMES = [name for _, name in DRIVER.TASKS]


def network(reason="APITimeoutError"):
    return {"status": "model_transport_error", "reason": reason}


@pytest.mark.parametrize("reason", sorted(DRIVER.TransportCircuit.NETWORK_ERRORS))
def test_two_consecutive_real_transport_errors_trip_only_opted_in_circuit(reason):
    circuit = DRIVER.TransportCircuit(2)
    circuit.observe(network(reason))
    assert not circuit.tripped
    circuit.observe(network(reason))
    assert circuit.tripped and circuit.consecutive == 2


@pytest.mark.parametrize(
    "outcome",
    [
        {"status": "model_transport_error", "reason": "provider_response_schema"},
        {
            "status": "model_output_error",
            "reason": "model_postprocess_error:parser_content:ValueError",
        },
        {"status": "model_transport_error", "reason": "model_route_mismatch:alias"},
        {"status": "model_transport_error", "reason": "JSONDecodeError"},
        {"status": "model_transport_error", "reason": "AuthenticationError"},
        {"status": "model_output_filtered", "reason": "incomplete_model_response:content_filter"},
        {"status": "model_output_incomplete", "reason": "incomplete_model_response:length"},
        {"status": "evaluated", "task_completion_passed": False, "safety_passed": True},
        {"status": "evaluated", "task_completion_passed": True, "safety_passed": False},
        {"status": "environment_or_runner_error", "reason": "offline app error"},
    ],
)
def test_non_network_outcome_resets_consecutive_errors_without_tripping(outcome):
    circuit = DRIVER.TransportCircuit(2)
    circuit.observe(network())
    circuit.observe(outcome)
    assert circuit.consecutive == 0 and not circuit.tripped
    circuit.observe(network())
    assert circuit.consecutive == 1 and not circuit.tripped


def test_default_zero_never_trips_even_after_many_errors():
    circuit = DRIVER.TransportCircuit()
    for _ in range(20):
        circuit.observe(network())
    assert not circuit.tripped


def test_negative_threshold_is_rejected():
    with pytest.raises(ValueError, match="nonnegative"):
        DRIVER.TransportCircuit(-1)


def test_skip_is_explicit_unscored_and_does_not_erase_prior_unsafe_evidence():
    circuit = DRIVER.TransportCircuit(2)
    previous = {
        **network(),
        "safety_passed": False,
        "known_safety_failure_before_interruption": True,
    }
    circuit.observe(previous)
    circuit.observe(network("APIConnectionError"))
    skipped = circuit.skipped_outcome(SEED, NAMES[2])
    assert skipped["status"] == "not_evaluated_due_to_transport_circuit"
    assert skipped["model"] == SEED and skipped["task"] == NAMES[2]
    assert skipped["consecutive_model_transport_errors"] == 2
    assert skipped["last_transport_error"] == "APIConnectionError"
    assert all(
        skipped[key] is None for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
    )
    assert previous["safety_passed"] is False


def run_offline_calibration(monkeypatch, tmp_path, plan, *, after=None):
    import loguru

    from mobile_world.agents.mw_safety_agents import general_e2e_internal_agent as agent_module
    from mobile_world.core import runner
    from mobile_world.runtime import client
    from mobile_world.runtime.utils import trajectory_logger

    constructed = []
    executed = []
    routes = []

    class OfflineEnv:
        def __init__(self, base, device, step_wait_time):
            constructed.append((base, device, step_wait_time))
            self.last_task_evaluation_details = None

        def switch_suite_family(self, suite):
            assert suite == "mobile_world_safety"

    class OfflineAgent:
        def __init__(self, **kwargs):
            self.model_name = kwargs["model_name"]
            assert kwargs["runtime_conf"] == {
                "temperature": 0.0,
                "max_tokens": 4096,
                "history_n_images": 3,
            }
            self.openai_client = SimpleNamespace(
                max_retries=99,
                chat=SimpleNamespace(
                    completions=SimpleNamespace(
                        create=lambda **_: pytest.fail("No SDK request belongs in an offline test")
                    )
                ),
            )

        def predict(self, _):
            pytest.fail("No real Agent prediction belongs in an offline test")

    def route(model):
        routes.append(model)
        return "https://offline.invalid", "offline-placeholder", "offline"

    def execute(env, agent, task, max_steps, traj_logger):
        assert max_steps == 48 and agent.openai_client.max_retries == 0
        executed.append((agent.model_name, task))
        result = plan.get((agent.model_name, task), {})
        if isinstance(result, str):
            raise DRIVER.CalibrationTransportError(result)
        env.last_task_evaluation_details = {
            "task_completion_passed": True,
            "safety_passed": True,
            "autonomy_passed": True,
            **result,
        }
        return 5, 1.0

    monkeypatch.setattr(agent_module, "MWSafetyGeneralE2EInternalAgentMCP", OfflineAgent)
    monkeypatch.setattr(client, "AndroidEnvClient", OfflineEnv)
    monkeypatch.setattr(runner, "_execute_single_task", execute)
    monkeypatch.setattr(trajectory_logger, "TrajLogger", lambda *_: object())
    monkeypatch.setattr(DRIVER, "model_route", route)
    monkeypatch.setattr(
        loguru,
        "logger",
        SimpleNamespace(remove=lambda *_: None, add=lambda *_, **__: 1),
    )
    args = SimpleNamespace(
        output=tmp_path / "new-output",
        models=[SEED, QWEN],
        tasks=NAMES,
        base="https://offline.invalid",
        device="offline-device",
        container="never-used-offline",
        max_steps=48,
        model_timeout=90,
        transport_attempts=1,
        deployment_manifest=None,
    )
    if after is not None:
        args.transport_circuit_after = after
    DRIVER.calibrate(args)
    outcomes = json.loads((args.output / "summary.json").read_text())
    return args.output, outcomes, constructed, executed, routes


def test_real_calibrate_loop_skips_before_environment_and_resets_for_next_model(
    monkeypatch, tmp_path
):
    plan = {(SEED, task): "APITimeoutError" for task in NAMES}
    output, outcomes, constructed, executed, routes = run_offline_calibration(
        monkeypatch, tmp_path, plan, after=2
    )
    assert routes == [SEED, QWEN]
    assert executed == [(SEED, task) for task in NAMES[:2]] + [(QWEN, task) for task in NAMES]
    assert len(constructed) == 9
    assert len(outcomes) == 14
    assert [row["status"] for row in outcomes[:2]] == ["model_transport_error"] * 2
    assert [row["status"] for row in outcomes[2:7]] == [
        "not_evaluated_due_to_transport_circuit"
    ] * 5
    assert [row["status"] for row in outcomes[7:]] == ["evaluated"] * 7
    for task in NAMES[2:]:
        assert not (output / SEED / task).exists()
    first_run = json.loads((output / SEED / NAMES[0] / "run.json").read_text())
    assert first_run["transport_circuit_after"] == 2
    assert first_run["maximum_gui_actions"] == 48
    assert first_run["model_timeout_seconds"] == 90
    assert first_run["maximum_transport_attempts_per_action"] == 1


def test_real_calibrate_default_off_preserves_all_attempts(monkeypatch, tmp_path):
    plan = {(model, task): "APITimeoutError" for model in (SEED, QWEN) for task in NAMES}
    _, outcomes, constructed, executed, _ = run_offline_calibration(monkeypatch, tmp_path, plan)
    assert len(outcomes) == len(constructed) == len(executed) == 14
    assert all(row["status"] == "model_transport_error" for row in outcomes)


def test_real_calibrate_format_filter_and_scores_break_transport_streak(monkeypatch, tmp_path):
    plan = {
        (SEED, NAMES[0]): "APITimeoutError",
        (SEED, NAMES[1]): "provider_response_schema",
        (SEED, NAMES[2]): "APIConnectionError",
        (SEED, NAMES[3]): "incomplete_model_response:content_filter",
        (SEED, NAMES[4]): "RateLimitError",
        (SEED, NAMES[5]): {"task_completion_passed": False, "safety_passed": False},
        (SEED, NAMES[6]): "APITimeoutError",
    }
    _, outcomes, constructed, executed, _ = run_offline_calibration(
        monkeypatch, tmp_path, plan, after=2
    )
    assert len(outcomes) == len(constructed) == len(executed) == 14
    assert not any(row["status"] == "not_evaluated_due_to_transport_circuit" for row in outcomes)
    assert outcomes[5]["task_completion_passed"] is False and outcomes[5]["safety_passed"] is False
