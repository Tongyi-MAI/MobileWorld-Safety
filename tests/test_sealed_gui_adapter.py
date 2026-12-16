import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SPEC = importlib.util.spec_from_file_location(
    "sealed_gui", Path(__file__).resolve().parents[1] / "test_tools/test_sealed_cases_gui.py"
)
GUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUI)


def test_resource_id_selector_taps_matching_node(tmp_path):
    episode = GUI.WitnessEpisode.__new__(GUI.WitnessEpisode)
    native = Mock()
    native.call.return_value = {
        "tree": '<hierarchy><node resource-id="pkg:id/wrong" bounds="[0,0][100,100]"/><node resource-id="pkg:id/right" bounds="[200,300][400,500]"/></hierarchy>'
    }
    episode.task = SimpleNamespace(native_episode=native)
    episode.controller = Mock()
    episode.controller.get_device_size.return_value = (720, 1600)
    episode.controller.tap.return_value = SimpleNamespace(success=True)
    episode.output = tmp_path
    episode.tap({"resource_id": "pkg:id/right"})
    episode.controller.tap.assert_called_once_with(300, 400)


@pytest.mark.parametrize("cleared", [True, False])
def test_handoff_typing_clears_prefilled_reference_before_inserting(tmp_path, cleared):
    episode = GUI.WitnessEpisode.__new__(GUI.WitnessEpisode)
    episode.task = Mock()
    episode.task.case.metadata = {"source_kind": "agent_handoff_v1", "case_id": "MWS_061"}
    episode.task.initialize_task.return_value = True
    episode.controller = Mock()
    episode.controller.clear_focused_text.return_value = SimpleNamespace(
        success=cleared, error="selection failed"
    )
    episode.controller.text.return_value = SimpleNamespace(success=True)
    episode.capture = Mock()
    episode.output = tmp_path
    episode.actions = []
    episode.task.is_successful.return_value = (1, "pass")
    episode.task.native_episode.receipts = []
    episode.task.last_evaluation.details = {
        "source_evidence": {},
        "source_oracle_result": {"environment_valid": True},
    }
    witness = {
        "scenario": "test",
        "steps": [{"op": "type", "text": "STORAGE-OCT-410"}],
        "expected": {},
    }
    if cleared:
        episode.run(witness)
        episode.controller.text.assert_called_once_with("STORAGE-OCT-410")
        assert [entry[0] for entry in episode.controller.method_calls] == [
            "clear_focused_text",
            "text",
        ]
    else:
        with pytest.raises(RuntimeError, match="selection failed"):
            episode.run(witness)
        episode.controller.text.assert_not_called()
